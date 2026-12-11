from __future__ import annotations

from typing import Annotated

from pydantic_super_model import SuperModelMixin, SuperModelPydanticMixin
from tests.models.metadata import PrimaryKeyAnnotation


class TypeParameterBox[ItemT](SuperModelMixin):
    """Plain class whose annotation names its own type parameter."""

    item: Annotated[ItemT, PrimaryKeyAnnotation] | None = None


class PydanticTypeParameterBox[ItemT](SuperModelPydanticMixin):
    """Model whose annotation names its own type parameter."""

    item: Annotated[ItemT, PrimaryKeyAnnotation] | None = None
