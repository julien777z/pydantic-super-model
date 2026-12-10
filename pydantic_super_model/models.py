from pydantic import BaseModel, ConfigDict


class AnnotatedFieldInfo(BaseModel):
    """Store a matched annotated field value and its metadata."""

    model_config = ConfigDict(frozen=True)

    value: object
    annotation: object
    metadata: tuple[object, ...]
    matched_metadata: tuple[object, ...]
