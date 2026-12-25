from collections import OrderedDict
from collections.abc import Callable, Hashable
from contextlib import suppress
from functools import wraps
from typing import Final, TypeVar, TypeVarTuple, cast

OwnerT = TypeVar("OwnerT", bound=type[object])
Arguments = TypeVarTuple("Arguments")
ResultT = TypeVar("ResultT")

CLASS_CACHE_ATTRIBUTE: Final[str] = "__super_model_cache__"
CLASS_CACHE_SIZE: Final[int] = 128


def cache_per_class(
    function: Callable[[OwnerT, *Arguments], ResultT],
) -> Callable[[OwnerT, *Arguments], ResultT]:
    """Cache a function's most recent results on the class it is called with."""

    @wraps(function)
    def cached(owner: OwnerT, *args: *Arguments) -> ResultT:
        class_cache: dict[Callable[..., object], OrderedDict[Hashable, object]] | None = owner.__dict__.get(
            CLASS_CACHE_ATTRIBUTE
        )

        if class_cache is None:
            class_cache = {}

            try:
                type.__setattr__(owner, CLASS_CACHE_ATTRIBUTE, class_cache)
            except TypeError:
                return function(owner, *args)

        results = class_cache.get(function)

        if results is None:
            results = class_cache.setdefault(function, OrderedDict())

        try:
            return cast(ResultT, results[args])
        except KeyError:
            pass

        result = function(owner, *args)

        if len(results) >= CLASS_CACHE_SIZE:
            with suppress(KeyError):
                results.popitem(last=False)

        results[args] = result

        return result

    return cached


def clear_class_cache(owner: type[object]) -> None:
    """Drop the results cached on a class."""

    type.__setattr__(owner, CLASS_CACHE_ATTRIBUTE, {})
