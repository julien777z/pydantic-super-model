from __future__ import annotations

from typing import TYPE_CHECKING, Annotated

from pydantic import BaseModel, Field

from pydantic_super_model import SuperModelPydanticMixin
from tests.models.metadata import MAXIMUM_BOUND, ColumnOptions, PrimaryKey

if TYPE_CHECKING:
    from decimal import Decimal


class PostponedConstraintConfig(SuperModelPydanticMixin):
    """Model whose postponed annotation and Field both carry metadata."""

    column: Annotated[int, ColumnOptions(name="column")] = Field(default=1, lt=MAXIMUM_BOUND.lt)


class PostponedLaterConfig(SuperModelPydanticMixin):
    """Model whose metadata wraps a class declared after it."""

    later: Annotated[LaterValue | None, ColumnOptions(name="later")] = None


class LaterValue(BaseModel):
    """Model declared after the model that refers to it."""


def create_unresolved_model() -> type[SuperModelPydanticMixin]:
    """Create a model naming a function-local class and a type its module imports only for type checking."""

    class _LocalValue(BaseModel):
        """Model visible only inside this function."""

    class _UnresolvedModel(SuperModelPydanticMixin):
        """Model that completes once a rebuild supplies the type."""

        user_id: PrimaryKey = 0
        amount: Annotated[Decimal, ColumnOptions(name="amount")] | None = None
        value: _LocalValue | None = None

    return _UnresolvedModel
