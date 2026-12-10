import gc
from types import new_class
from typing import get_type_hints
from weakref import ref

import pytest
from annotated_types import Gt, Lt

from pydantic_super_model import SuperModelMixin, collect_annotated_fields
from tests.fixtures.model_kinds import ColumnModel, UserModel
from tests.models.metadata import (
    MAXIMUM_BOUND,
    MINIMUM_BOUND,
    ColumnOptions,
    OtherAnnotatedField,
    OtherAnnotation,
    PrimaryKey,
    PrimaryKeyAnnotation,
)
from tests.models.plain_user import FrozenPlainUser, PlainClassVariableConfig, PlainCountedUser
from tests.models.user import BoundedConfig, CountedUser, KeyedRecord
from tests.utils import create_annotated_field_info


class TestAnnotationLookup:
    """Test collecting annotated fields and declarations from classes and instances."""

    def test_collects_from_class(self, user_model: UserModel) -> None:
        """Test that a class yields the same matches as its instance, without values."""

        class_fields = collect_annotated_fields(user_model, PrimaryKey)
        instance_fields = collect_annotated_fields(user_model(user_id=1), PrimaryKey)

        assert class_fields == {
            "user_id": create_annotated_field_info(None, PrimaryKey, PrimaryKeyAnnotation)
        }
        assert class_fields == {
            name: field.model_copy(update={"value": None}) for name, field in instance_fields.items()
        }

    def test_matches_any_requested(self) -> None:
        """Test that fields matching any of several requested annotations are returned."""

        record = KeyedRecord(first=1, second=2)
        first = create_annotated_field_info(
            1, PrimaryKey, PrimaryKeyAnnotation, matched_metadata=(PrimaryKeyAnnotation,)
        )
        second = create_annotated_field_info(
            2, OtherAnnotatedField, OtherAnnotation, matched_metadata=(OtherAnnotation,)
        )

        assert collect_annotated_fields(record, OtherAnnotation) == {"second": second}
        assert collect_annotated_fields(record, PrimaryKeyAnnotation, OtherAnnotation) == {
            "first": first,
            "second": second,
        }

    @pytest.mark.parametrize("model", [BoundedConfig, BoundedConfig()], ids=["class", "instance"])
    def test_collects_field_constraints(self, model: object) -> None:
        """Test that constraints Pydantic moves from Field onto the field's metadata are collected."""

        fields = collect_annotated_fields(model, Gt, Lt)

        assert {name: field.matched_metadata for name, field in fields.items()} == {
            "minimum": (MINIMUM_BOUND,),
            "maximum": (MAXIMUM_BOUND,),
        }

    def test_omits_class_variables(self) -> None:
        """Test that a plain class's class variable is not treated as a declared field."""

        assert PlainClassVariableConfig.field_names_with_metadata(ColumnOptions) == {"column"}

        with pytest.raises(KeyError):
            PlainClassVariableConfig.field_metadata("DEFAULT_COLUMN", ColumnOptions)

    @pytest.mark.parametrize(
        ("model", "field_names"),
        [
            pytest.param(int, set[str](), id="built-in"),
            pytest.param(FrozenPlainUser, {"user_id"}, id="frozen-metaclass"),
        ],
    )
    def test_class_rejecting_attributes(self, model: type[object], field_names: set[str]) -> None:
        """Test that a class which cannot hold a cache is still looked up."""

        assert set(collect_annotated_fields(model, PrimaryKey)) == field_names

    @pytest.mark.parametrize("model", [CountedUser, PlainCountedUser], ids=["pydantic", "plain"])
    def test_resolves_type_hints_once(
        self, monkeypatch: pytest.MonkeyPatch, model: type[SuperModelMixin]
    ) -> None:
        """Test that repeated lookups on one class resolve its type hints only once."""

        resolved: list[type[object]] = []

        def _counting_type_hints(model_type: type[object], include_extras: bool) -> dict[str, object]:
            """Record each resolution before delegating to the standard library."""

            resolved.append(model_type)

            return get_type_hints(model_type, include_extras=include_extras)

        monkeypatch.setattr("pydantic_super_model.lib.annotation_lookup.get_type_hints", _counting_type_hints)

        lookups = [model().get_annotated_fields(PrimaryKey) for _ in range(3)]

        assert lookups == [{"user_id": create_annotated_field_info(0, PrimaryKey, PrimaryKeyAnnotation)}] * 3
        assert resolved == [model]

    def test_frees_looked_up_class(self, column_model: ColumnModel) -> None:
        """Test that a run-time class whose hints name it stays collectable once looked up."""

        runtime_config: type[SuperModelMixin] = new_class("RuntimeColumnConfig", (column_model,))
        runtime_config.__annotations__ = {"parent": runtime_config | None}
        runtime_config_ref = ref(runtime_config)

        assert [item.name for item in runtime_config.field_metadata("bare", ColumnOptions)] == ["bare"]
        assert set(collect_annotated_fields(runtime_config, ColumnOptions)) == {"bare", "optional", "nested"}

        del runtime_config
        gc.collect()

        assert runtime_config_ref() is None
