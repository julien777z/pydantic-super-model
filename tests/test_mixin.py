from typing import Final

import pytest

from pydantic_super_model import SuperModelMixin
from tests.fixtures.model_kinds import (
    ColumnModel,
    OptionalPrimaryKeyUserModel,
    PrimaryKeyUserModel,
    ThemeModel,
    UnannotatedUserModel,
    UserModel,
)
from tests.models.metadata import (
    THEME_COLOR_LABEL,
    THEME_COLOR_OPTIONS,
    ColumnOptions,
    PrimaryKey,
    PrimaryKeyAnnotation,
    SearchOptions,
    ThemeColorField,
    ThemeColorOptions,
    UnusedAnnotation,
)
from tests.models.plain_user import (
    PlainNotImplementedFieldModel,
    PlainOptionalPrimaryKeyUser,
    PlainUser,
    PlainUserWithType,
)
from tests.models.sample_values import ACCENT_COLOR
from tests.models.user import (
    InheritedColumnChild,
    InheritedUser,
    OptionalPrimaryKeyUser,
    TwoPrimaryKeyRecord,
    User,
    UserWithType,
)
from tests.utils import create_annotated_field_info

USER_IDS: Final = [pytest.param(1, id="truthy"), pytest.param(0, id="falsy")]


class TestSuperModelMixin:
    """Test the mixin's annotation introspection and generic type resolution."""

    @pytest.mark.parametrize("user_id", USER_IDS)
    @pytest.mark.parametrize(
        ("annotation", "matched_metadata"),
        [
            pytest.param(PrimaryKey, (), id="alias"),
            pytest.param(PrimaryKeyAnnotation, (PrimaryKeyAnnotation,), id="metadata-class"),
        ],
    )
    def test_matches_primary_key(
        self,
        primary_key_user_model: PrimaryKeyUserModel,
        user_id: int,
        annotation: object,
        matched_metadata: tuple[object, ...],
    ) -> None:
        """Test that a field is matched by its alias or its metadata class and returned with its value."""

        assert primary_key_user_model(user_id=user_id).get_annotated_fields(annotation) == {
            "user_id": create_annotated_field_info(
                user_id, PrimaryKey, PrimaryKeyAnnotation, matched_metadata=matched_metadata
            )
        }

    def test_matches_bare_type(self, unannotated_user_model: UnannotatedUserModel) -> None:
        """Test that a field whose type hint is exactly a requested type is matched."""

        assert unannotated_user_model(user_id=1).get_annotated_fields(int) == {
            "user_id": create_annotated_field_info(1, int)
        }

    def test_unannotated_fields_match_nothing(self, unannotated_user_model: UnannotatedUserModel) -> None:
        """Test that fields carrying no metadata do not match an annotation."""

        assert not unannotated_user_model(user_id=1).get_annotated_fields(PrimaryKey)

    @pytest.mark.parametrize(
        "annotations",
        [pytest.param((), id="none-requested"), pytest.param((UnusedAnnotation,), id="unused")],
    )
    def test_unmatched_annotations(self, user_model: UserModel, annotations: tuple[object, ...]) -> None:
        """Test that requesting no annotation, or one no field carries, matches nothing."""

        assert not user_model(user_id=1).get_annotated_fields(*annotations)

    @pytest.mark.parametrize(
        "user",
        [
            pytest.param(OptionalPrimaryKeyUser(user_id=None), id="pydantic-explicit"),
            pytest.param(PlainOptionalPrimaryKeyUser(user_id=None), id="plain-explicit"),
            pytest.param(PlainOptionalPrimaryKeyUser(), id="plain-unset"),
        ],
    )
    def test_includes_none(self, user: OptionalPrimaryKeyUser | PlainOptionalPrimaryKeyUser) -> None:
        """Test that a None value is returned when set, or on a plain class that cannot tell it was unset."""

        assert user.get_annotated_fields(PrimaryKey) == {
            "user_id": create_annotated_field_info(None, PrimaryKey, PrimaryKeyAnnotation)
        }

    def test_returns_metadata_instances(self, theme_model: ThemeModel) -> None:
        """Test that matching by a metadata class returns the metadata instance the field carries."""

        assert theme_model().get_annotated_fields(ThemeColorOptions) == {
            "accent_color": create_annotated_field_info(
                ACCENT_COLOR,
                ThemeColorField,
                THEME_COLOR_LABEL,
                THEME_COLOR_OPTIONS,
                matched_metadata=(THEME_COLOR_OPTIONS,),
            )
        }

    def test_includes_inherited_fields(self) -> None:
        """Test that annotated fields inherited from a parent model are returned."""

        assert InheritedUser(user_id=5).get_annotated_fields(PrimaryKey) == {
            "user_id": create_annotated_field_info(5, PrimaryKey, PrimaryKeyAnnotation)
        }

    @pytest.mark.parametrize("user_id", USER_IDS)
    def test_value_returns_first_match(self, user_model: UserModel, user_id: int) -> None:
        """Test that the matched field's info is returned, whatever its value's truthiness."""

        assert user_model(user_id=user_id).get_annotated_field_value(
            PrimaryKey
        ) == create_annotated_field_info(user_id, PrimaryKey, PrimaryKeyAnnotation)

    def test_value_follows_definition_order(self) -> None:
        """Test that the first field in definition order is returned when several match."""

        record = TwoPrimaryKeyRecord(first_id=1, second_id=2)

        assert record.get_annotated_field_value(PrimaryKey) == create_annotated_field_info(
            1, PrimaryKey, PrimaryKeyAnnotation
        )

    def test_value_raises_without_match(self, unannotated_user_model: UnannotatedUserModel) -> None:
        """Test that a missing match raises unless undefined values are allowed."""

        user = unannotated_user_model(user_id=1)

        with pytest.raises(ValueError):
            user.get_annotated_field_value(PrimaryKey)

        assert user.get_annotated_field_value(PrimaryKey, allow_undefined=True) is None

    def test_value_raises_on_none(self, optional_primary_key_user_model: OptionalPrimaryKeyUserModel) -> None:
        """Test that a None value raises unless None is allowed."""

        user = optional_primary_key_user_model(user_id=None)

        with pytest.raises(ValueError):
            user.get_annotated_field_value(PrimaryKey)

        assert user.get_annotated_field_value(PrimaryKey, allow_none=True) == create_annotated_field_info(
            None, PrimaryKey, PrimaryKeyAnnotation
        )

    @pytest.mark.parametrize(
        ("user", "expected"),
        [
            pytest.param(UserWithType[int](user_id=1), int, id="pydantic-parametrized"),
            pytest.param(PlainUserWithType[int](user_id=1), int, id="plain-parametrized"),
            pytest.param(User(user_id=1), None, id="pydantic-unparametrized"),
            pytest.param(PlainUser(user_id=1), None, id="plain-unparametrized"),
        ],
    )
    def test_get_type(self, user: SuperModelMixin, expected: type[object] | None) -> None:
        """Test that an instance reports the type argument it was built with, or None without one."""

        assert user.get_type() is expected

    def test_validation_rejects_marked_field(self) -> None:
        """Test that validating a plain instance with a not-implemented field raises."""

        with pytest.raises(NotImplementedError):
            PlainNotImplementedFieldModel(test_field=1).validate_not_implemented_fields()

    def test_validation_passes_without_markers(self, user_model: UserModel) -> None:
        """Test that validating an instance without not-implemented fields passes."""

        user_model(user_id=1).validate_not_implemented_fields()

    @pytest.mark.parametrize(
        ("field_name", "names"),
        [
            pytest.param("bare", ["bare"], id="bare"),
            pytest.param("optional", ["optional"], id="optional-union"),
            pytest.param("nested", ["inner", "outer"], id="nested-annotated"),
            pytest.param("unannotated", [], id="unannotated"),
        ],
    )
    def test_field_metadata(self, column_model: ColumnModel, field_name: str, names: list[str]) -> None:
        """Test that a field's metadata of the requested type is returned for every annotation shape."""

        assert [item.name for item in column_model.field_metadata(field_name, ColumnOptions)] == names

    @pytest.mark.parametrize(
        ("metadata_types", "expected_types"),
        [
            pytest.param((SearchOptions,), [SearchOptions], id="one-type"),
            pytest.param((ColumnOptions, SearchOptions), [ColumnOptions, SearchOptions], id="two-types"),
            pytest.param((), [], id="no-types"),
        ],
    )
    def test_field_metadata_types(
        self,
        column_model: ColumnModel,
        metadata_types: tuple[type[object], ...],
        expected_types: list[type[object]],
    ) -> None:
        """Test that only metadata of the requested types is returned, in declaration order."""

        metadata = column_model.field_metadata("bare", *metadata_types)

        assert [type(item) for item in metadata] == expected_types

    @pytest.mark.parametrize(
        "metadata_types",
        [pytest.param((ColumnOptions,), id="with-types"), pytest.param((), id="without-types")],
    )
    def test_field_metadata_undeclared(
        self,
        column_model: ColumnModel,
        metadata_types: tuple[type[object], ...],
    ) -> None:
        """Test that an undeclared field raises whether or not metadata types are requested."""

        with pytest.raises(KeyError):
            column_model.field_metadata("missing", *metadata_types)

    def test_first_field_metadata(self, column_model: ColumnModel) -> None:
        """Test that the first metadata instance is returned, or None when the field carries none."""

        first = column_model.first_field_metadata("nested", ColumnOptions)

        assert first is not None
        assert first.name == "inner"
        assert column_model.first_field_metadata("unannotated", ColumnOptions) is None

    @pytest.mark.parametrize(
        ("metadata_types", "field_names"),
        [
            pytest.param((ColumnOptions,), {"bare", "optional", "nested"}, id="column"),
            pytest.param((SearchOptions,), {"bare"}, id="narrower"),
            pytest.param((ColumnOptions, SearchOptions), {"bare", "optional", "nested"}, id="either"),
            pytest.param((), set[str](), id="none-requested"),
        ],
    )
    def test_field_names_with_metadata(
        self,
        column_model: ColumnModel,
        metadata_types: tuple[type[object], ...],
        field_names: set[str],
    ) -> None:
        """Test that the fields carrying any requested metadata type are selected."""

        assert column_model.field_names_with_metadata(*metadata_types) == field_names

    def test_inherited_field_metadata(self) -> None:
        """Test that metadata of fields a subclass inherits is resolved."""

        assert InheritedColumnChild.field_names_with_metadata(ColumnOptions) == {"identifier", "label"}
        assert [item.name for item in InheritedColumnChild.field_metadata("identifier", ColumnOptions)] == [
            "identifier"
        ]
