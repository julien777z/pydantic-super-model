from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel

from pydantic_super_model import FieldNotImplemented, SuperModelPydanticMixin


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
