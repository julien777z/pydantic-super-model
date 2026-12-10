from typing import Annotated, Generic, TypeVar

from pydantic import Field, PrivateAttr

from pydantic_super_model import FieldNotImplemented, SuperModelPydanticMixin
from tests.models.metadata import (
    MAXIMUM_BOUND,
    MINIMUM_BOUND,
    AliasValue,
    ColumnOptions,
    OtherAnnotatedField,
    PrimaryKey,
    PrimaryKeyAnnotation,
    SearchOptions,
    TaggedAlias,
    ThemeColorField,
)
from tests.models.plain_user import PlainAliasedColumnConfig, PlainColumnConfig, PlainCountedUser
from tests.models.sample_values import ACCENT_COLOR, THEME_NAME, USER_NAME

UserIdT = TypeVar("UserIdT", bound=int)


class User(SuperModelPydanticMixin):
    """User test model."""

    user_id: PrimaryKey
    name: str = USER_NAME


class InheritedUser(User):
    """User model extended with a field carrying no metadata."""

    email: str = "ada@example.com"


class OptionalPrimaryKeyUser(SuperModelPydanticMixin):
    """User model whose primary key defaults to None."""

    user_id: PrimaryKey | None = None
    name: str = USER_NAME


class PrivateAttributeUser(SuperModelPydanticMixin):
    """User model whose private attribute carries the same annotation as a field."""

    user_id: PrimaryKey
    _note: PrimaryKey = PrivateAttr(default=2)


class NestedUnionUser(SuperModelPydanticMixin):
    """User model whose primary key sits inside nested unions."""

    user_id: (Annotated[int, PrimaryKeyAnnotation] | str) | float
    name: str = USER_NAME


class UserNoAnnotations(SuperModelPydanticMixin):
    """User test model without annotations."""

    user_id: int
    name: str = USER_NAME


class UserWithUnionAnnotation(SuperModelPydanticMixin):
    """User test model with union."""

    user_id: PrimaryKey | str
    name: str = USER_NAME


class UserWithAnnotatedAnnotation(SuperModelPydanticMixin):
    """User test model with annotated annotation."""

    user_id: Annotated[int, PrimaryKeyAnnotation]
    name: str = USER_NAME


class UserWithType(SuperModelPydanticMixin, Generic[UserIdT]):
    """User test model with type."""

    user_id: UserIdT
    name: str = USER_NAME


class KeyedRecord(SuperModelPydanticMixin):
    """Model whose two fields carry different annotations."""

    first: PrimaryKey
    second: OtherAnnotatedField


class TwoPrimaryKeyRecord(SuperModelPydanticMixin):
    """Model whose two fields carry the same annotation."""

    first_id: PrimaryKey
    second_id: PrimaryKey


class NotImplementedFieldModel(SuperModelPydanticMixin):
    """Model with a required field marked as not implemented."""

    test_field: Annotated[int, FieldNotImplemented]


class OptionalNotImplementedFieldModel(SuperModelPydanticMixin):
    """Model with an optional field marked as not implemented."""

    test_field: Annotated[int | None, FieldNotImplemented] = None


class NotImplementedPrivateAttributeModel(SuperModelPydanticMixin):
    """Model with a private attribute marked as not implemented."""

    _test_field: Annotated[int, FieldNotImplemented] = PrivateAttr(default=1)


class ThemeConfig(SuperModelPydanticMixin):
    """Theme config model with instance-based metadata annotation."""

    accent_color: ThemeColorField = ACCENT_COLOR
    theme_name: str = THEME_NAME


class ColumnConfig(SuperModelPydanticMixin, PlainColumnConfig):
    """Column config model covering every annotation shape carrying metadata."""


class AliasedColumnConfig(SuperModelPydanticMixin, PlainAliasedColumnConfig):
    """Model with named and specialized annotation aliases."""


class InheritedColumnBase(SuperModelPydanticMixin):
    """Base model declaring inherited column metadata."""

    identifier: Annotated[str, ColumnOptions(name="identifier")]


class InheritedColumnChild(InheritedColumnBase):
    """Child model declaring additional column metadata."""

    label: Annotated[str, ColumnOptions(name="label")]


class UnionColumnConfig(SuperModelPydanticMixin):
    """Model whose union members carry different metadata types."""

    column: Annotated[int, ColumnOptions(name="numeric")] | Annotated[str, SearchOptions(weight=1)]


class GenericColumnConfig(SuperModelPydanticMixin, Generic[AliasValue]):
    """Model whose alias field takes the model's own type argument."""

    column: TaggedAlias[AliasValue] | None = None


ParametrizedColumnConfig = GenericColumnConfig[Annotated[str, ColumnOptions(name="model-argument")]]


class DerivedColumnConfig(GenericColumnConfig[Annotated[str, ColumnOptions(name="derived-argument")]]):
    """Model deriving from a parametrized generic model."""


class CountedUser(SuperModelPydanticMixin, PlainCountedUser):
    """User model whose type hint resolutions one test counts."""


class BoundedConfig(SuperModelPydanticMixin):
    """Model whose constraints Pydantic moves from Field onto the field's metadata."""

    minimum: int = Field(default=1, gt=MINIMUM_BOUND.gt)
    maximum: Annotated[int, Field(lt=MAXIMUM_BOUND.lt)] = 9
