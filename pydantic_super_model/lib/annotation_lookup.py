import re
import sys
from collections import ChainMap
from collections.abc import Mapping
from inspect import currentframe, get_annotations
from types import MappingProxyType
from typing import ClassVar, Final, TypeVar, get_origin, get_type_hints

from pydantic import BaseModel
from pydantic._internal._model_construction import unpack_lenient_weakvaluedict

from pydantic_super_model.lib.annotation_matching import match_bound_annotation
from pydantic_super_model.lib.class_cache import cache_per_class
from pydantic_super_model.models.annotated_field_info import AnnotatedFieldInfo
from pydantic_super_model.models.annotation_key import AnnotationKey
from pydantic_super_model.models.bound_annotation import BoundAnnotation
from pydantic_super_model.models.field_declaration import FieldDeclaration, PydanticFieldDeclaration

if sys.version_info >= (3, 14):
    from annotationlib import Format

DEFINING_SCOPE_ATTRIBUTE: Final[str] = "__super_model_defining_scope__"
LOCALS_QUALNAME_SEPARATOR: Final[str] = ".<locals>."
IDENTIFIER_PATTERN: Final[re.Pattern[str]] = re.compile(r"[A-Za-z_]\w*")


def find_annotation_match(
    annotation_type: object,
    annotations: tuple[object, ...],
) -> AnnotatedFieldInfo | None:
    """Return the first matched annotation carried by a type hint."""

    return match_bound_annotation(BoundAnnotation(annotation=annotation_type, bindings={}), annotations)


def string_annotations(model_type: type[object]) -> list[str]:
    """Return a class's own annotations written as strings, without failing on names not yet defined."""

    own_annotations: Mapping[str, object] | None = model_type.__dict__.get("__annotations__")

    if sys.version_info >= (3, 14):
        if own_annotations is None:
            own_annotations = get_annotations(model_type, format=Format.FORWARDREF)

    return [annotation for annotation in (own_annotations or {}).values() if isinstance(annotation, str)]


def enclosing_function_scope(model_type: type[object]) -> Mapping[str, object] | None:
    """Return the names a function-local class's string annotations take from its running functions."""

    *function_names, _ = model_type.__qualname__.split(LOCALS_QUALNAME_SEPARATOR)
    pending_functions = {
        LOCALS_QUALNAME_SEPARATOR.join(function_names[:depth]) for depth in range(1, len(function_names) + 1)
    }

    if not pending_functions:
        return None

    referenced_names = {
        name
        for annotation in string_annotations(model_type)
        for name in IDENTIFIER_PATTERN.findall(annotation)
    }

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
                name: value
                for name, value in frame.f_locals.items()
                if name in referenced_names and name not in scope
            }

        frame = frame.f_back

    return MappingProxyType(scope) if found_function else None


def capture_defining_scope(model_type: type[object]) -> None:
    """Keep the names a function-local class's string annotations take from the functions enclosing it."""

    scope = enclosing_function_scope(model_type)

    if scope is not None:
        type.__setattr__(model_type, DEFINING_SCOPE_ATTRIBUTE, scope)


def defining_scope(owner: type[object]) -> Mapping[str, object]:
    """Return the names a class takes from the functions defining it, kept at creation or read now."""

    captured_scope: Mapping[str, object] | None = owner.__dict__.get(DEFINING_SCOPE_ATTRIBUTE)

    if captured_scope is not None:
        return captured_scope

    pydantic_scope = unpack_lenient_weakvaluedict(owner.__dict__.get("__pydantic_parent_namespace__")) or {}

    return ChainMap(pydantic_scope, dict(enclosing_function_scope(owner) or {}))


def resolved_annotations(model_type: type[object], names: frozenset[str] | None) -> dict[str, object]:
    """Resolve each MRO class's named annotations, or all: itself, its functions' names, module, then body."""

    hints: dict[str, object] = {}

    for owner in reversed(model_type.__mro__):
        annotations = {
            name: annotation
            for name, annotation in get_annotations(owner).items()
            if names is None or name in names
        }

        if not annotations:
            continue

        module_globals: dict[str, object] = getattr(sys.modules.get(owner.__module__), "__dict__", {})
        holder = type(
            owner.__name__,
            (),
            {
                "__annotations__": annotations,
                "__module__": owner.__module__,
                "__type_params__": getattr(owner, "__type_params__", ()),
            },
        )

        hints.update(
            get_type_hints(
                holder,
                localns=ChainMap(
                    {owner.__name__: owner}, dict(defining_scope(owner)), module_globals, dict(vars(owner))
                ),
                include_extras=True,
            )
        )

    return hints


@cache_per_class
def declared_type_hints(model_type: type[object]) -> Mapping[str, object]:
    """Return a class's resolved type hints with their Annotated metadata."""

    return MappingProxyType(resolved_annotations(model_type, None))


