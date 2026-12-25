from typing import Annotated, get_origin

from pydantic_super_model.models.annotated_field_info import AnnotatedFieldInfo
from pydantic_super_model.models.bound_annotation import BoundAnnotation


def matches_requested_annotation(candidate: object, annotations: tuple[object, ...]) -> bool:
    """Return whether a candidate matches any requested annotation."""

    return any(
        candidate is annotation
        or candidate == annotation
        or (
            isinstance(annotation, type)
            and not isinstance(candidate, type)
            and isinstance(candidate, annotation)
        )
        for annotation in annotations
    )


def match_bound_annotation(
    bound: BoundAnnotation,
    annotations: tuple[object, ...],
    declared_metadata: tuple[object, ...] = (),
) -> AnnotatedFieldInfo | None:
    """Return the outermost node matching a requested annotation, else a match in the declared metadata."""

    for node in bound.walk():
        metadata = node.annotated_metadata
        matched_metadata = tuple(item for item in metadata if matches_requested_annotation(item, annotations))

        if not matched_metadata and not matches_requested_annotation(node.annotation, annotations):
            continue

        if get_origin(node.annotation) is not Annotated:
            metadata = node.nested_metadata

        return AnnotatedFieldInfo(
            value=None,
            annotation=node.concrete_annotation(),
            metadata=metadata,
            matched_metadata=matched_metadata,
        )

    matched_metadata = tuple(
        item for item in declared_metadata if matches_requested_annotation(item, annotations)
    )

    if not matched_metadata:
        return None

    return AnnotatedFieldInfo(
        value=None,
        annotation=bound.resolved().concrete_annotation(),
        metadata=declared_metadata,
        matched_metadata=matched_metadata,
    )
