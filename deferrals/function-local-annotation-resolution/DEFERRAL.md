# Annotation lookups on function-local models under postponed annotations

Record key: `function-local-annotation-resolution`

## Problem

A model defined inside a function under `from __future__ import annotations` whose hints name a
class only that function holds:

- constructs when only its fields name the local class;
- raises `NameError` from every annotation lookup (`get_annotated_fields`,
  `get_annotated_field_value`, `get_annotated_declarations`, `collect_annotated_fields`), which
  resolve the class's type hints with `typing.get_type_hints` in
  `pydantic_super_model/lib/annotation_lookup.py` (`declared_type_hints`);
- raises `NameError` on construction when a private attribute names the local class
  (`_note: LocalValue | None = PrivateAttr(None)`), because validation resolves the private
  attributes' own annotations (`private_attribute_declarations`).

`get_type_hints` searches the module globals and the class namespace, never the defining
function's locals. Both failures already happened in 2.2.2; the pull request that records this
made the fields-only case construct and left the other two unchanged.

## Why it is open

The acceptance gate's triage verdict was **defer**: no public route reaches the namespace the
class was defined in.

- Pydantic captures it as `__pydantic_parent_namespace__`, but wraps its values in the private
  `_PydanticWeakRef`; only the private `pydantic._internal._model_construction.unpack_lenient_weakvaluedict`
  unwraps them, and the dependency (`pydantic>=2.13.5`) has no upper bound. Passing it to
  `get_type_hints` as-is raises `TypeError` on `LocalValue | None`.
- Rebuilding hints from Pydantic's resolved fields as `Annotated[field.annotation, *field.metadata]`
  breaks lookups by an `Annotated` alias when `Field(...)` adds constraints
  (`test_alias_with_field_constraints`).
- Pydantic never resolves private attributes' annotations.

## Resolution criteria

Resolved when, for a model defined in a function under `from __future__ import annotations`
whose hints name a function-local class, annotation lookups return the same matches they return
for the same model at module level, and validation of a private attribute naming the local class
both accepts it and still rejects one marked `FieldNotImplemented`, with tests covering both, while
alias lookups with `Field(...)` constraints keep matching.

Reconsider when Pydantic exposes a public API for a model's resolution namespace or its resolved
declared hints.

## Pickup scope

`pydantic_super_model/lib/annotation_lookup.py` (`declared_type_hints`,
`private_attribute_declarations`), `pydantic_super_model/pydantic_mixin.py`
(`validate_not_implemented_fields`), `tests/models/local_scope.py`, `tests/test_pydantic_mixin.py`
and `tests/lib/test_annotation_lookup.py`.

## Supporting files

| File | What it shows |
|---|---|
| `tests/models/local_scope.py` | The function-local models the construction tests use |
| `tests/test_pydantic_mixin.py` | Construction of local models whose fields name the local class, one with a private attribute typed `int` |
