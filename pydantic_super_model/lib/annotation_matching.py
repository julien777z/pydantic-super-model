from typing import Annotated, TypeVar, get_origin

from pydantic_super_model.models.annotated_field_info import AnnotatedFieldInfo
from pydantic_super_model.models.bound_annotation import BoundAnnotation
from pydantic_super_model.models.field_declaration import FieldDeclaration

MetadataT = TypeVar("MetadataT")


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
    constraints: tuple[object, ...] = (),
) -> AnnotatedFieldInfo | None:
    """Return the outermost node matching a requested annotation, else a match among the constraints."""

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

    matched_constraints = tuple(
        item for item in constraints if matches_requested_annotation(item, annotations)
    )

    if not matched_constraints:
        return None

    return AnnotatedFieldInfo(
        value=None,
        annotation=bound.resolved().concrete_annotation(),
        metadata=(*bound.nested_metadata, *constraints),
        matched_metadata=matched_constraints,
    )


def declared_metadata(declaration: FieldDeclaration) -> tuple[object, ...]:
    """Return every metadata item a field declaration carries, outermost first."""

    return (*declaration.metadata, *declaration.bound_annotation.nested_metadata)


def matching_metadata(
    declaration: FieldDeclaration,
    metadata_types: tuple[type[MetadataT], ...],
) -> tuple[MetadataT, ...]:
    """Return a field declaration's metadata instances of the requested types, outermost first."""

    return tuple(item for item in declared_metadata(declaration) if isinstance(item, metadata_types))


def carries_annotation(declaration: FieldDeclaration, annotations: tuple[object, ...]) -> bool:
    """Return whether a field declaration carries metadata matching any requested annotation."""

    return any(matches_requested_annotation(item, annotations) for item in declared_metadata(declaration))
