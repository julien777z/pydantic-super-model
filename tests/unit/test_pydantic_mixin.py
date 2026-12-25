from collections.abc import Callable
from decimal import Decimal
from typing import get_args

import pytest
from pydantic.errors import PydanticUndefinedAnnotation

from pydantic_super_model import FieldNotImplemented, SuperModelPydanticMixin, collect_annotated_fields
from tests.models.local_scope import (
    create_marked_local_reference_model,
    create_marked_private_local_reference_model,
    create_model_completed_by_lookup,
    create_model_rebuilt_by_enclosing_function,
    create_model_rebuilt_by_outermost_function,
    create_private_local_reference_model,
    create_rebuilt_later_reference_model,
)
from tests.models.metadata import ColumnOptions, PrimaryKey, RecordingAnnotation
from tests.models.postponed_annotations import (
    GenericAmountModel,
    InheritingAmountModel,
    MarkedAmountHolder,
    MarkedAmountModel,
    create_relocated_model,
    create_unresolved_model,
)
from tests.models.rebuilt_models import ModuleRebuiltModel, create_namespace_rebuilt_model
from tests.models.user import (
    BareMarkerFieldModel,
    NotImplementedPrivateAttributeModel,
    OptionalNotImplementedFieldModel,
    OptionalPrimaryKeyUser,
    PrivateAttributeUser,
    create_recorded_model,
)


class TestSuperModelPydanticMixin:
    """Test that construction validates markers, rebuilds keep names and unset None values are omitted."""

    @pytest.mark.parametrize(
        "value",
        [pytest.param(1, id="truthy"), pytest.param(0, id="falsy"), pytest.param(None, id="none")],
    )
    def test_rejects_marked_field(self, value: int | None) -> None:
        """Test that setting a not-implemented field raises, whatever its value."""

        with pytest.raises(NotImplementedError):
            OptionalNotImplementedFieldModel(test_field=value)

    def test_rejects_field_typed_as_marker(self) -> None:
        """Test that a field whose type is the marker itself is rejected."""

        with pytest.raises(NotImplementedError):
            BareMarkerFieldModel(test_field=FieldNotImplemented())

    def test_rejects_marked_private_attribute(self) -> None:
        """Test that constructing a model with a not-implemented private attribute raises."""

        with pytest.raises(NotImplementedError):
            NotImplementedPrivateAttributeModel()

    def test_checks_markers_once_per_class(self) -> None:
        """Test that constructing many instances of one model checks its markers only once."""

        annotation = RecordingAnnotation()
        model = create_recorded_model(annotation)

        model.model_validate({"user_id": 1})

        assert FieldNotImplemented in annotation.comparisons

        annotation.comparisons.clear()

        model.model_validate({"user_id": 2})

        assert not annotation.comparisons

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
            pytest.param(create_model_rebuilt_by_outermost_function, id="outermost-function"),
            pytest.param(create_model_completed_by_lookup, id="lookup"),
        ],
    )
    def test_rebuild_resolves_later_local_reference(
        self, create_model: Callable[[], type[SuperModelPydanticMixin]]
    ) -> None:
        """Test that a model rebuilt after a later function-local class exists constructs and is looked up."""

        assert set(create_model()().get_annotated_fields(PrimaryKey)) == {"user_id"}

    def test_rebuild_keeps_module_names(self) -> None:
        """Test that lookups resolve the names a rebuild took from the module calling it."""

        assert set(ModuleRebuiltModel().get_annotated_fields(PrimaryKey)) == {"user_id"}

    def test_rebuild_keeps_explicit_names(self) -> None:
        """Test that lookups resolve the names a rebuild took from an explicit namespace."""

        assert set(create_namespace_rebuilt_model()().get_annotated_fields(PrimaryKey)) == {"user_id"}

    @pytest.mark.parametrize(
        ("supplied_names", "amount_type"),
        [
            pytest.param({"Decimal": int}, int, id="replaced"),
            pytest.param(dict[str, object](), Decimal, id="kept"),
        ],
    )
    def test_forced_rebuild_names(self, supplied_names: dict[str, object], amount_type: type[object]) -> None:
        """Test that a forced rebuild replaces the names it supplies and keeps those supplied before."""

        model = create_namespace_rebuilt_model()
        model.model_rebuild(force=True, _types_namespace=supplied_names)

        amount = collect_annotated_fields(model, ColumnOptions)["amount"]

        assert get_args(amount.annotation)[0] is amount_type

    def test_rebuild_raises_on_unresolved_name(self) -> None:
        """Test that rebuilding a model whose names are still missing raises."""

        with pytest.raises(PydanticUndefinedAnnotation):
            create_unresolved_model().model_rebuild()

    def test_rebuild_keeps_creation_names(self) -> None:
        """Test that a rebuilt model still resolves the names Pydantic kept when it was created."""

        model = create_relocated_model()

        model.model_rebuild(_types_namespace={"Decimal": Decimal})

        assert set(model().get_annotated_fields(PrimaryKey)) == {"user_id"}

    def test_rebuild_prefers_module_names(self) -> None:
        """Test that a rebuild's caller cannot replace a name the model's own module defines."""

        model = create_unresolved_model()

        model.model_rebuild(_types_namespace={"Decimal": Decimal, "PrimaryKey": int})

        assert set(model().get_annotated_fields(PrimaryKey)) == {"user_id"}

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

    def test_private_attributes_are_declarations(self) -> None:
        """Test that an annotated private attribute is reported as a declaration but not as a field."""

        user = PrivateAttributeUser(user_id=1)

        assert set(user.get_annotated_fields(PrimaryKey)) == {"user_id"}
        assert set(user.get_annotated_declarations(PrimaryKey)) == {"user_id", "_note"}
