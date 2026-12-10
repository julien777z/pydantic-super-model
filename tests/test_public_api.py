import importlib


class TestPublicApi:
    """Test the names the package root exports."""

    def test_exports(self) -> None:
        """Test that the package root exports exactly the supported names."""

        assert importlib.import_module("pydantic_super_model").__all__ == [
            "AnnotatedFieldInfo",
            "FieldNotImplemented",
            "SuperModelPydanticMixin",
            "SuperModelMixin",
            "collect_annotated_fields",
            "find_annotation_match",
            "resolve_generic_type",
        ]
