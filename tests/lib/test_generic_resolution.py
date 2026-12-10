import gc
import typing
from collections.abc import Callable
from types import new_class
from weakref import ref

import pytest

from pydantic_super_model import SuperModelMixin, resolve_generic_type
from tests.models.plain_user import PlainLabel, PlainLabeledUser, PlainUserWithType
from tests.models.user import UserWithType


class TestResolveGenericType:
    """Test resolving the concrete generic type parameter of classes, aliases and instances."""

    def test_subclass_after_parent(self) -> None:
        """Test that a parametrized subclass resolves its own type after its parent was resolved."""

        assert resolve_generic_type(UserWithType, SuperModelMixin) is None
        assert resolve_generic_type(UserWithType[int], SuperModelMixin) is int

    def test_each_requested_base(self) -> None:
        """Test that one class reports the type bound to each generic base it is asked about."""

        assert resolve_generic_type(PlainLabeledUser, PlainUserWithType) is int
        assert resolve_generic_type(PlainLabeledUser, PlainLabel) is str

    @pytest.mark.parametrize(
        ("alias", "expected"),
        [pytest.param(PlainLabel[str], str, id="str"), pytest.param(PlainLabel[bytes], bytes, id="bytes")],
    )
    def test_plain_generic_alias(self, alias: object, expected: type[object]) -> None:
        """Test that a parametrized plain generic alias reports its own type argument."""

        assert resolve_generic_type(alias, PlainLabel) is expected

    def test_frees_resolved_class(self) -> None:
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
