from typing import Annotated

from pydantic_super_model import SuperModelMixin
from tests.models.metadata import ColumnOptions, PrimaryKey


def create_later_local_reference_model() -> type[SuperModelMixin]:
    """Create a class whose deferred annotation names a function-local class defined after it."""

    class _EarlyReferenceModel(SuperModelMixin):
        """Class naming a function-local class before the function defines it."""

        user_id: PrimaryKey = 0
        later: _LaterValue | None = None

    class _LaterValue:
        """Class the function defines after the class naming it."""

    return _EarlyReferenceModel


def create_unpacked_options_model(column_name: str) -> type[SuperModelMixin]:
    """Create a class whose deferred annotation builds metadata by unpacking a function-local mapping."""

    options = {"name": column_name}

    class _UnpackedOptionsModel(SuperModelMixin):
        """Class whose column options unpack the function's mapping."""

        column: Annotated[str, ColumnOptions(**options)] = ""

    return _UnpackedOptionsModel
