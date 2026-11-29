from __future__ import annotations

from collections.abc import Iterator, Mapping
from functools import cached_property
from types import UnionType
from typing import (
    Annotated,
    Any,
    NamedTuple,
    Protocol,
    TypeVar,
    Union,
    get_args,
    get_origin,
    runtime_checkable,
)

from pydantic import BaseModel, ConfigDict
from typing_inspection.typing_objects import is_nodefault, is_typealiastype, is_typevartuple

from pydantic_super_model.sentinels import Missing

MetadataT = TypeVar("MetadataT")


@runtime_checkable
class ParameterizedAnnotation(Protocol):
    """Describe a generic annotation that substitutes arguments for its type parameters."""

    __parameters__: tuple[object, ...]

    def __getitem__(self, arguments: tuple[object, ...], /) -> object:
        """Return the annotation with its type parameters replaced by the arguments."""


def matches_requested_annotation(candidate: object, annotations: tuple[object, ...]) -> bool:
    """Return whether a candidate matches any requested annotation."""

    for annotation in annotations:
        if candidate is annotation or candidate == annotation:
            return True

        if isinstance(annotation, type) and not isinstance(candidate, type):
            if isinstance(candidate, annotation):
                return True

    return False


class AnnotatedFieldInfo(NamedTuple):
    """Store a matched annotated field value and its metadata."""

    value: Any
    annotation: object
    metadata: tuple[object, ...]
    matched_metadata: tuple[object, ...]


class BoundAnnotation(BaseModel):
    """Store an annotation with the lexical bindings and alias expansions that supplied it."""

    model_config = ConfigDict(frozen=True, arbitrary_types_allowed=True)

    annotation: object
    bindings: Mapping[TypeVar, BoundAnnotation]
    expansion_trail: frozenset[int] = frozenset()

    def argument_bindings(self, parameters: tuple[object, ...]) -> dict[TypeVar, BoundAnnotation]:
        """Bind each alias type parameter to the argument written for it, or to its default."""

        arguments = get_args(self.annotation)
        variadic_index = next(
            (index for index, parameter in enumerate(parameters) if is_typevartuple(parameter)),
            len(parameters),
        )

        leading = parameters[:variadic_index]
        trailing = parameters[variadic_index + 1 :]

        positional_pairs = zip(
            (*leading, *trailing),
            (*arguments[: len(leading)], *arguments[len(arguments) - len(trailing) :]),
        )

        bindings = {
            parameter: BoundAnnotation(
                annotation=argument, bindings=self.bindings, expansion_trail=self.expansion_trail
            )
            for parameter, argument in positional_pairs
            if isinstance(parameter, TypeVar)
        }

        for parameter in parameters:
            default = getattr(parameter, "__default__", Missing.ATTRIBUTE)

            if (
                not isinstance(parameter, TypeVar)
                or parameter in bindings
                or default is Missing.ATTRIBUTE
                or is_nodefault(default)
            ):
                continue

            bindings[parameter] = BoundAnnotation(
                annotation=default,
                bindings=dict(bindings),
                expansion_trail=self.expansion_trail,
            )

        return bindings

    def resolved(self) -> BoundAnnotation:
        """Return the annotation a bound type parameter stands for."""

        bound = self

        while isinstance(bound.annotation, TypeVar) and bound.annotation in bound.bindings:
            bound = bound.bindings[bound.annotation]

        return bound

    def concrete_annotation(self) -> object:
        """Return the annotation with its bound type parameters substituted."""

        annotation = self.annotation

        if get_origin(annotation) is None or not isinstance(annotation, ParameterizedAnnotation):
            return annotation

        parameters = tuple(
            parameter for parameter in annotation.__parameters__ if isinstance(parameter, TypeVar)
        )

        if len(parameters) != len(annotation.__parameters__) or not any(
            parameter in self.bindings for parameter in parameters
        ):
            return annotation

        return annotation[
            tuple(
                (
                    self.bindings[parameter].resolved().concrete_annotation()
                    if parameter in self.bindings
                    else parameter
                )
                for parameter in parameters
            )
        ]

    def with_annotation(self, annotation: object) -> BoundAnnotation:
        """Bind another annotation in the same lexical scope."""
        return BoundAnnotation(
            annotation=annotation,
            bindings=self.bindings,
            expansion_trail=self.expansion_trail,
        )

    @cached_property
    def unwrapped(self) -> tuple[tuple[object, ...], BoundAnnotation | None]:
        """Return an Annotated chain's metadata, innermost first, and the annotation it wraps."""
        if get_origin(self.annotation) is not Annotated:
            return (), None

        metadata: tuple[object, ...] = ()
        bound = self

        while get_origin(bound.annotation) is Annotated:
            inner_type, *items = get_args(bound.annotation)
            metadata = (*items, *metadata)
            bound = bound.with_annotation(inner_type).resolved()

        return metadata, bound

    @cached_property
    def children(self) -> tuple[BoundAnnotation, ...]:
        """Resolve the next level only when a lookup needs to descend into it."""
        annotation = self.annotation
        origin = get_origin(annotation)
        alias = annotation if is_typealiastype(annotation) else origin

        if is_typealiastype(alias) and id(annotation) not in self.expansion_trail:
            return (
                BoundAnnotation(
                    annotation=alias.__value__,
                    bindings=self.argument_bindings(alias.__type_params__),
                    expansion_trail=self.expansion_trail | {id(annotation)},
                ),
            )

        if origin in (Union, UnionType):
            return tuple(self.with_annotation(member) for member in get_args(annotation))

        _, inner = self.unwrapped

        return (inner,) if inner is not None else ()

    def walk(self) -> Iterator[BoundAnnotation]:
        """Yield each node outermost first, expanding aliases and union members in their own bindings."""
        bound = self.resolved()

        yield bound
        for child in bound.children:
            yield from child.walk()

    @cached_property
    def nested_metadata(self) -> tuple[object, ...]:
        """Return every metadata item the annotation carries, outermost layer first."""

        return tuple(item for node in self.walk() for item in node.unwrapped[0])

    def find_match(self, annotations: tuple[object, ...]) -> AnnotatedFieldInfo | None:
        """Return the outermost node matching a requested annotation."""

        for node in self.walk():
            metadata = node.unwrapped[0]
            matched_metadata = tuple(
                item for item in metadata if matches_requested_annotation(item, annotations)
            )

            if not matched_metadata and not matches_requested_annotation(node.annotation, annotations):
                continue

            if get_origin(node.annotation) is not Annotated:
                metadata = node.nested_metadata

            return AnnotatedFieldInfo(None, node.concrete_annotation(), metadata, matched_metadata)

        return None


class FieldDeclaration(BaseModel):
    """Store a field's extracted metadata and bound annotation."""

    model_config = ConfigDict(frozen=True)

    metadata: tuple[object, ...]
    bound_annotation: BoundAnnotation

    def matching_metadata(self, metadata_types: tuple[type[MetadataT], ...]) -> tuple[MetadataT, ...]:
        """Return metadata instances of requested types, outermost first."""
        return tuple(
            item
            for item in (*self.metadata, *self.bound_annotation.nested_metadata)
            if isinstance(item, metadata_types)
        )
