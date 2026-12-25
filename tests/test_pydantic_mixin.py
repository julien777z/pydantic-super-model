from collections.abc import Callable
from decimal import Decimal
from types import new_class

import pytest

from pydantic_super_model import FieldNotImplemented, SuperModelPydanticMixin
from tests.fixtures.annotation_matches import AnnotationMatches
from tests.models.local_scope import (
    create_marked_local_reference_model,
    create_marked_private_local_reference_model,
    create_model_rebuilt_by_enclosing_function,
    create_private_local_reference_model,
    create_rebuilt_later_reference_model,
)
from tests.models.metadata import PrimaryKey
from tests.models.rebuild_sources import (
    AmountModel,
    GenericAmountModel,
    InheritingAmountModel,
    MarkedAmountHolder,
    MarkedAmountModel,
    create_relocated_model,
)
from tests.models.rebuilt_models import ModuleRebuiltModel, NamespaceRebuiltModel
from tests.models.user import (
    BareMarkerFieldModel,
    NotImplementedFieldModel,
    NotImplementedPrivateAttributeModel,
    OptionalNotImplementedFieldModel,
    OptionalPrimaryKeyUser,
    PrivateAttributeUser,
    User,
)


class TestSuperModelPydanticMixin:
    """Test the Pydantic mixin's automatic validation and unset-None filtering."""

    @pytest.mark.parametrize("value", [pytest.param(1, id="truthy"), pytest.param(0, id="falsy")])
    def test_rejects_marked_field(self, value: int) -> None:
        """Test that constructing a model with a not-implemented field raises, whatever its value."""

        with pytest.raises(NotImplementedError):
            NotImplementedFieldModel(test_field=value)

    def test_rejects_field_typed_as_marker(self) -> None:
        """Test that a field whose type is the marker itself is rejected."""

        with pytest.raises(NotImplementedError):
            BareMarkerFieldModel(test_field=FieldNotImplemented())

    def test_rejects_marked_private_attribute(self) -> None:
        """Test that constructing a model with a not-implemented private attribute raises."""

        with pytest.raises(NotImplementedError):
            NotImplementedPrivateAttributeModel()

    def test_checks_markers_once_per_class(self, annotation_matches: AnnotationMatches) -> None:
        """Test that constructing many instances of one model checks its markers only once."""

        runtime_user = new_class("RuntimeUser", (User,))

        runtime_user(user_id=1)

        assert annotation_matches

        annotation_matches.clear()

        runtime_user(user_id=2)

        assert not annotation_matches

    def test_allows_unset_marked_field(self) -> None:
        """Test that an unset optional not-implemented field is left out of validation."""

        assert not OptionalNotImplementedFieldModel().get_annotated_declarations(FieldNotImplemented)

    def test_constructs_with_local_private_attribute(self) -> None:
        """Test that a model whose private attribute names a function-local class constructs."""

        assert create_private_local_reference_model()().model_fields_set == set()

    @pytest.mark.parametrize(
        "create_model",
        [
            pytest.param(create_marked_local_reference_model, id="field"),
            pytest.param(create_marked_private_local_reference_model, id="private-attribute"),
        ],
    )
    def test_rejects_marked_local_reference(
        self, create_model: Callable[[], type[SuperModelPydanticMixin]]
    ) -> None:
        """Test that a not-implemented declaration is rejected when hints name a function-local class."""

        with pytest.raises(NotImplementedError):
            create_model()()

    @pytest.mark.parametrize(
        "create_model",
        [
            pytest.param(create_rebuilt_later_reference_model, id="same-function"),
            pytest.param(create_model_rebuilt_by_enclosing_function, id="enclosing-function"),
        ],
    )
    def test_rebuild_resolves_later_local_reference(
        self, create_model: Callable[[], type[SuperModelPydanticMixin]]
    ) -> None:
        """Test that a model rebuilt after a later function-local class exists constructs and is looked up."""

        assert set(create_model()().get_annotated_fields(PrimaryKey)) == {"user_id"}

    @pytest.mark.parametrize(
        "model",
        [
            pytest.param(ModuleRebuiltModel, id="calling-module"),
            pytest.param(NamespaceRebuiltModel, id="explicit-namespace"),
        ],
    )
    def test_rebuild_keeps_supplied_names(self, model: type[SuperModelPydanticMixin]) -> None:
        """Test that lookups resolve the names a rebuild took from its caller or an explicit namespace."""

        assert set(model().get_annotated_fields(PrimaryKey)) == {"user_id"}

    def test_rebuild_keeps_creation_names(self) -> None:
        """Test that a rebuilt model still resolves the names Pydantic kept when it was created."""

        model = create_relocated_model()

        model.model_rebuild(_types_namespace={"Decimal": Decimal})

        assert set(model().get_annotated_fields(PrimaryKey)) == {"user_id"}

    def test_rebuild_prefers_module_names(self) -> None:
        """Test that a rebuild's caller cannot replace a name the model's own module defines."""

        AmountModel.model_rebuild(_types_namespace={"Decimal": Decimal, "PrimaryKey": int})

        assert set(AmountModel().get_annotated_fields(PrimaryKey)) == {"user_id"}

    @pytest.mark.parametrize(
        "model",
        [
            pytest.param(InheritingAmountModel, id="inherited"),
            pytest.param(GenericAmountModel[int], id="parametrized"),
        ],
    )
    def test_rebuild_resolves_base_annotations(self, model: type[SuperModelPydanticMixin]) -> None:
        """Test that names supplied to a rebuild resolve the annotations of the classes it derives from."""

        model.model_rebuild(_types_namespace={"Decimal": Decimal})

        assert set(model().get_annotated_fields(PrimaryKey)) == {"user_id"}

    def test_rebuild_finds_marker(self) -> None:
        """Test that a marker unresolved while a holder validated the model is found once it is rebuilt."""

        MarkedAmountHolder.model_rebuild(_types_namespace={"Decimal": Decimal})

        MarkedAmountHolder.model_validate({"inner": {}})

        MarkedAmountModel.model_rebuild(_types_namespace={"Decimal": Decimal})

        with pytest.raises(NotImplementedError):
            MarkedAmountModel(marked=Decimal(1))

    def test_omits_unset_none(self) -> None:
        """Test that a default None the caller never supplied is not returned."""

        assert not OptionalPrimaryKeyUser().get_annotated_fields(PrimaryKey)

    def test_omits_private_attributes(self) -> None:
        """Test that a private attribute carrying the annotation is not reported as a field."""

        assert set(PrivateAttributeUser(user_id=1).get_annotated_fields(PrimaryKey)) == {"user_id"}
