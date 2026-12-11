from typing import get_origin

from generics import get_filled_type

from pydantic_super_model.lib.class_cache import cache_per_class


def filled_generic_type(model: object, super_model_type: type[object]) -> type | None:
    """Return the concrete type bound to the base's first type parameter, or None when unbound."""

    try:
        return get_filled_type(model, super_model_type, 0)
    except TypeError:
        return None


resolve_class_generic_type = cache_per_class(filled_generic_type)


def resolve_generic_type(model: object, super_model_type: type[object]) -> type | None:
    """Resolve the concrete generic type parameter of a class, a parametrized alias or an instance."""

    if isinstance(model, type):
        return resolve_class_generic_type(model, super_model_type)

    alias: object | None = model if get_origin(model) is not None else getattr(model, "__orig_class__", None)

    if alias is None:
        return resolve_class_generic_type(type(model), super_model_type)

    return filled_generic_type(alias, super_model_type)
