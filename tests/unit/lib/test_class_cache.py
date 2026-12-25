from types import new_class

from pydantic_super_model import collect_annotated_fields
from pydantic_super_model.lib.class_cache import CLASS_CACHE_SIZE
from tests.models.metadata import RecordingAnnotation
from tests.models.plain_user import PlainUser


class TestClassCache:
    """Test that lookups are cached on the class they are made on."""

    def test_drops_oldest_result_when_full(self) -> None:
        """Test that a class keeps a bounded number of lookups, recomputing the oldest once it is dropped."""

        runtime_user = new_class("RuntimeUser", (PlainUser,))
        requests = [RecordingAnnotation() for _ in range(CLASS_CACHE_SIZE + 1)]

        for request in requests:
            collect_annotated_fields(runtime_user, request)

        oldest, newest = requests[0], requests[-1]

        oldest.comparisons.clear()
        newest.comparisons.clear()

        collect_annotated_fields(runtime_user, newest)
        collect_annotated_fields(runtime_user, oldest)

        assert not newest.comparisons
        assert oldest.comparisons
