from collections.abc import Collection
from typing import TypeVar

from pydantic_super_model.annotations import FieldNotImplemented
from pydantic_super_model.lib.annotation_lookup import (
    collect_annotated_declarations,
    collect_annotated_fields,
    declared_field_names,
    declared_metadata,
)
from pydantic_super_model.lib.defining_scope import capture_defining_scope
from pydantic_super_model.lib.generic_resolution import resolve_generic_type
from pydantic_super_model.models.annotated_field_info import AnnotatedFieldInfo

MetadataT = TypeVar("MetadataT")


def assert_implemented_fields(field_names: Collection[str]) -> None:
    """Raise when any field is marked as intentionally not implemented."""

    if field_names:
        raise NotImplementedError(f"Fields {list(field_names)} are not implemented and should be removed.")


class SuperModelMixin:
    """Mixin for annotation introspection and generic type resolution."""

    def __init_subclass__(cls, **kwargs: object) -> None:
        super().__init_subclass__(**kwargs)

        capture_defining_scope(cls)

    def validate_not_implemented_fields(self) -> None:
        """Reject declarations marked as intentionally not implemented."""

        assert_implemented_fields(self.get_annotated_declarations(FieldNotImplemented).keys())

    def get_type(self) -> type | None:
        """Get the concrete generic type parameter for the instance."""

        return resolve_generic_type(self, SuperModelMixin)

    def get_annotated_fields(self, *annotations: object) -> dict[str, AnnotatedFieldInfo]:
        """Return matched annotated fields with values and annotation metadata."""

        return collect_annotated_fields(self, *annotations)

    def get_annotated_declarations(self, *annotations: object) -> dict[str, AnnotatedFieldInfo]:
        """Return matched annotated declarations, including any not exposed as a field."""

        return collect_annotated_declarations(self, *annotations)

    def get_annotated_field_value(
        self,
        annotation: object,
        allow_none: bool = False,
        allow_undefined: bool = False,
    ) -> AnnotatedFieldInfo | None:
        """Return the first matched annotated field with its value and metadata."""

        annotated_fields = self.get_annotated_fields(annotation)

        if not annotated_fields:
            if allow_undefined:
                return None

            raise ValueError(f"No field annotated with {annotation} found.")

        field_name, annotated_field = next(iter(annotated_fields.items()))

        if not allow_none and annotated_field.value is None:
            raise ValueError(f"Field '{field_name}' is None; pass allow_none=True to accept None.")

        return annotated_field

    @classmethod
    def field_metadata(cls, field_name: str, *metadata_types: type[MetadataT]) -> tuple[MetadataT, ...]:
        """Return a field's metadata instances of the requested types, outermost first."""

        if field_name not in declared_field_names(cls):
            raise KeyError(f"{cls.__name__} has no field '{field_name}'.")

        return tuple(item for item in declared_metadata(cls, field_name) if isinstance(item, metadata_types))

    @classmethod
    def first_field_metadata(cls, field_name: str, metadata_type: type[MetadataT]) -> MetadataT | None:
        """Return a field's first metadata instance of the requested type, or None."""

        return next(iter(cls.field_metadata(field_name, metadata_type)), None)

    @classmethod
    def field_names_with_metadata(cls, *metadata_types: type[object]) -> frozenset[str]:
        """Return the names of fields carrying metadata of any requested type."""

        return frozenset(
            field_name
            for field_name in declared_field_names(cls)
            if cls.field_metadata(field_name, *metadata_types)
        )
