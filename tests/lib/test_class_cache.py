from types import new_class

import pytest

from pydantic_super_model import collect_annotated_fields
from pydantic_super_model.lib.annotation_matching import match_bound_annotation
from pydantic_super_model.lib.class_cache import CLASS_CACHE_SIZE
from pydantic_super_model.models.annotated_field_info import AnnotatedFieldInfo
from pydantic_super_model.models.bound_annotation import BoundAnnotation
from tests.models.plain_user import PlainUser


class TestClassCache:
    """Test the per-class cache of class lookups."""

    def test_drops_oldest_result_when_full(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test that a class keeps a bounded number of lookups, recomputing the oldest once it is dropped."""

        matched: list[tuple[object, ...]] = []

        def _counting_match(
            bound: BoundAnnotation, annotations: tuple[object, ...], constraints: tuple[object, ...] = ()
        ) -> AnnotatedFieldInfo | None:
            """Record each match's request before delegating to the real one."""

            matched.append(annotations)

            return match_bound_annotation(bound, annotations, constraints)

        monkeypatch.setattr(
            "pydantic_super_model.lib.annotation_lookup.match_bound_annotation", _counting_match
        )

        runtime_user = new_class("RuntimeUser", (PlainUser,))
        requests = [(object(),) for _ in range(CLASS_CACHE_SIZE + 1)]

        for request in requests:
            collect_annotated_fields(runtime_user, *request)

        matched.clear()

        collect_annotated_fields(runtime_user, *requests[-1])

        assert not matched

        collect_annotated_fields(runtime_user, *requests[0])

        assert set(matched) == {requests[0]}
