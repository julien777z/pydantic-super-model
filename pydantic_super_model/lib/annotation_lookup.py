from collections.abc import Mapping
from types import MappingProxyType
from typing import ClassVar, Generic, TypeVar, get_origin, get_type_hints

from pydantic import BaseModel
from pydantic.fields import FieldInfo

from pydantic_super_model.lib.bound_annotation import BoundAnnotation
from pydantic_super_model.lib.class_cache import cache_per_class
from pydantic_super_model.models import AnnotatedFieldInfo

KeyedT = TypeVar("KeyedT")


def find_annotation_match(
    annotation_type: object,
    annotations: tuple[object, ...],
) -> AnnotatedFieldInfo | None:
    """Return the first matched annotation carried by a type hint."""

    return BoundAnnotation(annotation=annotation_type, bindings={}).find_match(annotations)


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


class IdentityKey(Generic[KeyedT]):
    """Key an object by its identity, irrespective of its own equality rules."""

    def __init__(self, value: KeyedT) -> None:
        """Hold the keyed object."""

        self.value = value
        self.identity = id(value)

    def __eq__(self, other: object) -> bool:
        """Return whether both keys hold the same object."""

        return isinstance(other, IdentityKey) and self.identity == other.identity

    def __hash__(self) -> int:
        """Hash the held object's identity."""

        return self.identity


@cache_per_class
def bind_pydantic_field(_model_type: type[object], key: IdentityKey[FieldInfo]) -> BoundAnnotation:
    """Bind a Pydantic field's annotation together with the metadata Pydantic moved onto the field."""

    return BoundAnnotation(annotation=key.value.rebuild_annotation(), bindings={})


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


def field_declaration(model_type: type[object], field_name: str) -> BoundAnnotation | None:
    """Return one field's bound annotation, carrying all of its metadata."""

    if issubclass(model_type, BaseModel):
        field = model_type.model_fields.get(field_name)

        return None if field is None else bind_pydantic_field(model_type, IdentityKey(field))

    declaration = bound_declarations(model_type).get(field_name)

    if declaration is None or get_origin(declaration.annotation) is ClassVar:
        return None

    return declaration


def field_declarations(model_type: type[object]) -> dict[str, BoundAnnotation]:
    """Return each declared field's bound annotation, in declaration order."""

    field_names = (
        model_type.model_fields if issubclass(model_type, BaseModel) else declared_type_hints(model_type)
    )

    return {
        field_name: declaration
        for field_name in field_names
        if (declaration := field_declaration(model_type, field_name)) is not None
    }


def match_declarations(
    model: object,
    declarations: Mapping[str, BoundAnnotation],
    annotations: tuple[object, ...],
) -> dict[str, AnnotatedFieldInfo]:
    """Return the declarations matching any requested annotation, with the model's values."""

    is_class = isinstance(model, type)

    return {
        field_name: annotation_match.model_copy(
            update={"value": None if is_class else getattr(model, field_name, None)}
        )
        for field_name, declaration in declarations.items()
        if (annotation_match := declaration.find_match(annotations)) is not None
    }


def collect_annotated_declarations(model: object, *annotations: object) -> dict[str, AnnotatedFieldInfo]:
    """Collect annotated declarations, including any a model does not expose as a field."""

    model_type = model if isinstance(model, type) else type(model)
    declarations = {**bound_declarations(model_type), **field_declarations(model_type)}

    return match_declarations(model, declarations, annotations)


def collect_annotated_fields(model: object, *annotations: object) -> dict[str, AnnotatedFieldInfo]:
    """Collect fields whose type hints carry any requested annotation."""

    model_type = model if isinstance(model, type) else type(model)

    if not issubclass(model_type, BaseModel):
        return collect_annotated_declarations(model, *annotations)

    return match_declarations(model, field_declarations(model_type), annotations)
