import gc
from collections.abc import Mapping
from decimal import Decimal
from types import new_class
from typing import Annotated, get_args, get_origin, get_type_hints
from weakref import ref

import pytest
from annotated_types import Gt, Lt
from pydantic import ValidationError
from pydantic.fields import FieldInfo

from pydantic_super_model import SuperModelMixin, collect_annotated_fields
from pydantic_super_model.lib.annotation_lookup import field_declaration_cache
from tests.fixtures.model_kinds import ColumnModel, UserModel
from tests.models.local_scope import collect_bare_constraints_after_rebuild
from tests.models.metadata import (
    MAXIMUM_BOUND,
    MINIMUM_BOUND,
    ColumnOptions,
    ConstrainedPrimaryKey,
    OtherAnnotatedField,
    OtherAnnotation,
    PrimaryKey,
    PrimaryKeyAnnotation,
    RecordingAnnotation,
)
from tests.models.plain_user import (
    FrozenPlainUser,
    PlainClassVariableConfig,
    PlainUnhashableMetadataConfig,
)
from tests.models.postponed_annotations import (
    PostponedConstraintConfig,
    PostponedLaterConfig,
    create_unresolved_model,
)
from tests.models.user import (
    BoundedConfig,
    ConstrainedKeyRecord,
    ForwardReferenceConfig,
    ForwardTarget,
    KeyedRecord,
)
from tests.utils import create_annotated_field_info


