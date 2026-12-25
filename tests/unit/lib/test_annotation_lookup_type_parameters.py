import pytest

from pydantic_super_model import SuperModelMixin, collect_annotated_fields
from tests.fixtures.model_kinds import MODEL_KINDS
from tests.models.metadata import PrimaryKeyAnnotation
from tests.models.type_parameter_models import PydanticTypeParameterBox, TypeParameterBox


class TestAnnotationLookupTypeParameters:
    """Test lookups on classes declaring type parameters with Python 3.12 syntax."""

    @pytest.mark.parametrize("model", [PydanticTypeParameterBox, TypeParameterBox], ids=MODEL_KINDS)
    def test_resolves_own_type_parameter(self, model: type[SuperModelMixin]) -> None:
        """Test that a postponed annotation naming the class's own type parameter is looked up."""

        item = collect_annotated_fields(model, PrimaryKeyAnnotation)["item"]

        assert item.matched_metadata == (PrimaryKeyAnnotation,)
