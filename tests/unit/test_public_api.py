import importlib

from pydantic_super_model import (
    AnnotatedFieldInfo,
    FieldNotImplemented,
    SuperModelMixin,
    SuperModelPydanticMixin,
    collect_annotated_fields,
    find_annotation_match,
    resolve_generic_type,
)


class TestPublicApi:
    """Test that the package root exports the supported names."""

    def test_exports(self) -> None:
        """Test that the package root exports exactly the supported objects, each once."""

        package = importlib.import_module("pydantic_super_model")
        exported = [getattr(package, name) for name in package.__all__]

        assert len(exported) == len(set(package.__all__))
        assert set(exported) == {
            AnnotatedFieldInfo,
            FieldNotImplemented,
            SuperModelMixin,
            SuperModelPydanticMixin,
            collect_annotated_fields,
            find_annotation_match,
            resolve_generic_type,
        }
