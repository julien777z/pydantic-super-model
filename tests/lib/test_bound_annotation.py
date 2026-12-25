from typing import Annotated, get_args

import pytest

from pydantic_super_model import SuperModelMixin, collect_annotated_fields, find_annotation_match
from tests.fixtures.model_kinds import MODEL_KINDS, AliasedModel
from tests.models.metadata import (
    ColumnOptions,
    NestedAliasedColumnField,
    PrimaryKeyAnnotation,
    SearchOptions,
    TaggedColumnField,
)
from tests.models.plain_user import (
    PlainDerivedColumnConfig,
    PlainFinalConfig,
    PlainForwardedColumnConfig,
    PlainGenericColumnConfig,
    PlainParameterAliasConfig,
    PlainTwoArgumentConfig,
)
from tests.models.user import (
    DerivedColumnConfig,
    FinalConfig,
    GenericColumnConfig,
    NestedUnionUser,
    ParametrizedColumnConfig,
    TwoArgumentConfig,
    UnionColumnConfig,
)
from tests.utils import create_annotated_field_info


class TestBoundAnnotation:
    """Test resolving metadata through aliases, unions and nested Annotated layers."""

    @pytest.mark.parametrize(
        ("field", "names"),
        [
            pytest.param("column", ["alias"], id="optional-alias"),
            pytest.param("generic", ["generic"], id="specialized"),
            pytest.param("identity", ["argument"], id="identity"),
            pytest.param("nested_identity", ["nested-argument"], id="nested-identity"),
            pytest.param("forwarded", ["forwarded-argument"], id="forwarded"),
            pytest.param("nested_forwarded", ["nested-forwarded"], id="nested-forwarded"),
            pytest.param("scoped", [], id="free-parameter"),
        ],
    )
    def test_alias_field_metadata(
        self,
        aliased_model: AliasedModel,
        field: str,
        names: list[str],
    ) -> None:
        """Test that metadata reached through an alias is returned for the argument it binds."""

        assert [item.name for item in aliased_model.field_metadata(field, ColumnOptions)] == names

    def test_alias_layers_outermost_first(self, aliased_model: AliasedModel) -> None:
        """Test that metadata around a named alias comes before the metadata inside it."""

        search, column = aliased_model.field_metadata("column", SearchOptions, ColumnOptions)

        assert isinstance(search, SearchOptions) and isinstance(column, ColumnOptions)
        assert (search.weight, column.name) == (3, "alias")

    @pytest.mark.parametrize(
        ("field", "name", "weight"),
        [
            pytest.param("tagged", "tagged-argument", 9, id="generic-body"),
            pytest.param("forwarded_tagged", "forwarded-tagged-argument", 11, id="forwarded-body"),
        ],
    )
    def test_argument_metadata_first(
        self,
        aliased_model: AliasedModel,
        field: str,
        name: str,
        weight: int,
    ) -> None:
        """Test that a bound argument's metadata comes first, as Python flattens nested Annotated."""

        column, search = aliased_model.field_metadata(field, SearchOptions, ColumnOptions)

        assert isinstance(column, ColumnOptions) and isinstance(search, SearchOptions)
        assert (column.name, search.weight) == (name, weight)

    @pytest.mark.parametrize("field", ["identity", "forwarded", "nested_forwarded"])
    def test_bound_argument_matches_type(self, aliased_model: AliasedModel, field: str) -> None:
        """Test that a bound alias argument matches the concrete type written for it."""

        assert collect_annotated_fields(aliased_model, str)[field].annotation is str

    @pytest.mark.parametrize(
        ("field", "name"),
        [
            pytest.param("column", "alias", id="optional-alias"),
            pytest.param("identity", "argument", id="identity"),
            pytest.param("nested_forwarded", "nested-forwarded", id="nested-forwarded"),
        ],
    )
    def test_alias_matched_metadata(
        self,
        aliased_model: AliasedModel,
        field: str,
        name: str,
    ) -> None:
        """Test that a metadata class lookup matches metadata inside an alias."""

        (column,) = collect_annotated_fields(aliased_model, ColumnOptions)[field].matched_metadata

        assert isinstance(column, ColumnOptions)
        assert column.name == name

    def test_alias_lookup_keeps_identity(self, aliased_model: AliasedModel) -> None:
        """Test that looking up an alias returns the alias itself with every nested metadata item."""

        field = collect_annotated_fields(aliased_model, NestedAliasedColumnField)["column"]

        assert field.annotation is NestedAliasedColumnField
        assert [type(item) for item in field.metadata] == [SearchOptions, ColumnOptions]

    def test_selects_aliased_fields(self, aliased_model: AliasedModel) -> None:
        """Test that class-level field selection sees metadata inside every alias."""

        assert aliased_model.field_names_with_metadata(ColumnOptions) == frozenset(
            {
                "column",
                "generic",
                "identity",
                "nested_identity",
                "tagged",
                "forwarded",
                "forwarded_tagged",
                "nested_forwarded",
            }
        )

    @pytest.mark.parametrize(
        ("field", "value", "name"),
        [
            pytest.param("identity", "value", "argument", id="identity"),
            pytest.param("forwarded", "forwarded", "forwarded-argument", id="forwarded"),
            pytest.param("nested_forwarded", "nested-forwarded", "nested-forwarded", id="nested-forwarded"),
        ],
    )
    def test_instance_alias_keeps_values(
        self,
        aliased_model: AliasedModel,
        field: str,
        value: str,
        name: str,
    ) -> None:
        """Test that an instance lookup through an alias returns the field value and its metadata."""

        annotated_field = aliased_model().get_annotated_fields(ColumnOptions)[field]
        (column,) = annotated_field.matched_metadata

        assert isinstance(column, ColumnOptions)
        assert (annotated_field.value, column.name) == (value, name)

    def test_variadic_binds_trailing_arguments(self) -> None:
        """Test that parameters after a variadic one bind the trailing arguments."""

        column, search = PlainParameterAliasConfig.field_metadata("trailing", SearchOptions, ColumnOptions)

        assert isinstance(column, ColumnOptions) and isinstance(search, SearchOptions)
        assert (column.name, search.weight) == ("trailing-argument", 13)

    def test_unwritten_argument_binds_default(self) -> None:
        """Test that a type parameter without an argument binds its declared default."""

        column, search = PlainParameterAliasConfig.field_metadata("defaulted", SearchOptions, ColumnOptions)

        assert isinstance(column, ColumnOptions) and isinstance(search, SearchOptions)
        assert (column.name, search.weight) == ("default-argument", 19)

    def test_match_substitutes_arguments(self) -> None:
        """Test that a match inside a generic alias reports its arguments substituted."""

        match = find_annotation_match(TaggedColumnField, (SearchOptions,))

        assert match is not None
        assert get_args(match.annotation)[0] is str
        assert [type(item) for item in match.metadata] == [ColumnOptions, SearchOptions]

    @pytest.mark.parametrize(
        ("model", "name"),
        [
            pytest.param(ParametrizedColumnConfig, "model-argument", id="parametrized"),
            pytest.param(DerivedColumnConfig, "derived-argument", id="derived"),
            pytest.param(PlainDerivedColumnConfig, "plain-argument", id="plain-derived"),
            pytest.param(PlainForwardedColumnConfig, "forwarded-argument", id="plain-forwarded"),
        ],
    )
    def test_parametrized_model_binds_arguments(
        self,
        model: type[GenericColumnConfig[str]] | type[PlainGenericColumnConfig[str]],
        name: str,
    ) -> None:
        """Test that a parametrized class's arguments reach its fields in every lookup."""

        class_field = collect_annotated_fields(model, ColumnOptions)["column"]
        instance_field = model(column="x").get_annotated_fields(ColumnOptions)["column"]
        (class_column,) = class_field.matched_metadata
        (instance_column,) = instance_field.matched_metadata

        assert isinstance(class_column, ColumnOptions) and isinstance(instance_column, ColumnOptions)
        assert [item.name for item in model.field_metadata("column", ColumnOptions)] == [name]
        assert class_column.name == name
        assert (instance_field.value, instance_column.name) == ("x", name)

    @pytest.mark.parametrize("model", [TwoArgumentConfig, PlainTwoArgumentConfig], ids=MODEL_KINDS)
    def test_shared_parameter_binds_per_base(self, model: type[SuperModelMixin]) -> None:
        """Test that two generic bases sharing a type parameter each keep their own argument."""

        fields = collect_annotated_fields(model, ColumnOptions)
        names = {
            field_name: [item.name for item in field.matched_metadata if isinstance(item, ColumnOptions)]
            for field_name, field in fields.items()
        }

        assert names == {"column": ["first-argument"], "other": ["second-argument"]}

    @pytest.mark.parametrize("user_id", [pytest.param(123, id="int"), pytest.param("x", id="str")])
    def test_nested_union_match(self, user_id: int | str) -> None:
        """Test that the annotated member of nested unions is matched whichever member holds the value."""

        assert NestedUnionUser(user_id=user_id).get_annotated_fields(PrimaryKeyAnnotation) == {
            "user_id": create_annotated_field_info(
                user_id,
                Annotated[int, PrimaryKeyAnnotation],
                PrimaryKeyAnnotation,
                matched_metadata=(PrimaryKeyAnnotation,),
            )
        }

    def test_union_member_metadata(self) -> None:
        """Test that a union carrying two metadata types reports both of them."""

        metadata = UnionColumnConfig.field_metadata("column", ColumnOptions, SearchOptions)

        assert [type(item) for item in metadata] == [ColumnOptions, SearchOptions]

    @pytest.mark.parametrize("model", [FinalConfig, PlainFinalConfig], ids=MODEL_KINDS)
    def test_final_metadata(self, model: type[SuperModelMixin]) -> None:
        """Test that both class-level lookups find metadata inside Final."""

        assert model.field_names_with_metadata(ColumnOptions) == {"COLUMN"}
        assert set(collect_annotated_fields(model, ColumnOptions)) == {"COLUMN"}
