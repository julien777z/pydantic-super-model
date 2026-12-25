from types import new_class

from pydantic_super_model import collect_annotated_fields
from pydantic_super_model.lib.class_cache import CLASS_CACHE_SIZE
from tests.fixtures.annotation_matches import AnnotationMatches
from tests.models.plain_user import PlainUser


class TestClassCache:
    """Test the per-class cache of class lookups."""

    def test_drops_oldest_result_when_full(self, annotation_matches: AnnotationMatches) -> None:
        """Test that a class keeps a bounded number of lookups, recomputing the oldest once it is dropped."""

        runtime_user = new_class("RuntimeUser", (PlainUser,))
        requests = [(object(),) for _ in range(CLASS_CACHE_SIZE + 1)]

        for request in requests:
            collect_annotated_fields(runtime_user, *request)

        annotation_matches.clear()

        collect_annotated_fields(runtime_user, *requests[-1])

        assert not annotation_matches

        collect_annotated_fields(runtime_user, *requests[0])

        assert {annotations for _, annotations in annotation_matches} == {requests[0]}
