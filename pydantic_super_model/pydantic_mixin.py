from collections.abc import Mapping
from typing import Self

from pydantic import BaseModel, model_validator

from pydantic_super_model.annotations import FieldNotImplemented
from pydantic_super_model.lib.annotation_lookup import (
    DEFINING_SCOPE_ATTRIBUTE,
    capture_defining_scope,
    field_declarations,
    private_attribute_declarations,
)
from pydantic_super_model.lib.annotation_matching import carries_annotation, match_bound_annotation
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


def share_defining_scope(model: type[BaseModel]) -> None:
    """Add the names read from a model's enclosing functions to the namespace Pydantic resolves it in."""

    defining_scope: Mapping[str, object] | None = model.__dict__.get(DEFINING_SCOPE_ATTRIBUTE)

    if defining_scope is not None:
        model.__pydantic_parent_namespace__ = {
            **defining_scope,
            **(model.__pydantic_parent_namespace__ or {}),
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
        """Rebuild the model after re-reading the names its annotations take from its enclosing functions."""

        capture_defining_scope(cls)

        share_defining_scope(cls)

        return super().model_rebuild(
            force=force,
            raise_errors=raise_errors,
            _parent_namespace_depth=_parent_namespace_depth + 1,
            _types_namespace=_types_namespace,
        )

    @model_validator(mode="after")
    def run_not_implemented_fields_validator(self) -> Self:
        """Reject fields marked as intentionally not implemented during validation."""

        self.validate_not_implemented_fields()

        return self

    def validate_not_implemented_fields(self) -> None:
        """Reject set fields and private attributes marked as intentionally not implemented."""

        model_type = type(self)
        marked_fields = [
            field_name
            for field_name, declaration in field_declarations(model_type).items()
            if carries_annotation(declaration, (FieldNotImplemented,))
            and (field_name in self.model_fields_set or getattr(self, field_name) is not None)
        ]

        marked_fields += [
            name
            for name, declaration in private_attribute_declarations(
                model_type, frozenset(model_type.__private_attributes__)
            ).items()
            if match_bound_annotation(declaration, (FieldNotImplemented,)) is not None
            and getattr(self, name, None) is not None
        ]

        assert_implemented_fields(marked_fields)

    def get_annotated_fields(self, *annotations: object) -> dict[str, AnnotatedFieldInfo]:
        """Return matched annotated fields, omitting unset default None values."""

        return omit_unset_none_values(self, super().get_annotated_fields(*annotations))

    def get_annotated_declarations(self, *annotations: object) -> dict[str, AnnotatedFieldInfo]:
        """Return matched annotated declarations, omitting unset default None values."""

        return omit_unset_none_values(self, super().get_annotated_declarations(*annotations))
