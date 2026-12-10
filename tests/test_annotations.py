from typing import Annotated, get_type_hints

import pytest
from pydantic import PrivateAttr

from pydantic_super_model import SuperModelMixin, SuperModelPydanticMixin
from pydantic_super_model.models import AnnotatedFieldInfo, BoundAnnotation
from tests.models.annotated_field_info import build_field_info
from tests.models.metadata import (
    OtherAnnotatedField,
    OtherAnnotation,
    PrimaryKey,
    PrimaryKeyAnnotation,
    ThemeColorField,
    ThemeColorOptions,
)
from tests.models.plain_user import PlainCountedUser, PlainMatchCountedUser
from tests.models.user import (
    CountedUser,
    MatchCountedUser,
    ThemeConfig,
    User,
    UserNoAnnotations,
    UserWithAnnotatedAnnotation,
    UserWithUnionAnnotation,
)


class TestAnnotatedFields:
    """Test that annotated field discovery works on Pydantic models."""

    def test_returns_matching_annotated_fields(self) -> None:
        """Test that it returns fields that carry the requested annotation."""

        user = User(id=1, name="John Doe")

        annotated_fields = user.get_annotated_fields(PrimaryKey)

        assert annotated_fields == {"id": build_field_info(1, PrimaryKey, PrimaryKeyAnnotation)}

    def test_returns_empty_when_model_has_no_annotations(self) -> None:
        """Test that it returns an empty mapping when no matching annotations exist."""

        user = UserNoAnnotations(id=1, name="John Doe")

        assert not user.get_annotated_fields(PrimaryKey)

    def test_matches_fields_typed_as_a_requested_bare_type(self) -> None:
        """Test that it matches a field whose type hint is exactly a requested type."""

        user = UserNoAnnotations(id=1, name="John Doe")

        assert user.get_annotated_fields(int) == {"id": build_field_info(1, int)}

    def test_returns_empty_when_no_annotations_are_requested(self) -> None:
        """Test that it returns an empty mapping when no annotations are provided."""

        user = User(id=1, name="John Doe")

        assert not user.get_annotated_fields()

    def test_matches_annotations_with_union_types(self) -> None:
        """Test that it matches annotations nested inside union type hints."""

        user = UserWithUnionAnnotation(id=1, name="John Doe")

        assert user.get_annotated_fields(PrimaryKey) == {
            "id": build_field_info(1, PrimaryKey, PrimaryKeyAnnotation)
        }

    def test_matches_annotations_with_direct_annotated_types(self) -> None:
        """Test that it matches annotations defined directly with Annotated."""

        user = UserWithAnnotatedAnnotation(id=1, name="John Doe")

        assert user.get_annotated_fields(PrimaryKey) == {
            "id": build_field_info(1, PrimaryKey, PrimaryKeyAnnotation)
        }

    def test_includes_explicit_none_values(self) -> None:
        """Test that it includes annotated fields explicitly provided as None."""

        class _UserOptionalPrimaryKey(SuperModelPydanticMixin):
            """Model with an optional annotated primary key."""

            id: PrimaryKey | None
            name: str

        user = _UserOptionalPrimaryKey(id=None, name="John Doe")

        assert user.get_annotated_fields(PrimaryKey) == {
            "id": build_field_info(None, PrimaryKey, PrimaryKeyAnnotation)
        }

    def test_includes_falsy_non_none_values(self) -> None:
        """Test that it includes falsy values when the field is present."""

        user = User(id=0, name="Zero")

        assert user.get_annotated_fields(PrimaryKey) == {
            "id": build_field_info(0, PrimaryKey, PrimaryKeyAnnotation)
        }

    def test_matches_metadata_annotation_classes(self) -> None:
        """Test that it matches using the metadata annotation class itself."""

        user = User(id=1, name="John Doe")
        annotated_user = UserWithAnnotatedAnnotation(id=2, name="Jane")

        assert user.get_annotated_fields(PrimaryKeyAnnotation) == {
            "id": build_field_info(
                1,
                PrimaryKey,
                PrimaryKeyAnnotation,
                matched_metadata=(PrimaryKeyAnnotation,),
            )
        }

        assert annotated_user.get_annotated_fields(PrimaryKeyAnnotation) == {
            "id": build_field_info(
                2,
                PrimaryKey,
                PrimaryKeyAnnotation,
                matched_metadata=(PrimaryKeyAnnotation,),
            )
        }

    def test_matches_any_requested_annotation(self) -> None:
        """Test that it returns fields matching any provided annotation."""

        class _ModelWithTwoAnnotatedFields(SuperModelPydanticMixin):
            """Model with two different annotated fields."""

            first: PrimaryKey
            second: OtherAnnotatedField

        model = _ModelWithTwoAnnotatedFields(first=1, second=2)

        assert model.get_annotated_fields(OtherAnnotation) == {
            "second": build_field_info(
                2,
                OtherAnnotatedField,
                OtherAnnotation,
                matched_metadata=(OtherAnnotation,),
            )
        }

        assert model.get_annotated_fields(PrimaryKeyAnnotation, OtherAnnotation) == {
            "first": build_field_info(
                1,
                PrimaryKey,
                PrimaryKeyAnnotation,
                matched_metadata=(PrimaryKeyAnnotation,),
            ),
            "second": build_field_info(
                2,
                OtherAnnotatedField,
                OtherAnnotation,
                matched_metadata=(OtherAnnotation,),
            ),
        }

    def test_handles_nested_unions_and_annotated_types(self) -> None:
        """Test that it returns the first matching annotation found in nested unions."""

        class _NestedModel(SuperModelPydanticMixin):
            """Model with nested unions carrying annotated members."""

            id: (Annotated[int, PrimaryKeyAnnotation] | str) | float
            name: str

        int_model = _NestedModel(id=123, name="A")
        str_model = _NestedModel(id="x", name="B")

        expected = build_field_info(
            123,
            Annotated[int, PrimaryKeyAnnotation],
            PrimaryKeyAnnotation,
            matched_metadata=(PrimaryKeyAnnotation,),
        )

        assert int_model.get_annotated_fields(PrimaryKeyAnnotation) == {"id": expected}
        assert str_model.get_annotated_fields(PrimaryKeyAnnotation) == {"id": expected._replace(value="x")}

    def test_omits_unset_default_none_values(self) -> None:
        """Test that it omits default None values when the field was not explicitly set."""

        class _UserOptionalPrimaryKey(SuperModelPydanticMixin):
            """Model with an optional annotated primary key default."""

            id: PrimaryKey | None = None
            name: str

        unset_user = _UserOptionalPrimaryKey(name="A")
        explicit_user = _UserOptionalPrimaryKey(id=None, name="B")

        assert not unset_user.get_annotated_fields(PrimaryKey)
        assert explicit_user.get_annotated_fields(PrimaryKey) == {
            "id": build_field_info(None, PrimaryKey, PrimaryKeyAnnotation)
        }

    def test_returns_empty_for_unknown_annotations(self) -> None:
        """Test that it returns an empty mapping when no field carries the annotation."""

        class _MissingAnnotation:
            """Unknown annotation marker used only in this test."""

        user = User(id=1, name="John Doe")

        assert not user.get_annotated_fields(_MissingAnnotation)

    def test_returns_metadata_instances_for_class_based_lookup(self) -> None:
        """Test that it returns metadata instances when matching by metadata class."""

        theme = ThemeConfig(accent_color="#7dd3fc", theme_name="Aurora")

        annotated_fields = theme.get_annotated_fields(ThemeColorOptions)
        field_info = annotated_fields["accent_color"]
        matched_metadata = field_info.matched_metadata

        assert field_info == build_field_info(
            "#7dd3fc",
            ThemeColorField,
            "theme_color",
            matched_metadata[0],
            matched_metadata=matched_metadata,
        )

        assert len(matched_metadata) == 1
        assert isinstance(matched_metadata[0], ThemeColorOptions)
        assert matched_metadata[0].palette == "northern-lights"
        assert matched_metadata[0].allow_gradients is True

    def test_includes_inherited_annotated_fields(self) -> None:
        """Test that it returns annotated fields inherited from a parent model."""

        class _InheritedUser(User):
            """Extend the base user model with another field."""

            email: str

        user = _InheritedUser(id=5, name="Taylor", email="taylor@example.com")

        assert user.get_annotated_fields(PrimaryKey) == {
            "id": build_field_info(5, PrimaryKey, PrimaryKeyAnnotation)
        }

    def test_omits_pydantic_private_attributes(self) -> None:
        """Test that a private attribute carrying the annotation is not reported as a field."""

        class _UserWithPrivateAttribute(SuperModelPydanticMixin):
            """Model whose private attribute carries the same annotation as a field."""

            id: PrimaryKey
            _note: PrimaryKey = PrivateAttr(default=2)

        user = _UserWithPrivateAttribute(id=1)

        assert set(user.get_annotated_fields(PrimaryKey)) == {"id"}

    @pytest.mark.parametrize("model", [CountedUser, PlainCountedUser], ids=["pydantic", "plain"])
    def test_type_hints_resolved_once_per_class(
        self,
        monkeypatch: pytest.MonkeyPatch,
        model: type[SuperModelMixin],
    ) -> None:
        """Test that repeated lookups on one class resolve its type hints only once."""

        resolved: list[type[object]] = []

        def _counting_type_hints(model_type: type[object], include_extras: bool) -> dict[str, object]:
            """Record each resolution before delegating to the standard library."""

            resolved.append(model_type)

            return get_type_hints(model_type, include_extras=include_extras)

        monkeypatch.setattr("pydantic_super_model.annotation_lookup.get_type_hints", _counting_type_hints)

        lookups = [model().get_annotated_fields(PrimaryKey) for _ in range(3)]

        assert lookups == [{"id": build_field_info(0, PrimaryKey, PrimaryKeyAnnotation)}] * 3
        assert resolved == [model]

    @pytest.mark.parametrize("model", [MatchCountedUser, PlainMatchCountedUser], ids=["pydantic", "plain"])
    def test_annotations_matched_once_per_class(
        self,
        monkeypatch: pytest.MonkeyPatch,
        model: type[MatchCountedUser] | type[PlainMatchCountedUser],
    ) -> None:
        """Test that lookups on many instances of one class match its declarations only once."""

        matched: list[BoundAnnotation] = []
        find_match = BoundAnnotation.find_match

        def _counting_find_match(
            bound_annotation: BoundAnnotation, annotations: tuple[object, ...]
        ) -> AnnotatedFieldInfo | None:
            """Record each match before delegating to the real one."""

            matched.append(bound_annotation)

            return find_match(bound_annotation, annotations)

        monkeypatch.setattr(BoundAnnotation, "find_match", _counting_find_match)

        users = [model() for _ in range(3)]

        for user_id, user in enumerate(users, start=1):
            user.id = user_id

        first_lookup = users[0].get_annotated_fields(PrimaryKey)
        matches_for_first_lookup = len(matched)
        later_lookups = [user.get_annotated_fields(PrimaryKey) for user in users[1:]]

        assert [first_lookup, *later_lookups] == [
            {"id": build_field_info(user_id, PrimaryKey, PrimaryKeyAnnotation)} for user_id in (1, 2, 3)
        ]

        assert len(matched) == matches_for_first_lookup


