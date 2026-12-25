from typing import Annotated, Final

from annotated_types import Gt, Lt
from pydantic import Field
from typing_extensions import TypeAliasType, TypeVar, TypeVarTuple


class PrimaryKeyAnnotation:
    """Metadata marking a field as a primary key."""


class OtherAnnotation:
    """Metadata marking another annotated field."""


class ThemeColorOptions:
    """Metadata options describing theme color rendering."""

    def __init__(self, *, palette: str, allow_gradients: bool) -> None:
        self.palette = palette
        self.allow_gradients = allow_gradients


class UnusedAnnotation:
    """Metadata no test model carries."""


class ColumnOptions:
    """Metadata options identifying a column."""

    def __init__(self, *, name: str) -> None:
        self.name = name


class SearchOptions:
    """Metadata options describing search behavior."""

    def __init__(self, *, weight: int) -> None:
        self.weight = weight


class RecordingAnnotation:
    """Annotation recording everything a lookup compares it with."""

    def __init__(self) -> None:
        self.comparisons: list[object] = []

    def __eq__(self, other: object) -> bool:
        self.comparisons.append(other)

        return self is other

    def __hash__(self) -> int:
        return id(self)


THEME_COLOR_LABEL: Final = "theme_color"
THEME_COLOR_OPTIONS: Final = ThemeColorOptions(palette="northern-lights", allow_gradients=True)
MINIMUM_BOUND: Final = Gt(gt=0)
MAXIMUM_BOUND: Final = Lt(lt=10)

PrimaryKey = Annotated[int, PrimaryKeyAnnotation]
ConstrainedPrimaryKey = Annotated[int, Field(gt=MINIMUM_BOUND.gt), PrimaryKeyAnnotation]
OtherAnnotatedField = Annotated[int, OtherAnnotation]
ThemeColorField = Annotated[str, THEME_COLOR_LABEL, THEME_COLOR_OPTIONS]

BareColumnField = Annotated[str, ColumnOptions(name="bare"), SearchOptions(weight=1)]
OptionalColumnField = Annotated[str, ColumnOptions(name="optional")]
NestedColumnField = Annotated[Annotated[str, ColumnOptions(name="inner")], ColumnOptions(name="outer")]


AliasedColumnField = TypeAliasType("AliasedColumnField", Annotated[str, ColumnOptions(name="alias")])
NestedAliasedColumnField = TypeAliasType(
    "NestedAliasedColumnField", Annotated[AliasedColumnField, SearchOptions(weight=3)]
)

AliasValue = TypeVar("AliasValue")
GenericAliasedColumnField = TypeAliasType(
    "GenericAliasedColumnField",
    Annotated[AliasValue, ColumnOptions(name="generic")],
    type_params=(AliasValue,),
)

IdentityAlias = TypeAliasType("IdentityAlias", AliasValue, type_params=(AliasValue,))
IdentityColumnField = IdentityAlias[Annotated[str, ColumnOptions(name="argument")]]
NestedIdentityColumnField = IdentityAlias[
    IdentityAlias[Annotated[str, ColumnOptions(name="nested-argument")]]
]

TaggedAlias = TypeAliasType(
    "TaggedAlias", Annotated[AliasValue, SearchOptions(weight=9)], type_params=(AliasValue,)
)

TaggedColumnField = TaggedAlias[Annotated[str, ColumnOptions(name="tagged-argument")]]

ForwardedAlias = TypeAliasType("ForwardedAlias", IdentityAlias[AliasValue], type_params=(AliasValue,))
ForwardedColumnField = ForwardedAlias[Annotated[str, ColumnOptions(name="forwarded-argument")]]
ForwardedTaggedAlias = TypeAliasType(
    "ForwardedTaggedAlias",
    IdentityAlias[Annotated[AliasValue, SearchOptions(weight=11)]],
    type_params=(AliasValue,),
)

ForwardedTaggedColumnField = ForwardedTaggedAlias[
    Annotated[str, ColumnOptions(name="forwarded-tagged-argument")]
]

NestedForwardedColumnField = ForwardedAlias[
    ForwardedAlias[Annotated[str, ColumnOptions(name="nested-forwarded")]]
]


AliasValues = TypeVarTuple("AliasValues")
TrailingAlias = TypeAliasType(
    "TrailingAlias", Annotated[AliasValue, SearchOptions(weight=13)], type_params=(AliasValues, AliasValue)
)

TrailingColumnField = TrailingAlias[str, bytes, Annotated[str, ColumnOptions(name="trailing-argument")]]

# A caller's type argument must not bind a parameter the alias never declared, so this alias uses
# one outside its scope, which the type system rejects.
FreeParameterAlias = TypeAliasType(
    "FreeParameterAlias",
    Annotated[AliasValue, SearchOptions(weight=17)],  # pyright: ignore[reportGeneralTypeIssues]
)

ScopedAlias = TypeAliasType("ScopedAlias", FreeParameterAlias, type_params=(AliasValue,))
ScopedColumnField = ScopedAlias[Annotated[str, ColumnOptions(name="caller-argument")]]

DefaultedValue = TypeVar("DefaultedValue", default=Annotated[str, ColumnOptions(name="default-argument")])
DefaultedAlias = TypeAliasType(
    "DefaultedAlias", Annotated[DefaultedValue, SearchOptions(weight=19)], type_params=(DefaultedValue,)
)

OverriddenDefaultColumnField = DefaultedAlias[Annotated[str, ColumnOptions(name="written-argument")]]
