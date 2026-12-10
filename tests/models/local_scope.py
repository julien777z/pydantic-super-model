from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, PrivateAttr

from pydantic_super_model import FieldNotImplemented, SuperModelMixin, SuperModelPydanticMixin
from tests.models.metadata import PrimaryKey


def create_local_reference_model() -> type[SuperModelPydanticMixin]:
    """Create a model whose field names a class only this function's scope holds."""

    class _LocalValue(BaseModel):
        """Model visible only inside this function."""

    class _LocalReferenceModel(SuperModelPydanticMixin):
        """Model referring to the function-local model under postponed annotations."""

        value: _LocalValue | None = None

    return _LocalReferenceModel


def create_marked_local_reference_model() -> type[SuperModelPydanticMixin]:
    """Create a local-reference model that also has a field marked as not implemented."""

    class _LocalValue(BaseModel):
        """Model visible only inside this function."""

    class _MarkedLocalReferenceModel(SuperModelPydanticMixin):
        """Model referring to the function-local model, with a field marked as not implemented."""

        value: _LocalValue | None = None
        marked: Annotated[int, FieldNotImplemented] = 1

    return _MarkedLocalReferenceModel


def create_private_local_reference_model() -> type[SuperModelPydanticMixin]:
    """Create a local-reference model that also has a private attribute."""

    class _LocalValue(BaseModel):
        """Model visible only inside this function."""

    class _PrivateLocalReferenceModel(SuperModelPydanticMixin):
        """Model whose private attribute names the function-local model."""

        value: _LocalValue | None = None
        _note: _LocalValue | None = PrivateAttr(default=None)

    return _PrivateLocalReferenceModel


def create_marked_private_local_reference_model() -> type[SuperModelPydanticMixin]:
    """Create a model whose not-implemented private attribute names a function-local class."""

    class _LocalValue(BaseModel):
        """Model visible only inside this function."""

    class _MarkedPrivateLocalReferenceModel(SuperModelPydanticMixin):
        """Model whose not-implemented private attribute names the function-local model."""

        _legacy: Annotated[_LocalValue, FieldNotImplemented] = PrivateAttr(default_factory=_LocalValue)

    return _MarkedPrivateLocalReferenceModel


def create_local_primary_key_model() -> type[SuperModelPydanticMixin]:
    """Create a model with a primary key beside a field naming a function-local class."""

    class _LocalValue(BaseModel):
        """Model visible only inside this function."""

    class _LocalPrimaryKeyModel(SuperModelPydanticMixin):
        """Model whose lookups resolve a hint naming the function-local model."""

        user_id: PrimaryKey = 0
        value: _LocalValue | None = None

    return _LocalPrimaryKeyModel


def create_plain_local_primary_key_model() -> type[SuperModelMixin]:
    """Create a plain class with a primary key beside an attribute naming a function-local class."""

    class _LocalValue:
        """Class visible only inside this function."""

    class _PlainLocalPrimaryKeyModel(SuperModelMixin):
        """Plain class whose lookups resolve a hint naming the function-local class."""

        user_id: PrimaryKey = 0
        value: _LocalValue | None = None

    return _PlainLocalPrimaryKeyModel
