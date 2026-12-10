import gc
from types import new_class
from typing import Final
from weakref import ref

import pytest
from annotated_types import Gt, Lt

from pydantic_super_model import SuperModelMixin
from pydantic_super_model.lib.annotation_lookup import collect_annotated_fields
from tests.models.annotated_field_info import build_field_info
from tests.models.metadata import (
    MAXIMUM_BOUND,
    MINIMUM_BOUND,
    ColumnOptions,
    PrimaryKey,
    PrimaryKeyAnnotation,
    SearchOptions,
)
from tests.models.plain_user import FrozenPlainUser, PlainClassVariableConfig, PlainColumnConfig, PlainUser
from tests.models.user import BoundedConfig, ColumnConfig, InheritedColumnChild, UnionColumnConfig, User

COLUMN_CONFIGS: Final = [
    pytest.param(ColumnConfig, id="pydantic"),
    pytest.param(PlainColumnConfig, id="plain"),
]


@pytest.mark.parametrize("model", COLUMN_CONFIGS)
class TestFieldMetadata:
    """Test that class-level field metadata resolves for every annotation shape."""

    def test_returns_metadata_of_a_bare_annotated_field(self, model: type[SuperModelMixin]) -> None:
        """Test that metadata hoisted onto a bare Annotated field is returned."""

        assert [item.name for item in model.field_metadata("bare", ColumnOptions)] == ["bare"]

    def test_returns_metadata_nested_in_an_optional_union(self, model: type[SuperModelMixin]) -> None:
        """Test that metadata nested inside an optional union member is returned."""

        assert [item.name for item in model.field_metadata("optional", ColumnOptions)] == ["optional"]

    def test_returns_every_metadata_instance_of_a_nested_annotated_field(
        self,
        model: type[SuperModelMixin],
    ) -> None:
        """Test that each metadata instance of a nested Annotated field is returned in order."""

        assert [item.name for item in model.field_metadata("nested", ColumnOptions)] == ["inner", "outer"]

    def test_returns_empty_for_a_field_without_metadata(self, model: type[SuperModelMixin]) -> None:
        """Test that a field carrying no metadata returns an empty tuple."""

        assert model.field_metadata("unannotated", ColumnOptions) == ()

    def test_excludes_metadata_of_an_unrequested_type(self, model: type[SuperModelMixin]) -> None:
        """Test that metadata of a type that was not requested is excluded."""

        assert [type(item) for item in model.field_metadata("bare", SearchOptions)] == [SearchOptions]

    def test_returns_metadata_of_every_requested_type(self, model: type[SuperModelMixin]) -> None:
        """Test that metadata of each requested type is returned in declaration order."""

        metadata = model.field_metadata("bare", ColumnOptions, SearchOptions)

        assert [type(item) for item in metadata] == [ColumnOptions, SearchOptions]

    def test_returns_empty_when_no_metadata_types_are_requested(
        self,
        model: type[SuperModelMixin],
    ) -> None:
        """Test that requesting no metadata types returns an empty tuple."""

        assert model.field_metadata("bare") == ()

    @pytest.mark.parametrize(
        "metadata_types",
        [pytest.param((ColumnOptions,), id="with-types"), pytest.param((), id="without-types")],
    )
    def test_raises_for_an_undeclared_field(
        self,
        model: type[SuperModelMixin],
        metadata_types: tuple[type[object], ...],
    ) -> None:
        """Test that an undeclared field raises whether or not metadata types are requested."""

        with pytest.raises(KeyError):
            model.field_metadata("missing", *metadata_types)

    def test_does_not_keep_a_looked_up_class_alive(self, model: type[SuperModelMixin]) -> None:
        """Test that looking up a class created at run time, even one whose hints name it, leaves it collectable."""

        runtime_config: type[SuperModelMixin] = new_class("RuntimeColumnConfig", (model,))
        runtime_config.__annotations__ = {"parent": runtime_config | None}
        runtime_config_ref = ref(runtime_config)

        assert [item.name for item in runtime_config.field_metadata("bare", ColumnOptions)] == ["bare"]
        assert set(collect_annotated_fields(runtime_config, ColumnOptions)) == {"bare", "optional", "nested"}

        del runtime_config
        gc.collect()

        assert runtime_config_ref() is None


@pytest.mark.parametrize("model", COLUMN_CONFIGS)
class TestFirstFieldMetadata:
    """Test that class-level single metadata resolution returns the first match."""

    def test_returns_the_first_metadata_instance(self, model: type[SuperModelMixin]) -> None:
        """Test that the first metadata instance carried by the field is returned."""

        first = model.first_field_metadata("nested", ColumnOptions)

        assert first is not None
        assert first.name == "inner"

    def test_returns_none_for_a_field_without_metadata(self, model: type[SuperModelMixin]) -> None:
        """Test that a field carrying no metadata of the requested type returns None."""

        assert model.first_field_metadata("unannotated", ColumnOptions) is None


