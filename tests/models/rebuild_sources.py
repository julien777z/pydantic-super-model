from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, Generic, TypeVar

from pydantic import BaseModel

from pydantic_super_model import FieldNotImplemented, SuperModelPydanticMixin
from tests.models.metadata import PrimaryKey

if TYPE_CHECKING:
    from decimal import Decimal

ItemT = TypeVar("ItemT")


def create_relocated_model() -> type[SuperModelPydanticMixin]:
    """Create a model whose qualified name hides the function defining the class it names."""

    class _LocalValue(BaseModel):
        """Model visible only inside this function."""

    class _RelocatedModel(SuperModelPydanticMixin):
        """Model naming the function-local model and an unresolved type."""

        __qualname__ = "RelocatedModel"

        user_id: PrimaryKey = 0
        value: _LocalValue | None = None
        amount: Decimal | None = None

    return _RelocatedModel


class AmountModel(SuperModelPydanticMixin):
    """Model naming a type its module imports only for type checking."""

    user_id: PrimaryKey = 0
    amount: Decimal | None = None


class InheritingAmountModel(AmountModel):
    """Model whose unresolved field is inherited."""


class GenericAmountModel(SuperModelPydanticMixin, Generic[ItemT]):
    """Generic model naming a type its module imports only for type checking."""

    user_id: PrimaryKey = 0
    item: ItemT | None = None
    amount: Decimal | None = None


class MarkedAmountModel(SuperModelPydanticMixin):
    """Model whose not-implemented field names an unresolved type."""

    marked: Annotated[Decimal, FieldNotImplemented] | None = None


class MarkedAmountHolder(BaseModel):
    """Model holding a model whose names only a rebuild supplies."""

    inner: MarkedAmountModel
