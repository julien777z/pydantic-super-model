from collections.abc import Callable, Hashable
from functools import wraps
from typing import Final, TypeVar, TypeVarTuple, Unpack, cast

Arguments = TypeVarTuple("Arguments")
ResultT = TypeVar("ResultT")

CLASS_CACHE_ATTRIBUTE: Final[str] = "__super_model_cache__"


def cache_per_class(
    function: Callable[[type[object], Unpack[Arguments]], ResultT],
) -> Callable[[type[object], Unpack[Arguments]], ResultT]:
    """Cache a function of a class on that class, so the class stays free to be collected."""

    @wraps(function)
    def cached(owner: type[object], *args: Unpack[Arguments]) -> ResultT:
        cache: dict[Hashable, object] | None = owner.__dict__.get(CLASS_CACHE_ATTRIBUTE)

        if cache is None:
            cache = {}

            try:
                setattr(owner, CLASS_CACHE_ATTRIBUTE, cache)
            except (TypeError, AttributeError):
                return function(owner, *args)

        key = (function, args)

        if key not in cache:
            cache[key] = function(owner, *args)

        return cast(ResultT, cache[key])

    return cached
