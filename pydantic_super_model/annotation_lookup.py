from collections.abc import Mapping
from dataclasses import dataclass
from functools import cache, lru_cache
from types import MappingProxyType
from typing import ClassVar, Final, TypeVar, get_origin, get_type_hints

from pydantic import BaseModel

from pydantic_super_model.models import AnnotatedFieldInfo, BoundAnnotation, FieldDeclaration

MATCHED_DECLARATIONS_CACHE_SIZE: Final[int] = 4096


def find_annotation_match(
    annotation_type: object,
    annotations: tuple[object, ...],
) -> AnnotatedFieldInfo | None:
    """Return the first matched annotation carried by a type hint."""

    return BoundAnnotation(annotation=annotation_type, bindings={}).find_match(annotations)


@cache
def declared_type_hints(model_type: type[object]) -> Mapping[str, object]:
    """Return a class's resolved type hints with their Annotated metadata."""

    return MappingProxyType(get_type_hints(model_type, include_extras=True))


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


@dataclass(frozen=True, eq=False)
class AnnotationKey:
    """Key annotations by identity, irrespective of their own equality rules."""

    annotation: object

    def __eq__(self, other: object) -> bool:
        return isinstance(other, AnnotationKey) and self.annotation is other.annotation

    def __hash__(self) -> int:
        return id(self.annotation)


@lru_cache
def bind_pydantic_annotation(key: AnnotationKey) -> BoundAnnotation:
    """Bind a Pydantic field's annotation without retaining the field or its defaults."""
    return BoundAnnotation(annotation=key.annotation, bindings={})


def field_declaration(model_type: type[object], field_name: str) -> FieldDeclaration | None:
    """Return the current metadata and bound annotation for one field."""
    if issubclass(model_type, BaseModel):
        field = model_type.model_fields.get(field_name)

        if field is None:
            return None

        return FieldDeclaration(
            metadata=tuple(field.metadata),
            bound_annotation=bind_pydantic_annotation(AnnotationKey(field.annotation)),
        )

    annotation = bound_declarations(model_type).get(field_name)

    if annotation is None or get_origin(annotation.annotation) is ClassVar:
        return None

    return FieldDeclaration(metadata=(), bound_annotation=annotation)


def field_declarations(model_type: type[object]) -> dict[str, FieldDeclaration]:
    """Return each declared field's extracted metadata and annotation, in declaration order."""
    field_names = (
        model_type.model_fields if issubclass(model_type, BaseModel) else declared_type_hints(model_type)
    )

    return {
        field_name: declaration
        for field_name in field_names
        if (declaration := field_declaration(model_type, field_name)) is not None
    }


@cache
def bound_declarations(model_type: type[object]) -> Mapping[str, BoundAnnotation]:
    """Bind each class declaration once for all subsequent instance lookups."""
    bindings = model_argument_bindings(model_type)

    return MappingProxyType(
        {
            field_name: BoundAnnotation(annotation=annotation, bindings=bindings)
            for field_name, annotation in declared_type_hints(model_type).items()
        }
    )


@lru_cache(maxsize=MATCHED_DECLARATIONS_CACHE_SIZE)
def matched_declarations(
    model_type: type[object], annotation_keys: tuple[AnnotationKey, ...]
) -> Mapping[str, AnnotatedFieldInfo]:
    """Match a class's declarations against requested annotations once for all its instances."""

    annotations = tuple(key.annotation for key in annotation_keys)

    return MappingProxyType(
        {
            field_name: annotation_match
            for field_name, declaration in bound_declarations(model_type).items()
            if (annotation_match := declaration.find_match(annotations)) is not None
        }
    )


def collect_annotated_declarations(
    model: object,
    *annotations: object,
) -> dict[str, AnnotatedFieldInfo]:
    """Collect annotated declarations, including any a model does not expose as a field."""

    if not annotations:
        return {}

    is_class = isinstance(model, type)
    model_type = model if is_class else type(model)
    matches = matched_declarations(model_type, tuple(AnnotationKey(annotation) for annotation in annotations))

    return {
        field_name: annotation_match._replace(value=None if is_class else getattr(model, field_name, None))
        for field_name, annotation_match in matches.items()
    }


def collect_annotated_fields(model: object, *annotations: object) -> dict[str, AnnotatedFieldInfo]:
    """Collect fields whose type hints carry any requested annotation."""

    declarations = collect_annotated_declarations(model, *annotations)
    model_type = model if isinstance(model, type) else type(model)

    if not issubclass(model_type, BaseModel):
        return declarations

    field_names = frozenset(model_type.model_fields)

    return {
        field_name: annotated_field
        for field_name, annotated_field in declarations.items()
        if field_name in field_names
    }
