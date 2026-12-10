from typing import Self

from pydantic import BaseModel, model_validator

from pydantic_super_model.mixin import SuperModelMixin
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

    @model_validator(mode="after")
    def run_not_implemented_fields_validator(self) -> Self:
        """Reject fields marked as intentionally not implemented during validation."""

        self.validate_not_implemented_fields()

        return self

    def get_annotated_fields(self, *annotations: object) -> dict[str, AnnotatedFieldInfo]:
        """Return matched annotated fields, omitting unset default None values."""

        return omit_unset_none_values(self, super().get_annotated_fields(*annotations))

    def get_annotated_declarations(self, *annotations: object) -> dict[str, AnnotatedFieldInfo]:
        """Return matched annotated declarations, omitting unset default None values."""

        return omit_unset_none_values(self, super().get_annotated_declarations(*annotations))
