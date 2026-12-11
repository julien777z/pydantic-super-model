from __future__ import annotations

from collections.abc import Iterator, Mapping
from functools import cached_property
from types import UnionType
from typing import Annotated, Protocol, TypeVar, Union, get_args, get_origin, runtime_checkable

from pydantic import BaseModel, ConfigDict
from typing_extensions import NoDefault
from typing_inspection.typing_objects import is_nodefault, is_typealiastype, is_typevartuple


@runtime_checkable
class ParameterizedAnnotation(Protocol):
    """Describe a generic annotation that substitutes arguments for its type parameters."""

    __parameters__: tuple[object, ...]

    def __getitem__(self, arguments: tuple[object, ...], /) -> object:
        """Return the annotation with its type parameters replaced by the arguments."""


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
            default = getattr(parameter, "__default__", NoDefault)

            if not isinstance(parameter, TypeVar) or parameter in bindings or is_nodefault(default):
                continue

            bindings[parameter] = BoundAnnotation(
                annotation=default, bindings=bindings, expansion_trail=self.expansion_trail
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
    def annotated_metadata(self) -> tuple[object, ...]:
        """Return an Annotated chain's metadata, innermost first."""

        if get_origin(self.annotation) is not Annotated:
            return ()

        inner_type, *items = get_args(self.annotation)

        return (*self.with_annotation(inner_type).resolved().annotated_metadata, *items)

    @cached_property
    def annotated_inner(self) -> BoundAnnotation | None:
        """Return the annotation an Annotated chain wraps, or None when this is not one."""

        bound = self

        while get_origin(bound.annotation) is Annotated:
            bound = bound.with_annotation(get_args(bound.annotation)[0]).resolved()

        return None if bound is self else bound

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

        inner = self.annotated_inner

        return () if inner is None else (inner,)

    def walk(self) -> Iterator[BoundAnnotation]:
        """Yield each node outermost first, expanding aliases and union members in their own bindings."""

        bound = self.resolved()

        yield bound

        for child in bound.children:
            yield from child.walk()

    @cached_property
    def nested_metadata(self) -> tuple[object, ...]:
        """Return every metadata item the annotation carries, outermost layer first."""

        return tuple(item for node in self.walk() for item in node.annotated_metadata)
