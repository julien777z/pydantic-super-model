from collections import OrderedDict
from collections.abc import Callable, Hashable
from contextlib import suppress
from functools import wraps
from typing import Final, TypeVar, TypeVarTuple, Unpack, cast

Arguments = TypeVarTuple("Arguments")
ResultT = TypeVar("ResultT")

CLASS_CACHE_ATTRIBUTE: Final[str] = "__super_model_cache__"
CLASS_CACHE_SIZE: Final[int] = 128


def cache_per_class(
    function: Callable[[type[object], Unpack[Arguments]], ResultT],
) -> Callable[[type[object], Unpack[Arguments]], ResultT]:
    """Cache a function's results on the class, keeping the class collectable and dropping the oldest."""

    @wraps(function)
    def cached(owner: type[object], *args: Unpack[Arguments]) -> ResultT:
        class_cache: dict[Callable[..., object], OrderedDict[Hashable, object]] | None = owner.__dict__.get(
            CLASS_CACHE_ATTRIBUTE
        )

        if class_cache is None:
            class_cache = {}

            try:
                setattr(owner, CLASS_CACHE_ATTRIBUTE, class_cache)
            except (TypeError, AttributeError):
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