def model_argument_bindings(model_type: type[object]) -> Mapping[TypeVar, BoundAnnotation]:
    """Return the type arguments of every parametrized Pydantic model a class derives from, by parameter."""

    bindings: dict[TypeVar, BoundAnnotation] = {}

    for model_class in model_type.__mro__:
        if model_class is BaseModel or not issubclass(model_class, BaseModel):
            continue

        generic_metadata = model_class.__pydantic_generic_metadata__
        origin = generic_metadata["origin"]

        if origin is None:
            continue

        parameters = origin.__pydantic_generic_metadata__["parameters"]
        enclosing_bindings = dict(bindings)

        for parameter, argument in zip(parameters, generic_metadata["args"]):
            bindings.setdefault(parameter, BoundAnnotation(annotation=argument, bindings=enclosing_bindings))

    return MappingProxyType(bindings)


@cache_per_class
def bound_declarations(model_type: type[object]) -> Mapping[str, BoundAnnotation]:
    """Bind each class declaration once for all subsequent instance lookups."""

    bindings = model_argument_bindings(model_type)

    return MappingProxyType(
        {
            field_name: BoundAnnotation(annotation=annotation, bindings=bindings)
            for field_name, annotation in declared_type_hints(model_type).items()
        }
    )


@cache_per_class
def private_attribute_declarations(
    model_type: type[object],
    private_names: frozenset[str],
) -> Mapping[str, BoundAnnotation]:
    """Bind a model's private attributes, resolving only their own annotations."""

    bindings = model_argument_bindings(model_type)

    return MappingProxyType(
        {
            name: BoundAnnotation(annotation=hint, bindings=bindings)
            for name, hint in resolved_annotations(model_type, private_names).items()
        }
    )


@cache_per_class
def pydantic_field_declarations(_model_type: type[object]) -> dict[str, PydanticFieldDeclaration]:
    """Return the class's cache of Pydantic field declarations, by field name."""

    return {}


def field_declaration(model_type: type[object], field_name: str) -> FieldDeclaration | None:
    """Return one field's declared metadata and bound annotation."""

    if issubclass(model_type, BaseModel):
        field = model_type.model_fields.get(field_name)

        if field is None:
            return None

        declarations = pydantic_field_declarations(model_type)
        declaration = declarations.get(field_name)

        if declaration is None or declaration.field_info is not field:
            declaration = declarations[field_name] = PydanticFieldDeclaration(
                field_info=field,
                metadata=tuple(field.metadata),
                bound_annotation=BoundAnnotation(annotation=field.annotation, bindings={}),
            )

        return declaration

    annotation = bound_declarations(model_type).get(field_name)

    if annotation is None or get_origin(annotation.annotation) is ClassVar:
        return None

    return FieldDeclaration(metadata=(), bound_annotation=annotation)


def field_declarations(model_type: type[object]) -> dict[str, FieldDeclaration]:
    """Return each declared field's metadata and bound annotation, in declaration order."""

    field_names = (
        model_type.model_fields if issubclass(model_type, BaseModel) else declared_type_hints(model_type)
    )

    return {
        field_name: declaration
        for field_name in field_names
        if (declaration := field_declaration(model_type, field_name)) is not None
    }


def field_constraints(
    model_type: type[object], field_name: str, bound: BoundAnnotation
) -> tuple[object, ...]:
    """Return the metadata Pydantic moved onto a field from Field(...), beyond what its hint declares."""

    if not issubclass(model_type, BaseModel) or (field := model_type.model_fields.get(field_name)) is None:
        return ()

    return tuple(
        item for item in field.metadata if all(item is not declared for declared in bound.nested_metadata)
    )


@cache_per_class
def matched_declarations(
    model_type: type[object], fields_only: bool, annotation_keys: tuple[AnnotationKey, ...]
) -> Mapping[str, AnnotatedFieldInfo]:
    """Match a class's declarations, or only its Pydantic fields, once for all its instances."""

    annotations = tuple(key.annotation for key in annotation_keys)
    fields = model_type.model_fields if fields_only and issubclass(model_type, BaseModel) else None

    return MappingProxyType(
        {
            field_name: annotation_match
            for field_name, bound in bound_declarations(model_type).items()
            if fields is None or field_name in fields
            if (
                annotation_match := match_bound_annotation(
                    bound, annotations, field_constraints(model_type, field_name, bound)
                )
            )
            is not None
        }
    )


def collect_matches(
    model: object, fields_only: bool, annotations: tuple[object, ...]
) -> dict[str, AnnotatedFieldInfo]:
    """Return a model's matching declarations with its values, or without values for a class."""

    is_class = isinstance(model, type)
    model_type = model if is_class else type(model)
    matches = matched_declarations(
        model_type, fields_only, tuple(AnnotationKey(annotation=annotation) for annotation in annotations)
    )

    if is_class:
        return dict(matches)

    return {
        field_name: annotation_match.model_copy(update={"value": getattr(model, field_name, None)})
        for field_name, annotation_match in matches.items()
    }


def collect_annotated_declarations(model: object, *annotations: object) -> dict[str, AnnotatedFieldInfo]:
    """Collect annotated declarations, including any a model does not expose as a field."""

    return collect_matches(model, False, annotations)


def collect_annotated_fields(model: object, *annotations: object) -> dict[str, AnnotatedFieldInfo]:
    """Collect fields whose type hints carry any requested annotation."""

    return collect_matches(model, True, annotations)
