from pydantic_super_model import collect_annotated_fields
from tests.models.deferred_annotations import (
    create_later_local_reference_model,
    create_unpacked_options_model,
)
from tests.models.metadata import ColumnOptions, PrimaryKey, PrimaryKeyAnnotation
from tests.models.sample_values import COLUMN_NAME
from tests.utils import create_annotated_field_info


class TestAnnotationLookupDeferredAnnotations:
    """Test that classes whose annotations Python 3.14 evaluates only when read are looked up."""

    def test_resolves_later_local_reference(self) -> None:
        """Test that a class naming a function-local class defined after it is created and looked up."""

        model = create_later_local_reference_model()

        assert collect_annotated_fields(model, PrimaryKey) == {
            "user_id": create_annotated_field_info(None, PrimaryKey, PrimaryKeyAnnotation)
        }

    def test_resolves_unpacked_local_metadata(self) -> None:
        """Test that a class whose metadata unpacks a function-local mapping is created and looked up."""

        model = create_unpacked_options_model(COLUMN_NAME)

        assert [options.name for options in model.field_metadata("column", ColumnOptions)] == [COLUMN_NAME]
