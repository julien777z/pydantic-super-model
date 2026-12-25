from __future__ import annotations

from collections.abc import Callable
from typing import Annotated

from annotated_types import MaxLen
from pydantic import BaseModel, Field, PrivateAttr

from pydantic_super_model import (
    AnnotatedFieldInfo,
    FieldNotImplemented,
    SuperModelMixin,
    SuperModelPydanticMixin,
    collect_annotated_fields,
)
from tests.models.metadata import PrimaryKey, PrimaryKeyAnnotation


def create_marked_local_reference_model() -> type[SuperModelPydanticMixin]:
    """Create a local-reference model that also has a field marked as not implemented."""

    class _LocalValue(BaseModel):
        """Model visible only inside this function."""

    class _MarkedLocalReferenceModel(SuperModelPydanticMixin):
        """Model referring to the function-local model, with a field marked as not implemented."""

        value: _LocalValue | None = None
        marked: Annotated[int, FieldNotImplemented] = 1

    return _MarkedLocalReferenceModel


def create_private_local_reference_model() -> type[SuperModelPydanticMixin]:
    """Create a local-reference model that also has a private attribute."""

    class _LocalValue(BaseModel):
        """Model visible only inside this function."""

    class _PrivateLocalReferenceModel(SuperModelPydanticMixin):
        """Model whose private attribute names the function-local model."""

        value: _LocalValue | None = None
        _note: _LocalValue | None = PrivateAttr(default=None)

    return _PrivateLocalReferenceModel


def create_marked_private_local_reference_model() -> type[SuperModelPydanticMixin]:
    """Create a model whose not-implemented private attribute names a function-local class."""

    class _LocalValue(BaseModel):
        """Model visible only inside this function."""

    class _MarkedPrivateLocalReferenceModel(SuperModelPydanticMixin):
        """Model whose not-implemented private attribute names the function-local model."""

        _legacy: Annotated[_LocalValue, FieldNotImplemented] = PrivateAttr(default_factory=_LocalValue)

    return _MarkedPrivateLocalReferenceModel


def create_local_primary_key_model() -> type[SuperModelPydanticMixin]:
    """Create a model with a primary key beside a field naming a function-local class."""

    class _LocalValue(BaseModel):
        """Model visible only inside this function."""

    class _LocalPrimaryKeyModel(SuperModelPydanticMixin):
        """Model whose lookups resolve a hint naming the function-local model."""

        user_id: PrimaryKey = 0
        value: _LocalValue | None = None

    return _LocalPrimaryKeyModel


def create_plain_local_primary_key_model() -> type[SuperModelMixin]:
    """Create a plain class with a primary key beside an attribute naming a function-local class."""

    class _LocalValue:
        """Class visible only inside this function."""

    class _PlainLocalPrimaryKeyModel(SuperModelMixin):
        """Plain class whose lookups resolve a hint naming the function-local class."""

        user_id: PrimaryKey = 0
        value: _LocalValue | None = None

    return _PlainLocalPrimaryKeyModel


def create_bare_local_primary_key_model() -> type[BaseModel]:
    """Create a Pydantic model without a mixin, beside a field naming a function-local class."""

    class _LocalValue(BaseModel):
        """Model visible only inside this function."""

    class _BareLocalPrimaryKeyModel(BaseModel):
        """Model without a mixin whose hint names the function-local model."""

        user_id: PrimaryKey = 0
        value: _LocalValue | None = None

    return _BareLocalPrimaryKeyModel


def collect_bare_local_primary_key_fields_after_return() -> dict[str, AnnotatedFieldInfo]:
    """Look up a Pydantic model without a mixin after the function defining its local class returned."""

    return collect_annotated_fields(create_bare_local_primary_key_model(), PrimaryKey)


def collect_plain_local_primary_key_fields() -> dict[str, AnnotatedFieldInfo]:
    """Look up a plain class without a mixin while the function defining its local class runs."""

    class _LocalValue:
        """Class visible only inside this function."""

    class _PlainBareLocalPrimaryKeyModel:
        """Plain class without a mixin whose hint names the function-local class."""

        user_id: PrimaryKey = 0
        value: _LocalValue | None = None

    return collect_annotated_fields(_PlainBareLocalPrimaryKeyModel, PrimaryKey)


