from pydantic_super_model import collect_annotated_fields
from tests.models.deferred_annotations import create_later_local_reference_model
from tests.models.metadata import PrimaryKey, PrimaryKeyAnnotation
from tests.utils import create_annotated_field_info


class TestAnnotationLookupDeferredAnnotations:
    """Test lookups on classes whose annotations Python 3.14 evaluates only when read."""

    def test_resolves_later_local_reference(self) -> None:
        """Test that a class naming a function-local class defined after it is created and looked up."""

        model = create_later_local_reference_model()

        assert collect_annotated_fields(model, PrimaryKey) == {
            "user_id": create_annotated_field_info(None, PrimaryKey, PrimaryKeyAnnotation)
        }
