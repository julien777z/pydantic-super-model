import sys

pytest_plugins = ["tests.fixtures.model_kinds"]

collect_ignore_glob: list[str] = (
    [] if sys.version_info >= (3, 12) else ["lib/test_bound_annotation_type_statements.py"]
)
