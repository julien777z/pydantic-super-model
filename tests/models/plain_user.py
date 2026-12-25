from typing import Annotated, ClassVar, Final, Generic, TypeVar

from pydantic_super_model import FieldNotImplemented, SuperModelMixin
from tests.models.metadata import (
    BareColumnField,
    ColumnOptions,
    DefaultedAlias,
    ForwardedColumnField,
    ForwardedTaggedColumnField,
    GenericAliasedColumnField,
    IdentityColumnField,
    NestedAliasedColumnField,
    NestedColumnField,
    NestedForwardedColumnField,
    NestedIdentityColumnField,
    OptionalColumnField,
    OverriddenDefaultColumnField,
    PrimaryKey,
    ScopedColumnField,
    TaggedColumnField,
    ThemeColorField,
    TrailingColumnField,
)
from tests.models.sample_values import ACCENT_COLOR, THEME_NAME, USER_NAME

UserIdT = TypeVar("UserIdT", bound=int)
LabelT = TypeVar("LabelT")


class PlainUser(SuperModelMixin):
    """Plain-class user test model."""

    user_id: PrimaryKey
    name: str

    def __init__(self, user_id: PrimaryKey, name: str = USER_NAME) -> None:
        self.user_id = user_id
        self.name = name


class FrozenClassMeta(type):
    """Metaclass that forbids setting attributes on its classes."""

    def __setattr__(cls, name: str, value: object) -> None:
        raise AttributeError(name)


class FrozenPlainUser(PlainUser, metaclass=FrozenClassMeta):
    """Plain-class user whose class rejects new attributes."""


class PlainOptionalPrimaryKeyUser(SuperModelMixin):
    """Plain-class user whose primary key may be None."""

    user_id: PrimaryKey | None
    name: str

    def __init__(self, user_id: PrimaryKey | None = None, name: str = USER_NAME) -> None:
        self.user_id = user_id
        self.name = name


class PlainUserNoAnnotations(SuperModelMixin):
    """Plain-class user test model without annotations."""

    user_id: int
    name: str

    def __init__(self, user_id: int, name: str = USER_NAME) -> None:
        self.user_id = user_id
        self.name = name


class PlainUserWithUnionAnnotation(SuperModelMixin):
    """Plain-class user test model with union."""

    user_id: PrimaryKey | str
    name: str

    def __init__(self, user_id: PrimaryKey | str, name: str = USER_NAME) -> None:
        self.user_id = user_id
        self.name = name


class PlainUserWithType(SuperModelMixin, Generic[UserIdT]):
    """Plain-class user test model with type."""

    user_id: UserIdT
    name: str

    def __init__(self, user_id: UserIdT, name: str = USER_NAME) -> None:
        self.user_id = user_id
        self.name = name


class PlainLabel(Generic[LabelT]):
    """Plain generic base carrying a label type."""


class PlainLabeledUser(PlainUserWithType[int], PlainLabel[str]):
    """Plain user binding a different type argument on each generic base."""


class PlainNotImplementedFieldModel(SuperModelMixin):
    """Plain-class model with a field marked as not implemented."""

    test_field: Annotated[int, FieldNotImplemented]

    def __init__(self, test_field: int) -> None:
        self.test_field = test_field


class PlainThemeConfig(SuperModelMixin):
    """Plain-class theme config model with instance-based metadata annotation."""

    accent_color: ThemeColorField
    theme_name: str

    def __init__(self, accent_color: ThemeColorField = ACCENT_COLOR, theme_name: str = THEME_NAME) -> None:
        self.accent_color = accent_color
        self.theme_name = theme_name


class PlainColumnConfig(SuperModelMixin):
    """Plain-class column config model covering every annotation shape carrying metadata."""

    bare: BareColumnField
    optional: OptionalColumnField | None
    nested: NestedColumnField
    unannotated: str


class PlainAliasedColumnConfig(SuperModelMixin):
    """Plain model with named and specialized annotation aliases."""

    column: NestedAliasedColumnField | None = None
    generic: GenericAliasedColumnField[int] = 1
    identity: IdentityColumnField = "value"
    nested_identity: NestedIdentityColumnField = "nested"
    tagged: TaggedColumnField = "tagged"
    forwarded: ForwardedColumnField = "forwarded"
    forwarded_tagged: ForwardedTaggedColumnField = "forwarded-tagged"
    nested_forwarded: NestedForwardedColumnField = "nested-forwarded"
    scoped: ScopedColumnField = "scoped"


class PlainParameterAliasConfig(SuperModelMixin):
    """Plain model whose aliases bind variadic and defaulted type parameters."""

    trailing: TrailingColumnField
    defaulted: DefaultedAlias
    overridden: OverriddenDefaultColumnField


class PlainClassVariableConfig(SuperModelMixin):
    """Plain class distinguishing metadata-bearing fields and class variables."""

    column: Annotated[str, ColumnOptions(name="column")]
    DEFAULT_COLUMN: ClassVar[Annotated[str, ColumnOptions(name="default")]] = "x"
    WRAPPED_COLUMN: Annotated[ClassVar[str], ColumnOptions(name="wrapped")] = "x"
    BARE_COLUMN: ClassVar = "x"


class PlainUnhashableMetadataConfig(SuperModelMixin):
    """Plain class whose metadata cannot be hashed."""

    column: Annotated[str, ["unhashable"]]


class PlainFinalConfig(SuperModelMixin):
    """Plain class whose metadata sits inside Final."""

    COLUMN: Final[Annotated[str, ColumnOptions(name="final")] | None] = None


class PlainGenericColumnConfig(SuperModelMixin, Generic[LabelT]):
    """Plain class whose field is its own type parameter."""

    column: LabelT

    def __init__(self, column: LabelT) -> None:
        self.column = column


class PlainDerivedColumnConfig(
    PlainGenericColumnConfig[Annotated[str, ColumnOptions(name="plain-argument")]]
):
    """Plain class deriving from a parametrized generic class."""


class PlainOtherGenericColumnConfig(SuperModelMixin, Generic[LabelT]):
    """Plain class sharing its type parameter with another generic class."""

    other: LabelT


class PlainTwoArgumentConfig(
    PlainGenericColumnConfig[Annotated[str, ColumnOptions(name="first-argument")]],
    PlainOtherGenericColumnConfig[Annotated[str, ColumnOptions(name="second-argument")]],
):
    """Plain class giving two generic bases different arguments for one shared parameter."""


class PlainForwardingColumnConfig(PlainGenericColumnConfig[LabelT], Generic[LabelT]):
    """Plain generic class forwarding its type parameter to its base."""


class PlainForwardedColumnConfig(
    PlainForwardingColumnConfig[Annotated[str, ColumnOptions(name="forwarded-argument")]]
):
    """Plain class whose type argument reaches the field through an intermediate generic class."""