class TestAnnotatedFieldValue:
    """Test that the first matching annotated field is returned."""

    def test_returns_first_matching_field_info(self) -> None:
        """Test that it returns the first matching annotated field info."""

        user = User(id=7, name="Jane")

        assert user.get_annotated_field_value(PrimaryKey) == build_field_info(
            7,
            PrimaryKey,
            PrimaryKeyAnnotation,
        )

    def test_raises_when_no_matching_field_exists(self) -> None:
        """Test that it raises when no field is annotated with the requested annotation."""

        user = UserNoAnnotations(id=1, name="X")

        with pytest.raises(ValueError):
            user.get_annotated_field_value(PrimaryKey)

    def test_returns_none_when_undefined_is_allowed(self) -> None:
        """Test that it returns None when no field exists and undefined values are allowed."""

        user = UserNoAnnotations(id=1, name="X")

        assert user.get_annotated_field_value(PrimaryKey, allow_undefined=True) is None

    def test_raises_on_disallowed_none_value(self) -> None:
        """Test that it raises when the matched field value is None."""

        class _OptionalPrimaryKeyModel(SuperModelPydanticMixin):
            """Model with an optional annotated primary key."""

            id: PrimaryKey | None
            name: str

        model = _OptionalPrimaryKeyModel(id=None, name="N")

        with pytest.raises(ValueError):
            model.get_annotated_field_value(PrimaryKey)

    def test_returns_field_info_when_none_is_allowed(self) -> None:
        """Test that it returns field info when allow_none is enabled."""

        class _OptionalPrimaryKeyModel(SuperModelPydanticMixin):
            """Model with an optional annotated primary key."""

            id: PrimaryKey | None
            name: str

        model = _OptionalPrimaryKeyModel(id=None, name="N")

        assert model.get_annotated_field_value(PrimaryKey, allow_none=True) == build_field_info(
            None,
            PrimaryKey,
            PrimaryKeyAnnotation,
        )

    def test_returns_field_info_for_falsy_values(self) -> None:
        """Test that it returns field info for falsy values other than None."""

        user = User(id=0, name="Zero")

        assert user.get_annotated_field_value(PrimaryKey) == build_field_info(
            0,
            PrimaryKey,
            PrimaryKeyAnnotation,
        )

    def test_returns_field_info_with_metadata_instances(self) -> None:
        """Test that it returns matched metadata instances for class-based lookup."""

        theme = ThemeConfig(accent_color="#7dd3fc", theme_name="Aurora")
        field_info = theme.get_annotated_field_value(ThemeColorOptions)

        assert field_info is not None
        assert field_info.value == "#7dd3fc"
        assert field_info.annotation == ThemeColorField
        assert field_info.metadata[0] == "theme_color"
        assert len(field_info.matched_metadata) == 1
        assert isinstance(field_info.matched_metadata[0], ThemeColorOptions)

    def test_returns_the_first_match_in_field_definition_order(self) -> None:
        """Test that it returns the first matching field based on model field order."""

        class _TwoPrimaryKeys(SuperModelPydanticMixin):
            """Model with two fields carrying the same annotation."""

            first_id: PrimaryKey
            second_id: PrimaryKey

        model = _TwoPrimaryKeys(first_id=1, second_id=2)

        assert model.get_annotated_field_value(PrimaryKey) == build_field_info(
            1,
            PrimaryKey,
            PrimaryKeyAnnotation,
        )
