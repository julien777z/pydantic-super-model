from weakref import WeakKeyDictionary

from generics import get_filled_type

# Weakly keyed so a cached class, including one created at run time, is still freed when unused.
RESOLVED_CLASS_TYPES: WeakKeyDictionary[type[object], dict[type[object], type | None]] = WeakKeyDictionary()


def filled_generic_type(model: object, super_model_type: type[object]) -> type | None:
    """Return the concrete type bound to the base's first type parameter, or None when unbound."""

    try:
        return get_filled_type(model, super_model_type, 0)
    except TypeError:
        return None


def resolve_class_generic_type(model_type: type[object], super_model_type: type[object]) -> type | None:
    """Resolve a class's concrete generic type parameter once per class and requested base."""

    resolved_types = RESOLVED_CLASS_TYPES.setdefault(model_type, {})

    if super_model_type not in resolved_types:
        resolved_types[super_model_type] = filled_generic_type(model_type, super_model_type)

    return resolved_types[super_model_type]


def resolve_generic_type(model: object, super_model_type: type[object]) -> type | None:
    """Resolve the concrete generic type parameter of a model class or instance."""

    if isinstance(model, type):
        return resolve_class_generic_type(model, super_model_type)

    orig_class: object | None = getattr(model, "__orig_class__", None)

    if orig_class is None:
        return resolve_class_generic_type(type(model), super_model_type)

    return filled_generic_type(orig_class, super_model_type)
