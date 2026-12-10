from pydantic_super_model import SuperModelMixin
from tests.models.metadata import PrimaryKey


def create_later_local_reference_model() -> type[SuperModelMixin]:
    """Create a class whose deferred annotation names a function-local class defined after it."""

    class _EarlyReferenceModel(SuperModelMixin):
        """Class naming a function-local class before the function defines it."""

        user_id: PrimaryKey = 0
        later: _LaterValue | None = None

    class _LaterValue:
        """Class the function defines after the class naming it."""

    return _EarlyReferenceModel
