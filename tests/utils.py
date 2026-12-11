from pydantic_super_model import AnnotatedFieldInfo


def create_annotated_field_info(
    value: object,
    annotation: object,
    *metadata: object,
    matched_metadata: tuple[object, ...] = (),
) -> AnnotatedFieldInfo:
    """Create the annotated field info a lookup is expected to return."""

    return AnnotatedFieldInfo(
        value=value,
        annotation=annotation,
        metadata=metadata,
        matched_metadata=matched_metadata,
    )
