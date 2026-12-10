from typing import Final

import pytest

from tests.models.plain_user import (
    PlainAliasedColumnConfig,
    PlainColumnConfig,
    PlainOptionalPrimaryKeyUser,
    PlainThemeConfig,
    PlainUser,
    PlainUserNoAnnotations,
    PlainUserWithAnnotatedAnnotation,
    PlainUserWithType,
    PlainUserWithUnionAnnotation,
)
from tests.models.user import (
    AliasedColumnConfig,
    ColumnConfig,
    OptionalPrimaryKeyUser,
    ThemeConfig,
    User,
    UserNoAnnotations,
    UserWithAnnotatedAnnotation,
    UserWithType,
    UserWithUnionAnnotation,
)

MODEL_KINDS: Final = ["pydantic", "plain"]

UserModel = type[User] | type[PlainUser]
PrimaryKeyUserModel = (
    UserModel
    | type[UserWithUnionAnnotation]
    | type[PlainUserWithUnionAnnotation]
    | type[UserWithAnnotatedAnnotation]
    | type[PlainUserWithAnnotatedAnnotation]
)
UnannotatedUserModel = type[UserNoAnnotations] | type[PlainUserNoAnnotations]
OptionalPrimaryKeyUserModel = type[OptionalPrimaryKeyUser] | type[PlainOptionalPrimaryKeyUser]
GenericUserModel = type[UserWithType[int]] | type[PlainUserWithType[int]]
ThemeModel = type[ThemeConfig] | type[PlainThemeConfig]
ColumnModel = type[ColumnConfig] | type[PlainColumnConfig]
AliasedModel = type[AliasedColumnConfig] | type[PlainAliasedColumnConfig]


@pytest.fixture(name="user_model", params=[User, PlainUser], ids=MODEL_KINDS)
def user_model_fixture(request: pytest.FixtureRequest) -> UserModel:
    """Return each user model whose id is a primary key."""

    return request.param


@pytest.fixture(
    name="primary_key_user_model",
    params=[
        User,
        PlainUser,
        UserWithUnionAnnotation,
        PlainUserWithUnionAnnotation,
        UserWithAnnotatedAnnotation,
        PlainUserWithAnnotatedAnnotation,
    ],
    ids=["pydantic-alias", "plain-alias", "pydantic-union", "plain-union", "pydantic-inline", "plain-inline"],
)
def primary_key_user_model_fixture(request: pytest.FixtureRequest) -> PrimaryKeyUserModel:
    """Return each user model carrying the primary key annotation, in every annotation shape."""

    return request.param


@pytest.fixture(
    name="unannotated_user_model", params=[UserNoAnnotations, PlainUserNoAnnotations], ids=MODEL_KINDS
)
def unannotated_user_model_fixture(request: pytest.FixtureRequest) -> UnannotatedUserModel:
    """Return each user model whose fields carry no metadata."""

    return request.param


@pytest.fixture(
    name="optional_primary_key_user_model",
    params=[OptionalPrimaryKeyUser, PlainOptionalPrimaryKeyUser],
    ids=MODEL_KINDS,
)
def optional_primary_key_user_model_fixture(request: pytest.FixtureRequest) -> OptionalPrimaryKeyUserModel:
    """Return each user model whose primary key may be None."""

    return request.param


@pytest.fixture(
    name="generic_user_model", params=[UserWithType[int], PlainUserWithType[int]], ids=MODEL_KINDS
)
def generic_user_model_fixture(request: pytest.FixtureRequest) -> GenericUserModel:
    """Return each user model parametrized with int."""

    return request.param


@pytest.fixture(name="theme_model", params=[ThemeConfig, PlainThemeConfig], ids=MODEL_KINDS)
def theme_model_fixture(request: pytest.FixtureRequest) -> ThemeModel:
    """Return each theme model whose accent color carries metadata instances."""

    return request.param


@pytest.fixture(name="column_model", params=[ColumnConfig, PlainColumnConfig], ids=MODEL_KINDS)
def column_model_fixture(request: pytest.FixtureRequest) -> ColumnModel:
    """Return each column model covering every annotation shape carrying metadata."""

    return request.param


@pytest.fixture(name="aliased_model", params=[AliasedColumnConfig, PlainAliasedColumnConfig], ids=MODEL_KINDS)
def aliased_model_fixture(request: pytest.FixtureRequest) -> AliasedModel:
    """Return each model declaring named alias fields."""

    return request.param
