from collections.abc import Callable, Hashable
from functools import wraps
from typing import Concatenate, ParamSpec, TypeVar, cast

Arguments = ParamSpec("Arguments")
ResultT = TypeVar("ResultT")

# Stored on the class itself, so a cached value that refers back to its class is freed along with it.
CLASS_CACHE_ATTRIBUTE = "__super_model_cache__"


def cache_per_class(
    function: Callable[Concatenate[type[object], Arguments], ResultT],
) -> Callable[Concatenate[type[object], Arguments], ResultT]:
    """Cache a function of a class on that class, so the class stays free to be collected."""

    @wraps(function)
    def cached(owner: type[object], *args: Arguments.args, **kwargs: Arguments.kwargs) -> ResultT:
        cache: dict[Hashable, object] | None = owner.__dict__.get(CLASS_CACHE_ATTRIBUTE)

        if cache is None:
            cache = {}

            try:
                setattr(owner, CLASS_CACHE_ATTRIBUTE, cache)
            except TypeError:
                # Built-in and extension types reject new attributes, so their results are not cached.
                return function(owner, *args, **kwargs)

        key = (function, args, tuple(kwargs.items()))

        if key not in cache:
            cache[key] = function(owner, *args, **kwargs)

        return cast(ResultT, cache[key])

    return cached
