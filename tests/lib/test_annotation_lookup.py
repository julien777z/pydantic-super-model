import gc
from collections.abc import Callable, Mapping
from types import new_class
from typing import Annotated, get_args, get_origin, get_type_hints
from weakref import ref

import pytest
from annotated_types import Gt, Lt
from pydantic.fields import FieldInfo

from pydantic_super_model import SuperModelMixin, collect_annotated_fields
from pydantic_super_model.lib.annotation_lookup import declared_type_hints, pydantic_field_declarations
from pydantic_super_model.lib.annotation_matching import match_bound_annotation
from pydantic_super_model.models.annotated_field_info import AnnotatedFieldInfo
from pydantic_super_model.models.bound_annotation import BoundAnnotation
from tests.fixtures.model_kinds import MODEL_KINDS, ColumnModel, UserModel
from tests.models.local_scope import (
    collect_bare_local_primary_key_fields,
    collect_bare_local_primary_key_fields_after_return,
    collect_plain_local_primary_key_fields,
    create_local_primary_key_model,
    create_model_after_enclosing_function_returned,
    create_nested_local_reference_model,
    create_nested_local_reference_pydantic_model,
    create_plain_local_primary_key_model,
    create_repeated_local_tree_models,
    create_repeated_plain_local_tree_models,
)
from tests.models.metadata import (
    MAXIMUM_BOUND,
    MINIMUM_BOUND,
    ColumnOptions,
    ConstrainedPrimaryKey,
    OtherAnnotatedField,
    OtherAnnotation,
    PrimaryKey,
    PrimaryKeyAnnotation,
)
from tests.models.plain_user import (
    FrozenPlainUser,
    PlainClassVariableConfig,
    PlainCountedUser,
    PlainMatchCountedUser,
)
from tests.models.user import (
    BoundedConfig,
    ConstrainedKeyRecord,
    CountedUser,
    ForwardReferenceConfig,
    ForwardTarget,
    KeyedRecord,
    MatchCountedUser,
    RebuiltConfig,
)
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

    def test_alias_with_field_constraints(self) -> None:
        """Test that fields declared with an alias still match it when Field adds constraints."""

        assert ConstrainedKeyRecord().get_annotated_fields(PrimaryKey) == {
            "bounded": create_annotated_field_info(1, PrimaryKey, PrimaryKeyAnnotation),
            "strict": create_annotated_field_info(1, PrimaryKey, PrimaryKeyAnnotation),
        }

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
        """Test that the field cache keeps one entry per field, for the fields Pydantic rebuilt."""

        assert RebuiltConfig.field_names_with_metadata(Gt) == {"key"}

        RebuiltConfig.model_rebuild()

        fields = RebuiltConfig.model_fields
        declarations = pydantic_field_declarations(RebuiltConfig)

        assert RebuiltConfig.field_names_with_metadata(Gt) == {"key"}
        assert declarations.keys() == fields.keys()
        assert all(declarations[name].field_info is field for name, field in fields.items())

    def test_omits_class_variables(self) -> None:
        """Test that a plain class's class variable is not treated as a declared field."""

        assert PlainClassVariableConfig.field_names_with_metadata(ColumnOptions) == {"column"}

        with pytest.raises(KeyError):
            PlainClassVariableConfig.field_metadata("DEFAULT_COLUMN", ColumnOptions)

    @pytest.mark.parametrize(
        "create_model",
        [create_local_primary_key_model, create_plain_local_primary_key_model],
        ids=MODEL_KINDS,
    )
    def test_resolves_function_local_reference(
        self, create_model: Callable[[], type[SuperModelMixin]]
    ) -> None:
        """Test that lookups resolve hints naming a class local to the function defining the model."""

        model = create_model()
        user = model()
        primary_key = create_annotated_field_info(0, PrimaryKey, PrimaryKeyAnnotation)

        assert user.get_annotated_fields(PrimaryKey) == {"user_id": primary_key}
        assert user.get_annotated_declarations(PrimaryKey) == {"user_id": primary_key}
        assert user.get_annotated_field_value(PrimaryKey) == primary_key
        assert collect_annotated_fields(model, PrimaryKey) == {
            "user_id": primary_key.model_copy(update={"value": None})
        }

    @pytest.mark.parametrize(
        "collect_fields",
        [
            pytest.param(collect_bare_local_primary_key_fields, id="pydantic"),
            pytest.param(collect_bare_local_primary_key_fields_after_return, id="pydantic-after-return"),
            pytest.param(collect_plain_local_primary_key_fields, id="plain"),
        ],
    )
    def test_resolves_function_local_reference_without_mixin(
        self, collect_fields: Callable[[], dict[str, AnnotatedFieldInfo]]
    ) -> None:
        """Test that a class without a mixin resolves a hint naming a class local to its defining function."""

        assert collect_fields() == {
            "user_id": create_annotated_field_info(None, PrimaryKey, PrimaryKeyAnnotation)
        }

    @pytest.mark.parametrize(
        "create_models",
        [create_repeated_local_tree_models, create_repeated_plain_local_tree_models],
        ids=MODEL_KINDS,
    )
    def test_resolves_local_self_reference(
        self, create_models: Callable[[], list[type[SuperModelMixin]]]
    ) -> None:
        """Test that each definition of a function-local class naming itself resolves to that definition."""

        for model in create_models():
            assert declared_type_hints(model)["children"] == list[model]
            assert set(model().get_annotated_fields(PrimaryKey)) == {"user_id"}

    @pytest.mark.parametrize(
        "create_model",
        [
            pytest.param(create_nested_local_reference_pydantic_model, id="pydantic"),
            pytest.param(create_nested_local_reference_model, id="plain"),
            pytest.param(create_model_after_enclosing_function_returned, id="plain-after-return"),
        ],
    )
    def test_resolves_enclosing_function_reference(
        self, create_model: Callable[[], type[SuperModelMixin]]
    ) -> None:
        """Test that a class in a nested function resolves a class local to the enclosing function."""

        assert create_model()().get_annotated_fields(PrimaryKey) == {
            "user_id": create_annotated_field_info(0, PrimaryKey, PrimaryKeyAnnotation)
        }

    def test_resolves_class_outside_defining_function(self, user_model: UserModel) -> None:
        """Test that a class naming a function that is not running resolves its hints from its module."""

        detached_user: type[SuperModelMixin] = new_class(
            "DetachedUser",
            (user_model,),
            exec_body=lambda namespace: namespace.update({"__qualname__": "finished.<locals>.DetachedUser"}),
        )

        assert collect_annotated_fields(detached_user, PrimaryKey) == {
            "user_id": create_annotated_field_info(None, PrimaryKey, PrimaryKeyAnnotation)
        }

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

        def _counting_type_hints(
            holder: type[object], localns: Mapping[str, object], include_extras: bool
        ) -> dict[str, object]:
            """Record each resolution before delegating to the standard library."""

            resolved.append(holder)

            return get_type_hints(holder, localns=localns, include_extras=include_extras)

        monkeypatch.setattr("pydantic_super_model.lib.annotation_lookup.get_type_hints", _counting_type_hints)

        first_lookup = model().get_annotated_fields(PrimaryKey)
        resolutions_for_first_lookup = len(resolved)
        later_lookups = [model().get_annotated_fields(PrimaryKey) for _ in range(2)]

        assert [first_lookup, *later_lookups] == [
            {"user_id": create_annotated_field_info(0, PrimaryKey, PrimaryKeyAnnotation)}
        ] * 3

        assert resolutions_for_first_lookup > 0
        assert len(resolved) == resolutions_for_first_lookup

    @pytest.mark.parametrize("model", [MatchCountedUser, PlainMatchCountedUser], ids=["pydantic", "plain"])
    def test_matches_once_per_class(
        self,
        monkeypatch: pytest.MonkeyPatch,
        model: type[MatchCountedUser] | type[PlainMatchCountedUser],
    ) -> None:
        """Test that lookups on many instances of one class match each declaration only once."""

        matched: list[BoundAnnotation] = []

        def _counting_match(
            bound: BoundAnnotation, annotations: tuple[object, ...], constraints: tuple[object, ...] = ()
        ) -> AnnotatedFieldInfo | None:
            """Record each match before delegating to the real one."""

            matched.append(bound)

            return match_bound_annotation(bound, annotations, constraints)

        monkeypatch.setattr(
            "pydantic_super_model.lib.annotation_lookup.match_bound_annotation", _counting_match
        )

        user_ids = [1, 2, 3]
        users = [model() for _ in user_ids]

        for user, user_id in zip(users, user_ids):
            user.user_id = user_id

        lookups = [user.get_annotated_fields(PrimaryKey) for user in users]

        assert lookups == [
            {"user_id": create_annotated_field_info(user_id, PrimaryKey, PrimaryKeyAnnotation)}
            for user_id in user_ids
        ]

        assert len(matched) == len(get_type_hints(model))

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
