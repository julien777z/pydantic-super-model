import re
from collections import ChainMap
from collections.abc import Iterator, Mapping
from inspect import currentframe
from types import MappingProxyType
from typing import Final, ForwardRef

from pydantic._internal._model_construction import unpack_lenient_weakvaluedict
from typing_extensions import Format, get_annotations

DEFINING_SCOPE_ATTRIBUTE: Final[str] = "__super_model_defining_scope__"
REBUILD_SCOPE_ATTRIBUTE: Final[str] = "__super_model_rebuild_scope__"
LOCALS_QUALNAME_SEPARATOR: Final[str] = ".<locals>."
IDENTIFIER_PATTERN: Final[re.Pattern[str]] = re.compile(r"\w+")


def string_identifiers(annotation: object) -> Iterator[str]:
    """Yield the identifiers in an annotation's strings, at any depth."""

    if isinstance(annotation, ForwardRef):
        annotation = annotation.__forward_arg__

    if isinstance(annotation, str):
        yield from IDENTIFIER_PATTERN.findall(annotation)

    arguments: tuple[object, ...] = getattr(annotation, "__args__", ())

    for argument in arguments:
        yield from string_identifiers(argument)


def referenced_names(model_type: type[object]) -> frozenset[str]:
    """Return the names a class's own string annotations mention."""

    return frozenset(
        name
        for annotation in get_annotations(model_type, format=Format.FORWARDREF).values()
        for name in string_identifiers(annotation)
    )


def enclosing_function_scope(model_type: type[object]) -> Mapping[str, object] | None:
    """Return the names a function-local class's string annotations take from its running functions."""

    *function_names, _ = model_type.__qualname__.split(LOCALS_QUALNAME_SEPARATOR)
    pending_functions = {
        LOCALS_QUALNAME_SEPARATOR.join(function_names[:depth]) for depth in range(1, len(function_names) + 1)
    }

    if not pending_functions:
        return None

    names = referenced_names(model_type)

    scope: dict[str, object] = {}
    frame = currentframe()
    found_function = False

    while frame is not None and pending_functions:
        function_qualname = frame.f_code.co_qualname

        if (
            function_qualname in pending_functions
            and frame.f_globals.get("__name__") == model_type.__module__
        ):
            pending_functions.discard(function_qualname)

            found_function = True
            scope |= {
                name: value for name, value in frame.f_locals.items() if name in names and name not in scope
            }

        frame = frame.f_back

    return MappingProxyType(scope) if found_function else None


def captured_scope(model_type: type[object]) -> Mapping[str, object] | None:
    """Return the names kept for a class's string annotations."""

    return model_type.__dict__.get(DEFINING_SCOPE_ATTRIBUTE)


def capture_defining_scope(model_type: type[object]) -> None:
    """Keep the names a function-local class's string annotations take from the functions enclosing it."""

    scope = enclosing_function_scope(model_type)

    if scope is not None:
        kept_scope = {**(captured_scope(model_type) or {}), **scope}

        type.__setattr__(model_type, DEFINING_SCOPE_ATTRIBUTE, MappingProxyType(kept_scope))


def defining_scope(owner: type[object]) -> Mapping[str, object]:
    """Return the names a class takes from where it is defined."""

    pydantic_scope = unpack_lenient_weakvaluedict(owner.__dict__.get("__pydantic_parent_namespace__")) or {}
    function_scope = captured_scope(owner)

    if function_scope is None:
        function_scope = enclosing_function_scope(owner) or {}

    return ChainMap(pydantic_scope, dict(function_scope))


def rebuild_scope(model_type: type[object]) -> dict[str, object]:
    """Return the names supplied to rebuilds of a class and the classes it derives from."""

    return {
        name: value
        for owner in reversed(model_type.__mro__)
        for name, value in owner.__dict__.get(REBUILD_SCOPE_ATTRIBUTE, {}).items()
    }


def keep_rebuild_names(model_type: type[object], namespace: Mapping[str, object]) -> None:
    """Keep the values a rebuild's namespace gives the names in a class's string annotations."""

    names = {name for owner in model_type.__mro__ for name in referenced_names(owner)}
    supplied_names = {name: namespace[name] for name in names if name in namespace}

    type.__setattr__(
        model_type,
        REBUILD_SCOPE_ATTRIBUTE,
        MappingProxyType({**rebuild_scope(model_type), **supplied_names}),
    )


def calling_frame_names(depth: int) -> Mapping[str, object]:
    """Return the local names of the frame this many calls above."""

    frame = currentframe()

    for _ in range(depth):
        frame = None if frame is None else frame.f_back

    return {} if frame is None else frame.f_locals
