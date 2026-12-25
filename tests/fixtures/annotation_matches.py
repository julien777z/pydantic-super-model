import pytest

from pydantic_super_model import AnnotatedFieldInfo
from pydantic_super_model.lib.annotation_matching import match_bound_annotation
from pydantic_super_model.models.bound_annotation import BoundAnnotation

AnnotationMatches = list[tuple[BoundAnnotation, tuple[object, ...]]]


@pytest.fixture(name="annotation_matches")
def annotation_matches_fixture(monkeypatch: pytest.MonkeyPatch) -> AnnotationMatches:
    """Record every declaration the lookups match, with the annotations requested."""

    matches: AnnotationMatches = []

    def _recording_match(
        bound: BoundAnnotation,
        annotations: tuple[object, ...],
        declared_metadata: tuple[object, ...] = (),
    ) -> AnnotatedFieldInfo | None:
        """Record a match before delegating to the real one."""

        matches.append((bound, annotations))

        return match_bound_annotation(bound, annotations, declared_metadata)

    monkeypatch.setattr("pydantic_super_model.lib.annotation_lookup.match_bound_annotation", _recording_match)

    return matches
