from dataclasses import dataclass


@dataclass(frozen=True, eq=False, slots=True)
class AnnotationKey:
    """Key a requested annotation by identity, irrespective of its own equality and hashing."""

    annotation: object

    def __eq__(self, other: object) -> bool:
        return isinstance(other, AnnotationKey) and self.annotation is other.annotation

    def __hash__(self) -> int:
        return id(self.annotation)