def create_repeated_local_tree_models() -> list[type[SuperModelPydanticMixin]]:
    """Create a self-referencing model twice in one function, each definition naming itself."""

    models: list[type[SuperModelPydanticMixin]] = []

    for _ in range(2):

        class _LocalTreeNode(SuperModelPydanticMixin):
            """Model whose children are instances of itself."""

            user_id: PrimaryKey = 0
            children: list["_LocalTreeNode"] = []

        models.append(_LocalTreeNode)

    return models


def create_repeated_plain_local_tree_models() -> list[type[SuperModelMixin]]:
    """Create a self-referencing plain class twice in one function, each definition naming itself."""

    models: list[type[SuperModelMixin]] = []

    for _ in range(2):

        class _PlainLocalTreeNode(SuperModelMixin):
            """Plain class whose children are instances of itself."""

            user_id: PrimaryKey = 0
            children: list["_PlainLocalTreeNode"] = []

        models.append(_PlainLocalTreeNode)

    return models


def create_nested_local_reference_model() -> type[SuperModelMixin]:
    """Create a plain class in a nested function, naming a class local to the outer function."""

    class _OuterValue:
        """Class visible only inside the outer function."""

    def create_inner_model() -> type[SuperModelMixin]:
        """Create the class inside the nested function."""

        class _NestedReferenceModel(SuperModelMixin):
            """Plain class naming a class the enclosing function defines."""

            user_id: PrimaryKey = 0
            value: _OuterValue | None = None

        return _NestedReferenceModel

    return create_inner_model()


def create_shadowed_local_reference_model() -> tuple[type[SuperModelMixin], type[object]]:
    """Create a plain class naming a class both its functions define, with the nested function's one."""

    class _LocalValue:
        """Class the outer function defines."""

    def create_inner_model(outer_value: type[object]) -> tuple[type[SuperModelMixin], type[object]]:
        """Create the class beside the nested function's own definition."""

        class _LocalValue(outer_value):
            """Class the nested function defines under the same name."""

        class _ShadowedReferenceModel(SuperModelMixin):
            """Plain class naming the class defined twice."""

            value: _LocalValue

        return _ShadowedReferenceModel, _LocalValue

    return create_inner_model(_LocalValue)


def call_beside_same_name(
    create_model: Callable[[], type[SuperModelMixin]],
) -> tuple[type[SuperModelMixin], type[object]]:
    """Create a class from a function whose own local class shares the name the annotation uses."""

    class _LocalValue:
        """Class of the calling function, which does not enclose the created class."""

    return create_model(), _LocalValue


def create_model_through_unrelated_caller() -> tuple[type[SuperModelMixin], type[object]]:
    """Create a plain class through an unrelated function, with the enclosing function's class it names."""

    class _LocalValue:
        """Class the enclosing function defines."""

    def create_inner_model() -> type[SuperModelMixin]:
        """Create the class inside the nested function."""

        class _CalledElsewhereModel(SuperModelMixin):
            """Plain class naming the enclosing function's class."""

            value: _LocalValue

        return _CalledElsewhereModel

    model, _ = call_beside_same_name(create_inner_model)

    return model, _LocalValue


def create_rebuilt_later_reference_model() -> type[SuperModelPydanticMixin]:
    """Create a model naming a later function-local class, rebuilt once that class exists."""

    class _EarlyReferenceModel(SuperModelPydanticMixin):
        """Model whose field and private attribute name a class the function defines later."""

        user_id: PrimaryKey = 0
        value: _LaterValue | None = None
        _note: _LaterValue | None = PrivateAttr(default=None)

    class _LaterValue(BaseModel):
        """Model the function defines after the model naming it."""

    _EarlyReferenceModel.model_rebuild()

    return _EarlyReferenceModel


def create_model_completed_by_lookup() -> type[SuperModelPydanticMixin]:
    """Create a model naming a later function-local class, completed by a metadata lookup."""

    class _EarlyReferenceModel(SuperModelPydanticMixin):
        """Model whose field names a class the function defines later."""

        user_id: PrimaryKey = 0
        value: _LaterValue | None = None

    class _LaterValue(BaseModel):
        """Model the function defines after the model naming it."""

    _EarlyReferenceModel.field_names_with_metadata(PrimaryKeyAnnotation)

    return _EarlyReferenceModel


