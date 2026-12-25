from decimal import Decimal

from pydantic_super_model import SuperModelPydanticMixin
from tests.models.postponed_annotations import create_unresolved_model

ModuleRebuiltModel = create_unresolved_model()
ModuleRebuiltModel.model_rebuild()


def create_namespace_rebuilt_model() -> type[SuperModelPydanticMixin]:
    """Create a model rebuilt where only the explicit namespace supplies its missing type."""

    model = create_unresolved_model()
    model.model_rebuild(_types_namespace={"Decimal": Decimal})

    return model
