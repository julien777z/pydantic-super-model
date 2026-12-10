import pytest

from pydantic_super_model import FieldNotImplemented
from tests.models.metadata import PrimaryKey
from tests.models.user import (
    NotImplementedFieldModel,
    NotImplementedPrivateAttributeModel,
    OptionalNotImplementedFieldModel,
    OptionalPrimaryKeyUser,
    PrivateAttributeUser,
)


class TestSuperModelPydanticMixin:
    """Test the Pydantic mixin's automatic validation and unset-None filtering."""

    @pytest.mark.parametrize("value", [pytest.param(1, id="truthy"), pytest.param(0, id="falsy")])
    def test_rejects_marked_field(self, value: int) -> None:
        """Test that constructing a model with a not-implemented field raises, whatever its value."""

        with pytest.raises(NotImplementedError):
            NotImplementedFieldModel(test_field=value)

    def test_rejects_marked_private_attribute(self) -> None:
        """Test that constructing a model with a not-implemented private attribute raises."""

        with pytest.raises(NotImplementedError):
            NotImplementedPrivateAttributeModel()

    def test_allows_unset_marked_field(self) -> None:
        """Test that an unset optional not-implemented field is left out of validation."""

        assert not OptionalNotImplementedFieldModel().get_annotated_declarations(FieldNotImplemented)

    def test_omits_unset_none(self) -> None:
        """Test that a default None the caller never supplied is not returned."""

        assert not OptionalPrimaryKeyUser().get_annotated_fields(PrimaryKey)

    def test_omits_private_attributes(self) -> None:
        """Test that a private attribute carrying the annotation is not reported as a field."""

        assert set(PrivateAttributeUser(user_id=1).get_annotated_fields(PrimaryKey)) == {"user_id"}