def create_nested_local_reference_pydantic_model() -> type[SuperModelPydanticMixin]:
    """Create a model in a nested function, naming a class local to the outer function."""

    class _OuterValue(BaseModel):
        """Model visible only inside the outer function."""

    def create_inner_model() -> type[SuperModelPydanticMixin]:
        """Create the model inside the nested function."""

        class _NestedReferenceModel(SuperModelPydanticMixin):
            """Model naming a model the enclosing function defines."""

            user_id: PrimaryKey = 0
            value: _OuterValue | None = None

        return _NestedReferenceModel

    return create_inner_model()


def create_model_after_enclosing_function_returned() -> type[SuperModelMixin]:
    """Create a plain class in a nested function after the function enclosing it has returned."""

    def create_enclosing_factory() -> Callable[[], type[SuperModelMixin]]:
        """Return a factory using this function's local class, then return before it runs."""

        class _OuterValue:
            """Class visible only inside the enclosing function."""

        def create_inner_model() -> type[SuperModelMixin]:
            """Create the class once the enclosing function has returned."""

            class _ReturnedEnclosingReferenceModel(SuperModelMixin):
                """Plain class whose body uses the enclosing function's class, keeping it reachable."""

                user_id: PrimaryKey = 0
                value: _OuterValue | None = None
                value_type = _OuterValue

            return _ReturnedEnclosingReferenceModel

        return create_inner_model

    return create_enclosing_factory()()


def create_model_rebuilt_by_enclosing_function() -> type[SuperModelPydanticMixin]:
    """Create a model in a nested function, rebuilt by the enclosing one after the nested one returned."""

    def create_inner_model() -> type[SuperModelPydanticMixin]:
        """Create the model beside a class only this function holds."""

        class _InnerValue(BaseModel):
            """Model visible only inside the nested function."""

        class _RebuiltOutsideModel(SuperModelPydanticMixin):
            """Model naming a class of each function."""

            user_id: PrimaryKey = 0
            inner: _InnerValue | None = None
            outer: _OuterValue | None = None

        return _RebuiltOutsideModel

    model = create_inner_model()

    class _OuterValue(BaseModel):
        """Model the enclosing function defines after the nested function returned."""

    model.model_rebuild()

    return model


def create_model_rebuilt_by_outermost_function() -> type[SuperModelPydanticMixin]:
    """Create a model two functions deep, rebuilt by the outermost one after both returned."""

    def create_middle_model() -> type[SuperModelPydanticMixin]:
        """Create the model through a nested function, naming a class only this function holds."""

        class _MiddleValue(BaseModel):
            """Model visible only inside the middle function."""

        def create_inner_model() -> type[SuperModelPydanticMixin]:
            """Create the model inside the innermost function."""

            class _DeeplyNestedModel(SuperModelPydanticMixin):
                """Model naming a class of the middle and of the outermost function."""

                user_id: PrimaryKey = 0
                middle: _MiddleValue | None = None
                outer: _OuterValue | None = None

            return _DeeplyNestedModel

        return create_inner_model()

    model = create_middle_model()

    class _OuterValue(BaseModel):
        """Model the outermost function defines after the others returned."""

    model.model_rebuild()

    return model


def collect_bare_constraints_after_rebuild() -> dict[str, AnnotatedFieldInfo]:
    """Look up a constraint on a model without a mixin, looked up before and after its rebuild."""

    class _OuterValue(BaseModel):
        """Model the model's own function does not hold."""

    def create_inner_model() -> type[BaseModel]:
        """Create the model inside a nested function."""

        class _BareConstrainedModel(BaseModel):
            """Model without a mixin whose constraint wraps the enclosing function's model."""

            values: Annotated[list[_OuterValue], Field(max_length=3)] = []

        return _BareConstrainedModel

    model = create_inner_model()

    collect_annotated_fields(model, PrimaryKey)

    model.model_rebuild()

    return collect_annotated_fields(model, MaxLen)