@pytest.mark.parametrize("model", COLUMN_CONFIGS)
class TestFieldNamesWithMetadata:
    """Test that class-level field name resolution selects fields by metadata type."""

    def test_returns_every_field_carrying_the_metadata_type(self, model: type[SuperModelMixin]) -> None:
        """Test that every field whose annotation carries the requested type is returned."""

        assert model.field_names_with_metadata(ColumnOptions) == frozenset({"bare", "optional", "nested"})

    def test_returns_only_the_fields_carrying_a_narrower_metadata_type(
        self,
        model: type[SuperModelMixin],
    ) -> None:
        """Test that only fields carrying the requested type are returned when other metadata exists."""

        assert model.field_names_with_metadata(SearchOptions) == frozenset({"bare"})

    def test_returns_every_field_carrying_any_requested_type(self, model: type[SuperModelMixin]) -> None:
        """Test that fields carrying any of several requested types are returned."""

        assert model.field_names_with_metadata(ColumnOptions, SearchOptions) == frozenset(
            {"bare", "optional", "nested"}
        )

    def test_returns_empty_when_no_metadata_types_are_requested(
        self,
        model: type[SuperModelMixin],
    ) -> None:
        """Test that requesting no metadata types returns an empty set."""

        assert model.field_names_with_metadata() == frozenset()


class TestClassLevelAnnotatedFields:
    """Test that annotated fields are collected from a class as well as an instance."""

    def test_collects_pydantic_class_fields_without_values(self) -> None:
        """Test that a Pydantic model class yields its annotated fields with no values."""

        assert collect_annotated_fields(User, PrimaryKey) == {
            "id": build_field_info(None, PrimaryKey, PrimaryKeyAnnotation)
        }

    def test_collects_plain_class_fields_without_values(self) -> None:
        """Test that a plain class yields its annotated fields with no values."""

        assert collect_annotated_fields(PlainUser, PrimaryKey) == {
            "id": build_field_info(None, PrimaryKey, PrimaryKeyAnnotation)
        }

    @pytest.mark.parametrize(
        ("model", "field_names"),
        [
            pytest.param(int, set[str](), id="built-in"),
            pytest.param(FrozenPlainUser, {"id"}, id="frozen-metaclass"),
        ],
    )
    def test_collects_from_a_class_that_rejects_new_attributes(
        self,
        model: type[object],
        field_names: set[str],
    ) -> None:
        """Test that a class which cannot hold a cache is still looked up."""

        assert set(collect_annotated_fields(model, PrimaryKey)) == field_names

    @pytest.mark.parametrize("model", [BoundedConfig, BoundedConfig()], ids=["class", "instance"])
    def test_collects_field_constraints(self, model: object) -> None:
        """Test that constraints Pydantic moves from Field onto the field's metadata are collected."""

        fields = collect_annotated_fields(model, Gt, Lt)

        assert {name: field.matched_metadata for name, field in fields.items()} == {
            "minimum": (MINIMUM_BOUND,),
            "maximum": (MAXIMUM_BOUND,),
        }

    def test_collects_the_same_fields_as_an_instance(self) -> None:
        """Test that a class yields the same fields as one of its instances."""

        instance_fields = collect_annotated_fields(User(id=1, name="John Doe"), PrimaryKey)
        class_fields = collect_annotated_fields(User, PrimaryKey)

        assert list(class_fields) == list(instance_fields)
        assert class_fields["id"] == instance_fields["id"].model_copy(update={"value": None})

    def test_returns_empty_when_no_annotations_are_requested(self) -> None:
        """Test that requesting no annotations from a class returns an empty mapping."""

        assert not collect_annotated_fields(User)


class TestInheritedClassMetadata:
    """Test that class-level metadata resolves across inheritance."""

    def test_resolves_metadata_declared_on_a_base_class(self) -> None:
        """Test that metadata for fields a subclass inherits is resolved."""

        assert InheritedColumnChild.field_names_with_metadata(ColumnOptions) == frozenset(
            {"identifier", "label"}
        )
        assert [item.name for item in InheritedColumnChild.field_metadata("identifier", ColumnOptions)] == [
            "identifier"
        ]


class TestMetadataAcrossAnnotationShapes:
    """Test that metadata is resolved from shapes a single annotation walk can miss."""

    def test_returns_metadata_from_every_union_member(self) -> None:
        """Test that a union carrying two metadata types reports both of them."""

        metadata = UnionColumnConfig.field_metadata("column", ColumnOptions, SearchOptions)

        assert [type(item) for item in metadata] == [ColumnOptions, SearchOptions]

    def test_omits_class_variables_from_a_plain_class(self) -> None:
        """Test that a plain class's class variable is not treated as a declared field."""

        assert PlainClassVariableConfig.field_names_with_metadata(ColumnOptions) == frozenset({"column"})

        with pytest.raises(KeyError):
            PlainClassVariableConfig.field_metadata("DEFAULT_COLUMN", ColumnOptions)
