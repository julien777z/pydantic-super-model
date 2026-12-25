from collections.abc import Callable
from types import new_class

import pytest

from pydantic_super_model import AnnotatedFieldInfo, SuperModelMixin, collect_annotated_fields
from pydantic_super_model.lib.defining_scope import string_identifiers
from tests.fixtures.model_kinds import MODEL_KINDS, UserModel
from tests.models.local_scope import (
    collect_bare_local_primary_key_fields_after_return,
    collect_plain_local_primary_key_fields,
    create_local_primary_key_model,
    create_model_after_enclosing_function_returned,
    create_model_through_unrelated_caller,
    create_nested_local_reference_model,
    create_nested_local_reference_pydantic_model,
    create_plain_local_primary_key_model,
    create_repeated_local_tree_models,
    create_repeated_plain_local_tree_models,
    create_shadowed_local_reference_model,
)
from tests.models.metadata import PrimaryKey, PrimaryKeyAnnotation
from tests.models.quoted_annotations import (
    create_plain_quoted_local_primary_key_model,
    create_quoted_local_primary_key_model,
)
from tests.utils import create_annotated_field_info


class TestDefiningScope:
    """Test that annotations resolve the names they take from the functions defining a class."""

    def test_reads_non_ascii_identifiers(self) -> None:
        """Test that a string annotation's names are read whole when they start with a non-ASCII letter."""

        assert set(string_identifiers("list[Élan]")) == {"list", "Élan"}

    @pytest.mark.parametrize(
        "create_model",
        [
            pytest.param(create_local_primary_key_model, id="pydantic"),
            pytest.param(create_plain_local_primary_key_model, id="plain"),
            pytest.param(create_quoted_local_primary_key_model, id="pydantic-quoted"),
            pytest.param(create_plain_quoted_local_primary_key_model, id="plain-quoted"),
        ],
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
            pytest.param(collect_bare_local_primary_key_fields_after_return, id="pydantic"),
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
            assert set(model().get_annotated_fields(list[model])) == {"children"}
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

    @pytest.mark.parametrize(
        "create_model",
        [
            pytest.param(create_shadowed_local_reference_model, id="nested-function"),
            pytest.param(create_model_through_unrelated_caller, id="unrelated-caller"),
        ],
    )
    def test_nearest_enclosing_name_wins(
        self, create_model: Callable[[], tuple[type[SuperModelMixin], type[object]]]
    ) -> None:
        """Test that a name several running functions define resolves to the nearest enclosing one's class."""

        model, expected_value = create_model()

        assert set(collect_annotated_fields(model, expected_value)) == {"value"}

    def test_resolves_outside_running_function(self, user_model: UserModel) -> None:
        """Test that a class naming a function that is not running resolves its hints from its module."""

        detached_user: type[SuperModelMixin] = new_class(
            "DetachedUser",
            (user_model,),
            exec_body=lambda namespace: namespace.update({"__qualname__": "finished.<locals>.DetachedUser"}),
        )

        assert collect_annotated_fields(detached_user, PrimaryKey) == {
            "user_id": create_annotated_field_info(None, PrimaryKey, PrimaryKeyAnnotation)
        }
