from pydantic import BaseModel, ConfigDict
from pydantic.fields import FieldInfo

from pydantic_super_model.models.bound_annotation import BoundAnnotation


class FieldDeclaration(BaseModel):
    """Store the metadata a field declares and its bound annotation."""

    model_config = ConfigDict(frozen=True)

    metadata: tuple[object, ...]
    bound_annotation: BoundAnnotation


class PydanticFieldDeclaration(FieldDeclaration):
    """Store a Pydantic field's declaration together with the field it was read from."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    field_info: FieldInfo
