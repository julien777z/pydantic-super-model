import pytest

from pydantic_super_model import SuperModelMixin, collect_annotated_fields
from tests.fixtures.model_kinds import MODEL_KINDS
from tests.models.metadata import ColumnOptions, UnusedAnnotation
from tests.models.native_aliases import (
    NativeAliasConfig,
    NativeColumnField,
    PlainNativeAliasConfig,
    PlainRecursiveAliasConfig,
)


class TestTypeStatementAliases:
    """Test that metadata is resolved through aliases declared with the type statement."""

    @pytest.mark.parametrize("model", [NativeAliasConfig, PlainNativeAliasConfig], ids=MODEL_KINDS)
    @pytest.mark.parametrize(
        ("field", "names"),
        [
            pytest.param("column", ["native"], id="optional"),
            pytest.param("tagged", ["native-argument", "native-tagged"], id="generic"),
        ],
    )
    def test_field_metadata(
        self,
        model: type[SuperModelMixin],
        field: str,
        names: list[str],
    ) -> None:
        """Test that metadata inside a type statement alias is returned in order."""

        assert [item.name for item in model.field_metadata(field, ColumnOptions)] == names

    def test_lookup_keeps_identity(self) -> None:
        """Test that looking up a type statement alias returns the alias with its metadata."""

        field = collect_annotated_fields(NativeAliasConfig, NativeColumnField)["column"]
        (column,) = field.metadata

        assert field.annotation is NativeColumnField
        assert isinstance(column, ColumnOptions)
        assert column.name == "native"

    @pytest.mark.parametrize(
        ("field", "names"),
        [
            pytest.param("recursive", ["recursive"], id="self-reference"),
            pytest.param("expanding", ["expanding", "expanding"], id="generic-expansion"),
            pytest.param("loop", [], id="captured-argument"),
        ],
    )
    def test_recursion_terminates(self, field: str, names: list[str]) -> None:
        """Test that metadata lookup stops at an alias already being expanded."""

        metadata = PlainRecursiveAliasConfig.field_metadata(field, ColumnOptions)

        assert [item.name for item in metadata] == names

    def test_recursion_unmatched(self) -> None:
        """Test that a recursive alias carrying no requested annotation matches nothing."""

        assert not collect_annotated_fields(PlainRecursiveAliasConfig, UnusedAnnotation)
