import builtins
import sys
from collections import ChainMap
from collections.abc import Collection, Mapping
from types import MappingProxyType
from typing import TypeVar, get_origin, get_type_hints

from pydantic import BaseModel
from typing_extensions import get_annotations, get_original_bases
from typing_inspection.introspection import AnnotationSource, inspect_annotation

from pydantic_super_model.lib.annotation_matching import match_bound_annotation
from pydantic_super_model.lib.class_cache import cache_per_class
from pydantic_super_model.lib.defining_scope import defining_scope, rebuild_scope
from pydantic_super_model.models.annotated_field_info import AnnotatedFieldInfo
from pydantic_super_model.models.annotation_key import AnnotationKey
from pydantic_super_model.models.bound_annotation import BoundAnnotation
from pydantic_super_model.models.field_declaration import FieldDeclaration


def find_annotation_match(
    annotation_type: object,
    annotations: tuple[object, ...],
) -> AnnotatedFieldInfo | None:
    """Return the first matched annotation carried by a type hint."""

    return match_bound_annotation(BoundAnnotation(annotation=annotation_type, bindings={}), annotations)


def own_type_hints(
    owner: type[object], names: frozenset[str] | None, fallback_names: Mapping[str, object]
) -> dict[str, object]:
    """Resolve the annotations a class itself declares, all of them or only the named ones."""

    annotations = {
        name: annotation
        for name, annotation in get_annotations(owner).items()
        if names is None or name in names
    }

    if not annotations:
        return {}

    module_globals: dict[str, object] = getattr(sys.modules.get(owner.__module__), "__dict__", {})
    type_parameters: tuple[TypeVar, ...] = getattr(owner, "__type_params__", ())
    holder = type(
        owner.__name__,
        (),
        {
            "__annotations__": annotations,
            "__module__": owner.__module__,
            "__type_params__": type_parameters,
        },
    )

    return get_type_hints(
        holder,
        localns=ChainMap[str, object](
            {owner.__name__: owner},
            dict(defining_scope(owner)),
            module_globals,
            dict(vars(owner)),
            {parameter.__name__: parameter for parameter in type_parameters},
            dict(vars(builtins)),
            dict(fallback_names),
        ),
        include_extras=True,
    )


def type_argument_bindings(
    model_type: type[object],
) -> Mapping[object, Mapping[TypeVar, BoundAnnotation]]:
    """Return the type arguments a class gives each class it derives from, by parameter."""

    bindings: dict[object, Mapping[TypeVar, BoundAnnotation]] = {}

    for model_class in model_type.__mro__:
        own_bindings = bindings.setdefault(model_class, {})
        original_bases = get_original_bases(model_class)

        if model_class is not BaseModel and issubclass(model_class, BaseModel):
            generic_metadata = model_class.__pydantic_generic_metadata__
            origin = generic_metadata["origin"]

            if origin is not None:
                parameters = origin.__pydantic_generic_metadata__["parameters"]
                bindings.setdefault(
                    origin,
                    {
                        parameter: BoundAnnotation(annotation=argument, bindings=own_bindings)
                        for parameter, argument in zip(parameters, generic_metadata["args"])
                    },
                )

        for base in original_bases:
            base_class = get_origin(base) or base
            base_bindings = (
                own_bindings
                if base_class is base
                else BoundAnnotation(annotation=base, bindings=own_bindings).argument_bindings(
                    getattr(base_class, "__parameters__", ())
                )
            )

            bindings.setdefault(base_class, base_bindings)

    return bindings


@cache_per_class
def bound_declarations(
    model_type: type[object], names: frozenset[str] | None
) -> Mapping[str, BoundAnnotation]:
    """Bind the resolved annotations a class declares, all of them or only the named ones."""

    bindings = type_argument_bindings(model_type)
    fallback_names = rebuild_scope(model_type)
    declarations = {
        name: BoundAnnotation(annotation=hint, bindings=bindings[owner])
        for owner in reversed(model_type.__mro__)
        for name, hint in own_type_hints(owner, names, fallback_names).items()
    }

    return MappingProxyType(
        {
            name: bound
            for name, bound in declarations.items()
            if "class_var"
            not in inspect_annotation(bound.annotation, annotation_source=AnnotationSource.ANY).qualifiers
        }
    )


