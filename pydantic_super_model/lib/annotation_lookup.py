from collections.abc import Mapping
from inspect import get_annotations
from types import MappingProxyType
from typing import ClassVar, TypeVar, get_origin, get_type_hints

from pydantic import BaseModel

from pydantic_super_model.lib.annotation_matching import match_bound_annotation
from pydantic_super_model.lib.class_cache import cache_per_class
from pydantic_super_model.models.annotated_field_info import AnnotatedFieldInfo
from pydantic_super_model.models.bound_annotation import BoundAnnotation
from pydantic_super_model.models.field_declaration import FieldDeclaration, PydanticFieldDeclaration


def find_annotation_match(
    annotation_type: object,
    annotations: tuple[object, ...],
) -> AnnotatedFieldInfo | None:
    """Return the first matched annotation carried by a type hint."""

    return match_bound_annotation(BoundAnnotation(annotation=annotation_type, bindings={}), annotations)


@cache_per_class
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
    declarations: dict[str, BoundAnnotation] = {}

    for owner in reversed(model_type.__mro__):
        annotations = {
            name: annotation for name, annotation in get_annotations(owner).items() if name in private_names
        }

        if not annotations:
            continue

        holder = type(owner.__name__, (), {"__annotations__": annotations, "__module__": owner.__module__})
        hints = get_type_hints(holder, localns=dict(vars(owner)), include_extras=True)

        declarations.update(
            {name: BoundAnnotation(annotation=hint, bindings=bindings) for name, hint in hints.items()}
        )

    return MappingProxyType(declarations)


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


def match_declarations(
    model: object,
    declarations: Mapping[str, BoundAnnotation],
    annotations: tuple[object, ...],
) -> dict[str, AnnotatedFieldInfo]:
    """Return the declarations matching any requested annotation, with the model's values."""

    is_class = isinstance(model, type)
    model_type = model if is_class else type(model)

    return {
        field_name: annotation_match.model_copy(
            update={"value": None if is_class else getattr(model, field_name, None)}
        )
        for field_name, bound in declarations.items()
        if (
            annotation_match := match_bound_annotation(
                bound, annotations, field_constraints(model_type, field_name, bound)
            )
        )
        is not None
    }


def collect_annotated_declarations(model: object, *annotations: object) -> dict[str, AnnotatedFieldInfo]:
    """Collect annotated declarations, including any a model does not expose as a field."""

    model_type = model if isinstance(model, type) else type(model)

    return match_declarations(model, bound_declarations(model_type), annotations)


def collect_annotated_fields(model: object, *annotations: object) -> dict[str, AnnotatedFieldInfo]:
    """Collect fields whose type hints carry any requested annotation."""

    model_type = model if isinstance(model, type) else type(model)

    if not issubclass(model_type, BaseModel):
        return collect_annotated_declarations(model, *annotations)

    declarations = {
        field_name: bound
        for field_name, bound in bound_declarations(model_type).items()
        if field_name in model_type.model_fields
    }

    return match_declarations(model, declarations, annotations)
