from typing import Annotated, Final, Generic

from pydantic import BaseModel, ConfigDict, Field, PrivateAttr

from pydantic_super_model import FieldNotImplemented, SuperModelPydanticMixin
from tests.models.metadata import (
    MAXIMUM_BOUND,
    MINIMUM_BOUND,
    AliasValue,
    ColumnOptions,
    ConstrainedPrimaryKey,
    OtherAnnotatedField,
    PrimaryKey,
    PrimaryKeyAnnotation,
    SearchOptions,
    TaggedAlias,
    ThemeColorField,
)
from tests.models.plain_user import (
    PlainAliasedColumnConfig,
    PlainColumnConfig,
    UserIdT,
)
from tests.models.sample_values import ACCENT_COLOR, THEME_NAME, USER_NAME


class User(SuperModelPydanticMixin):
    """User test model."""

    user_id: PrimaryKey
    name: str = USER_NAME


class InheritedUser(User):
    """User model extended with a field carrying no metadata."""

    email: str = "user@example.com"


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


class BareMarkerFieldModel(SuperModelPydanticMixin):
    """Model with a field typed as the not-implemented marker itself."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    test_field: FieldNotImplemented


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


class OtherGenericColumnConfig(SuperModelPydanticMixin, Generic[AliasValue]):
    """Model sharing its type parameter with another generic model."""

    other: TaggedAlias[AliasValue] | None = None


class TwoArgumentConfig(
    GenericColumnConfig[Annotated[str, ColumnOptions(name="first-argument")]],
    OtherGenericColumnConfig[Annotated[str, ColumnOptions(name="second-argument")]],
):
    """Model giving two generic bases different arguments for one shared parameter."""


class FinalConfig(SuperModelPydanticMixin):
    """Model whose metadata sits inside Final."""

    COLUMN: Final[Annotated[str, ColumnOptions(name="final")] | None]


class BoundedConfig(SuperModelPydanticMixin):
    """Model whose constraints Pydantic moves from Field onto the field's metadata."""

    minimum: int = Field(default=1, gt=MINIMUM_BOUND.gt)
    maximum: Annotated[int, Field(lt=MAXIMUM_BOUND.lt)] = 9


class ConstrainedKeyRecord(SuperModelPydanticMixin):
    """Model whose annotated fields also take constraints through Field."""

    bounded: PrimaryKey = Field(default=1, gt=MINIMUM_BOUND.gt)
    strict: PrimaryKey = Field(default=1, strict=True)
    constrained: ConstrainedPrimaryKey = 1
    limited: Annotated[int, Field(lt=MAXIMUM_BOUND.lt)] = 1


class ForwardReferenceConfig(SuperModelPydanticMixin):
    """Model whose field names a class declared after it."""

    target: Annotated["ForwardTarget", PrimaryKeyAnnotation] | None = None


class RebuiltConfig(SuperModelPydanticMixin):
    """Model whose fields Pydantic collects again once its forward reference resolves."""

    key: PrimaryKey = Field(default=1, gt=MINIMUM_BOUND.gt)
    target: "ForwardTarget | None" = None


class ForwardTarget(BaseModel):
    """Model declared after the models that refer to it."""
