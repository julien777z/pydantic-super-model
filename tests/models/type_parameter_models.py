from __future__ import annotations

from typing import Annotated, TypeVar

from pydantic_super_model import SuperModelMixin, SuperModelPydanticMixin
from tests.models.metadata import ColumnOptions, PrimaryKeyAnnotation

ValueT = TypeVar("ValueT")


class TypeParameterBox[ItemT](SuperModelMixin):
    """Plain class whose annotation names its own type parameter."""

    item: Annotated[ItemT, PrimaryKeyAnnotation] | None = None


class PydanticTypeParameterBox[ItemT](SuperModelPydanticMixin):
    """Model whose annotation names its own type parameter."""

    item: Annotated[ItemT, PrimaryKeyAnnotation] | None = None


class ModuleNamedBox[ValueT](SuperModelMixin):
    """Plain class whose type parameter shares its name with a module type variable."""

    item: ValueT


class ModuleNamedColumnBox(ModuleNamedBox[Annotated[str, ColumnOptions(name="argument")]]):
    """Plain class giving the shared-name parameter an argument that carries metadata."""


def create_locally_named_box() -> tuple[type[SuperModelMixin], type[object]]:
    """Create a class whose type parameter shares its name with a local type, and return both."""

    LocalT = str

    class _LocallyNamedBox[LocalT](SuperModelMixin):
        """Plain class whose annotation names its own type parameter."""

        item: Annotated[LocalT, PrimaryKeyAnnotation] | None = None

    return _LocallyNamedBox, LocalT
