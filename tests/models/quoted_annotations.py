from typing import Annotated

from pydantic import BaseModel

from pydantic_super_model import SuperModelMixin, SuperModelPydanticMixin
from tests.models.metadata import OtherAnnotation, PrimaryKey


def create_quoted_local_primary_key_model() -> type[SuperModelPydanticMixin]:
    """Create a model with a primary key beside a field quoting a function-local class inside its hint."""

    class _LocalValue(BaseModel):
        """Model visible only inside this function."""

    class _QuotedLocalPrimaryKeyModel(SuperModelPydanticMixin):
        """Model whose lookups resolve a quoted name nested in a hint."""

        user_id: PrimaryKey = 0
        values: list["_LocalValue"] = []

    return _QuotedLocalPrimaryKeyModel


def create_plain_quoted_local_primary_key_model() -> type[SuperModelMixin]:
    """Create a plain class with a primary key beside attributes quoting function-local classes."""

    class _LocalValue:
        """Class visible only inside this function."""

    class _AnnotatedValue:
        """Class named only inside Annotated."""

    class _PlainQuotedLocalPrimaryKeyModel(SuperModelMixin):
        """Plain class whose lookups resolve quoted names nested in its hints."""

        user_id: PrimaryKey = 0
        values: list["_LocalValue"] = []
        annotated: Annotated["_AnnotatedValue", OtherAnnotation] | None = None

    return _PlainQuotedLocalPrimaryKeyModel
