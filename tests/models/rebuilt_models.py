from decimal import Decimal

from tests.models.postponed_annotations import create_unresolved_model

ModuleRebuiltModel = create_unresolved_model()
ModuleRebuiltModel.model_rebuild()

NamespaceRebuiltModel = create_unresolved_model()
NamespaceRebuiltModel.model_rebuild(_types_namespace={"Decimal": Decimal})
