from collections.abc import Callable
from inspect import signature

import pytest
from pydantic import BaseModel
from pydantic._internal._model_construction import build_lenient_weakvaluedict, unpack_lenient_weakvaluedict

from pydantic_super_model import FieldNotImplemented, SuperModelPydanticMixin
from tests.models.local_scope import (
    create_local_reference_model,
    create_marked_local_reference_model,
    create_marked_private_local_reference_model,
    create_private_local_reference_model,
    create_rebuilt_later_reference_model,
)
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

    @pytest.mark.parametrize(
        "create_model",
        [
            pytest.param(create_local_reference_model, id="fields-only"),
            pytest.param(create_private_local_reference_model, id="private-attribute"),
        ],
    )
    def test_constructs_with_local_reference(
        self, create_model: Callable[[], type[SuperModelPydanticMixin]]
    ) -> None:
        """Test that a model naming a function-local class under postponed annotations constructs."""

        assert create_model()().model_fields_set == set()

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

    def test_rebuild_resolves_later_local_reference(self) -> None:
        """Test that a model rebuilt after a later function-local class exists constructs and is looked up."""

        assert set(create_rebuilt_later_reference_model()().get_annotated_fields(PrimaryKey)) == {"user_id"}

    def test_pydantic_offers_rebuild_namespace(self) -> None:
        """Test that Pydantic keeps the rebuild parameters, namespace attribute and helper the lookups use."""

        assert {"_parent_namespace_depth", "_types_namespace"} <= set(
            signature(BaseModel.model_rebuild).parameters
        )

        assert hasattr(BaseModel, "__pydantic_parent_namespace__")

        namespace: dict[str, object] = {"model": BaseModel, "number": 1}

        assert unpack_lenient_weakvaluedict(build_lenient_weakvaluedict(namespace)) == namespace

    def test_omits_unset_none(self) -> None:
        """Test that a default None the caller never supplied is not returned."""

        assert not OptionalPrimaryKeyUser().get_annotated_fields(PrimaryKey)

    def test_omits_private_attributes(self) -> None:
        """Test that a private attribute carrying the annotation is not reported as a field."""

        assert set(PrivateAttributeUser(user_id=1).get_annotated_fields(PrimaryKey)) == {"user_id"}
