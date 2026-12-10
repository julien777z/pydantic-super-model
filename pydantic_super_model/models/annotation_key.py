from pydantic import BaseModel, ConfigDict


class AnnotationKey(BaseModel):
    """Key a requested annotation by identity, irrespective of its own equality and hashing."""

    model_config = ConfigDict(frozen=True)

    annotation: object

    def __eq__(self, other: object) -> bool:
        return isinstance(other, AnnotationKey) and self.annotation is other.annotation

    def __hash__(self) -> int:
        return id(self.annotation)
