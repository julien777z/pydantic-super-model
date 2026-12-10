import gc
import typing
from collections.abc import Callable
from types import new_class
from weakref import ref

import pytest

from pydantic_super_model import SuperModelMixin
from pydantic_super_model.lib.generic_resolution import resolve_generic_type
from tests.models.plain_user import PlainLabel, PlainLabeledUser, PlainUserWithType
from tests.models.user import User, UserWithType


class TestGenerics:
    """Test that generic type introspection resolves the concrete parameter."""

    def test_returns_the_concrete_generic_type(self) -> None:
        """Test that it returns the concrete generic type supplied at instantiation."""

        user_with_type = UserWithType[int](id=1, name="John Doe")

        assert user_with_type.get_type() is int

    def test_returns_none_when_no_generic_type_is_present(self) -> None:
        """Test that it returns None for models without a concrete generic parameter."""

        user = User(id=1, name="John Doe")

        assert user.get_type() is None

    def test_returns_the_same_result_across_multiple_calls(self) -> None:
        """Test that it returns a stable generic type across repeated calls."""

        user_with_type = UserWithType[int](id=1, name="John Doe")

        first_result = user_with_type.get_type()
        second_result = user_with_type.get_type()

        assert first_result is int
        assert second_result is int

    def test_subclass_resolves_its_own_type_after_its_parent(self) -> None:
        """Test that a parametrized subclass resolves its own type after its parent was resolved."""

        assert resolve_generic_type(UserWithType, SuperModelMixin) is None
        assert resolve_generic_type(UserWithType[int], SuperModelMixin) is int

    def test_resolves_each_requested_base_separately(self) -> None:
        """Test that one class reports the type bound to each generic base it is asked about."""

        assert resolve_generic_type(PlainLabeledUser, PlainUserWithType) is int
        assert resolve_generic_type(PlainLabeledUser, PlainLabel) is str

    @pytest.mark.parametrize(
        ("alias", "expected"),
        [pytest.param(PlainLabel[str], str, id="str"), pytest.param(PlainLabel[bytes], bytes, id="bytes")],
    )
    def test_resolves_plain_generic_alias(self, alias: object, expected: type[object]) -> None:
        """Test that a parametrized plain generic alias reports its own type argument."""

        assert resolve_generic_type(alias, PlainLabel) is expected

    def test_does_not_keep_a_resolved_class_alive(self) -> None:
        """Test that resolving a class created at run time, even one its type argument refers back to, leaves it free."""

        runtime_label = new_class("RuntimeLabel")
        runtime_user = new_class("RuntimeUser", (PlainLabel[runtime_label],))
        runtime_label.owner = runtime_user
        runtime_user_ref = ref(runtime_user)

        assert resolve_generic_type(runtime_user, PlainLabel) is runtime_label

        del runtime_label, runtime_user

        # typing caches parametrized aliases such as PlainLabel[RuntimeLabel]; its stubs omit the clear hooks.
        typing_cache_clears: list[Callable[[], None]] = getattr(typing, "_cleanups")

        for clear_typing_cache in typing_cache_clears:
            clear_typing_cache()

        gc.collect()

        assert runtime_user_ref() is None
