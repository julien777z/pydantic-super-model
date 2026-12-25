from pydantic import BaseModel, ConfigDict
from pydantic.fields import FieldInfo

from pydantic_super_model.models.bound_annotation import BoundAnnotation


class FieldDeclaration(BaseModel):
    """Store a Pydantic field with its bound annotation and metadata."""

    model_config = ConfigDict(frozen=True, arbitrary_types_allowed=True)

    field_info: FieldInfo
    bound_annotation: BoundAnnotation
    metadata: tuple[object, ...]