class TestAnnotationLookup:
    """Test that annotated fields and declarations are collected from classes and instances."""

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

    def test_alias_with_field_constraints(self) -> None:
        """Test that fields declared with an alias still match it when Field adds constraints."""

        assert ConstrainedKeyRecord().get_annotated_fields(PrimaryKey) == {
            "bounded": create_annotated_field_info(1, PrimaryKey, PrimaryKeyAnnotation),
            "strict": create_annotated_field_info(1, PrimaryKey, PrimaryKeyAnnotation),
        }

    def test_constraint_metadata_order(self) -> None:
        """Test that a constraint match reports the metadata a class-level lookup returns, in its order."""

        field = collect_annotated_fields(PostponedConstraintConfig, Lt)["column"]

        assert field.metadata == PostponedConstraintConfig.field_metadata("column", object)
        assert [type(item) for item in field.metadata] == [Lt, ColumnOptions]

    def test_class_metadata_of_later_reference(self) -> None:
        """Test that class-level metadata is found before Pydantic has completed the model."""

        assert PostponedLaterConfig.field_names_with_metadata(ColumnOptions) == {"later"}

    def test_alias_containing_field(self) -> None:
        """Test that an alias carrying a Field is matched and reported as declared."""

        assert ConstrainedKeyRecord().get_annotated_fields(ConstrainedPrimaryKey) == {
            "constrained": create_annotated_field_info(
                1, ConstrainedPrimaryKey, *get_args(ConstrainedPrimaryKey)[1:]
            )
        }

    def test_matches_declared_field_info(self) -> None:
        """Test that a Field written inside Annotated is matched by its class."""

        assert set(ConstrainedKeyRecord().get_annotated_fields(FieldInfo)) == {"constrained", "limited"}

    def test_resolves_forward_reference(self) -> None:
        """Test that a class lookup resolves a field naming a class declared after its model."""

        target = collect_annotated_fields(ForwardReferenceConfig, PrimaryKeyAnnotation)["target"]

        assert get_origin(target.annotation) is Annotated
        assert get_args(target.annotation) == (ForwardTarget, PrimaryKeyAnnotation)

    def test_rebuild_replaces_cached_fields(self) -> None:
        """Test that a lookup before a rebuild leaves one current cache entry per field after it."""

        model = create_unresolved_model()

        assert not model.field_names_with_metadata(ColumnOptions)

        model.model_rebuild(_types_namespace={"Decimal": Decimal})

        fields = model.model_fields
        declarations = field_declaration_cache(model)

        assert model.field_names_with_metadata(ColumnOptions) == {"amount"}
        assert declarations.keys() == fields.keys()
        assert all(declarations[name].field_info is field for name, field in fields.items())

    def test_rebuild_refreshes_model_without_mixin(self) -> None:
        """Test that a model without a mixin reports the constraints its rebuild resolved."""

        assert set(collect_bare_constraints_after_rebuild()) == {"values"}

    def test_matches_equal_unhashable_alias(self) -> None:
        """Test that a field matches an equal alias written separately, even one that cannot be hashed."""

        assert set(
            collect_annotated_fields(PlainUnhashableMetadataConfig, Annotated[str, ["unhashable"]])
        ) == {"column"}

    def test_matches_are_frozen(self) -> None:
        """Test that a match a class shares between lookups cannot be changed."""

        field = collect_annotated_fields(KeyedRecord, PrimaryKey)["first"]

        with pytest.raises(ValidationError):
            setattr(field, "value", 1)

    @pytest.mark.parametrize("name", ["DEFAULT_COLUMN", "WRAPPED_COLUMN", "BARE_COLUMN"])
    def test_omits_class_variables(self, name: str) -> None:
        """Test that a plain class's class variables are not treated as declared fields."""

        assert PlainClassVariableConfig.field_names_with_metadata(ColumnOptions) == {"column"}
        assert set(collect_annotated_fields(PlainClassVariableConfig, ColumnOptions)) == {"column"}

        with pytest.raises(KeyError):
            PlainClassVariableConfig.field_metadata(name, ColumnOptions)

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

    def test_resolves_type_hints_once(self, monkeypatch: pytest.MonkeyPatch, user_model: UserModel) -> None:
        """Test that lookups for different annotations resolve a class's type hints only once."""

        resolved: list[type[object]] = []

        def _counting_type_hints(
            holder: type[object], localns: Mapping[str, object], include_extras: bool
        ) -> dict[str, object]:
            """Record each resolution before delegating to the standard library."""

            resolved.append(holder)

            return get_type_hints(holder, localns=localns, include_extras=include_extras)

        monkeypatch.setattr("pydantic_super_model.lib.annotation_lookup.get_type_hints", _counting_type_hints)

        runtime_user: UserModel = new_class("RuntimeUser", (user_model,))

        collect_annotated_fields(runtime_user, PrimaryKey)

        resolutions_for_first_lookup = len(resolved)

        collect_annotated_fields(runtime_user, PrimaryKeyAnnotation)

        assert resolutions_for_first_lookup > 0
        assert len(resolved) == resolutions_for_first_lookup

    def test_matches_once_per_class(self, user_model: UserModel) -> None:
        """Test that only the first instance's lookup compares the class's declarations."""

        annotation = RecordingAnnotation()
        runtime_user: UserModel = new_class("RuntimeUser", (user_model,))
        first_user_id, *later_user_ids = [1, 2, 3]

        first_lookup = runtime_user(user_id=first_user_id).get_annotated_fields(PrimaryKey, annotation)
        comparisons_for_first_lookup = len(annotation.comparisons)

        later_lookups = [
            runtime_user(user_id=user_id).get_annotated_fields(PrimaryKey, annotation)
            for user_id in later_user_ids
        ]

        assert [first_lookup, *later_lookups] == [
            {"user_id": create_annotated_field_info(user_id, PrimaryKey, PrimaryKeyAnnotation)}
            for user_id in [first_user_id, *later_user_ids]
        ]

        assert comparisons_for_first_lookup > 0
        assert len(annotation.comparisons) == comparisons_for_first_lookup

    def test_frees_runtime_class(self, column_model: ColumnModel) -> None:
        """Test that a run-time class whose hints name it stays collectable once looked up."""

        runtime_config: type[SuperModelMixin] = new_class("RuntimeColumnConfig", (column_model,))
        runtime_config.__annotations__ = {"parent": runtime_config | None}
        runtime_config_ref = ref(runtime_config)

        assert [item.name for item in runtime_config.field_metadata("bare", ColumnOptions)] == ["bare"]
        assert set(collect_annotated_fields(runtime_config, ColumnOptions)) == {"bare", "optional", "nested"}

        del runtime_config
        gc.collect()

        assert runtime_config_ref() is None