@cache_per_class
def field_declaration_cache(_model_type: type[BaseModel]) -> dict[str, FieldDeclaration]:
    """Return the class's cache of Pydantic field declarations, by field name."""

    return {}


def field_declaration(model_type: type[BaseModel], field_name: str) -> FieldDeclaration:
    """Return a Pydantic field's declaration."""

    if not model_type.__pydantic_fields_complete__:
        model_type.model_rebuild(raise_errors=False, _types_namespace={})

    field = model_type.model_fields[field_name]
    declarations = field_declaration_cache(model_type)
    declaration = declarations.get(field_name)

    if declaration is None or declaration.field_info is not field:
        bound_annotation = BoundAnnotation(annotation=field.annotation, bindings={})
        declaration = declarations[field_name] = FieldDeclaration(
            field_info=field,
            bound_annotation=bound_annotation,
            metadata=(*field.metadata, *bound_annotation.nested_metadata),
        )

    return declaration


def declared_field_names(model_type: type[object]) -> Collection[str]:
    """Return the names of a class's fields, in declaration order."""

    return (
        model_type.model_fields if issubclass(model_type, BaseModel) else bound_declarations(model_type, None)
    )


def declared_metadata(model_type: type[object], field_name: str) -> tuple[object, ...]:
    """Return every metadata item a field carries, outermost first."""

    if issubclass(model_type, BaseModel):
        return field_declaration(model_type, field_name).metadata

    return bound_declarations(model_type, None)[field_name].nested_metadata


@cache_per_class
def marked_names(model_type: type[BaseModel], marker: type[object]) -> tuple[str, ...]:
    """Return the names of a model's fields and private attributes carrying a marker."""

    fields = {name: field_declaration(model_type, name) for name in model_type.model_fields}
    marked_fields = [
        name
        for name, field in fields.items()
        if match_bound_annotation(field.bound_annotation, (marker,), field.metadata) is not None
    ]

    private_declarations = bound_declarations(model_type, frozenset(model_type.__private_attributes__))
    marked_private_attributes = [
        name
        for name, bound in private_declarations.items()
        if match_bound_annotation(bound, (marker,)) is not None
    ]

    return (*marked_fields, *marked_private_attributes)


@cache_per_class
def matched_declarations(
    model_type: type[object], annotation_keys: tuple[AnnotationKey, ...]
) -> Mapping[str, AnnotatedFieldInfo]:
    """Match a class's declarations against the requested annotations."""

    annotations = tuple(key.annotation for key in annotation_keys)
    field_names = declared_field_names(model_type)

    return MappingProxyType(
        {
            name: annotation_match
            for name, bound in bound_declarations(model_type, None).items()
            if (
                annotation_match := match_bound_annotation(
                    bound, annotations, declared_metadata(model_type, name) if name in field_names else ()
                )
            )
            is not None
        }
    )


def collect_annotated_declarations(model: object, *annotations: object) -> dict[str, AnnotatedFieldInfo]:
    """Collect annotated declarations, including any a model does not expose as a field."""

    is_class = isinstance(model, type)
    matches = matched_declarations(
        model if is_class else type(model),
        tuple(AnnotationKey(annotation=annotation) for annotation in annotations),
    )

    if is_class:
        return dict(matches)

    return {
        name: annotation_match.model_copy(update={"value": getattr(model, name, None)})
        for name, annotation_match in matches.items()
    }


def collect_annotated_fields(model: object, *annotations: object) -> dict[str, AnnotatedFieldInfo]:
    """Collect fields whose type hints carry any requested annotation."""

    names = declared_field_names(model if isinstance(model, type) else type(model))

    return {
        name: annotation_match
        for name, annotation_match in collect_annotated_declarations(model, *annotations).items()
        if name in names
    }
