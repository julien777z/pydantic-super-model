import pytest

from pydantic_super_model import SuperModelMixin, collect_annotated_fields
from tests.fixtures.model_kinds import MODEL_KINDS
from tests.models.metadata import ColumnOptions, PrimaryKeyAnnotation
from tests.models.type_parameter_models import (
    ModuleNamedColumnBox,
    PydanticTypeParameterBox,
    TypeParameterBox,
    create_locally_named_box,
)


class TestAnnotationLookupTypeParameters:
    """Test that classes declaring type parameters with Python 3.12 syntax are looked up."""

    @pytest.mark.parametrize("model", [PydanticTypeParameterBox, TypeParameterBox], ids=MODEL_KINDS)
    def test_resolves_postponed_reference(self, model: type[SuperModelMixin]) -> None:
        """Test that a postponed annotation naming the class's own type parameter is looked up."""

        item = collect_annotated_fields(model, PrimaryKeyAnnotation)["item"]

        assert item.matched_metadata == (PrimaryKeyAnnotation,)

    def test_parameter_precedes_local_name(self) -> None:
        """Test that a class's type parameter is used instead of a local type of the same name."""

        model, local_type = create_locally_named_box()

        assert set(collect_annotated_fields(model, PrimaryKeyAnnotation)) == {"item"}
        assert not collect_annotated_fields(model, local_type)

    def test_parameter_precedes_module_name(self) -> None:
        """Test that a type parameter sharing a module variable's name still binds its argument."""

        assert set(collect_annotated_fields(ModuleNamedColumnBox, ColumnOptions)) == {"item"}
