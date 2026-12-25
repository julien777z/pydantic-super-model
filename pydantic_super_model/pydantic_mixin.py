from collections.abc import Mapping
from typing import Self

from pydantic import BaseModel, model_validator

from pydantic_super_model.annotations import FieldNotImplemented
from pydantic_super_model.lib.annotation_lookup import marked_names
from pydantic_super_model.lib.class_cache import clear_class_cache
from pydantic_super_model.lib.defining_scope import (
    calling_frame_names,
    capture_defining_scope,
    captured_scope,
    keep_rebuild_names,
)
from pydantic_super_model.mixin import SuperModelMixin, assert_implemented_fields
from pydantic_super_model.models.annotated_field_info import AnnotatedFieldInfo


def omit_unset_none_values(
    model: BaseModel,
    matched_fields: dict[str, AnnotatedFieldInfo],
) -> dict[str, AnnotatedFieldInfo]:
    """Drop matches whose value is a default None the caller never supplied."""

    return {
        name: info
        for name, info in matched_fields.items()
        if info.value is not None or name in model.model_fields_set
    }


class SuperModelPydanticMixin(SuperModelMixin, BaseModel):
    """SuperModelMixin with Pydantic auto-validation and unset-None filtering."""

    @classmethod
    def model_rebuild(
        cls,
        *,
        force: bool = False,
        raise_errors: bool = True,
        _parent_namespace_depth: int = 2,
        _types_namespace: Mapping[str, object] | None = None,
    ) -> bool | None:
        """Rebuild the model with the names its annotations take from its enclosing functions."""

        capture_defining_scope(cls)

        supplied_names = (
            calling_frame_names(_parent_namespace_depth) if _types_namespace is None else _types_namespace
        )

        if force or not cls.__pydantic_complete__:
            keep_rebuild_names(cls, supplied_names)

        rebuilt = super().model_rebuild(
            force=force,
            raise_errors=raise_errors,
            _types_namespace={**supplied_names, **(captured_scope(cls) or {})},
        )

        if rebuilt:
            clear_class_cache(cls)

        return rebuilt

    @model_validator(mode="after")
    def run_not_implemented_fields_validator(self) -> Self:
        """Reject fields marked as intentionally not implemented during validation."""

        self.validate_not_implemented_fields()

        return self

    def validate_not_implemented_fields(self) -> None:
        """Reject set fields and private attributes marked as intentionally not implemented."""

        marked_fields = [
            name
            for name in marked_names(type(self), FieldNotImplemented)
            if name in self.model_fields_set or getattr(self, name, None) is not None
        ]

        assert_implemented_fields(marked_fields)

    def get_annotated_fields(self, *annotations: object) -> dict[str, AnnotatedFieldInfo]:
        """Return matched annotated fields, omitting unset default None values."""

        return omit_unset_none_values(self, super().get_annotated_fields(*annotations))

    def get_annotated_declarations(self, *annotations: object) -> dict[str, AnnotatedFieldInfo]:
        """Return matched annotated declarations, omitting unset default None values."""

        return omit_unset_none_values(self, super().get_annotated_declarations(*annotations))
