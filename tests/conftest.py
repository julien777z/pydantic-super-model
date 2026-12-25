import sys

pytest_plugins = ["tests.fixtures.annotation_matches", "tests.fixtures.model_kinds"]

collect_ignore: list[str] = []

if sys.version_info < (3, 12):
    collect_ignore += [
        "unit/models/test_bound_annotation_type_statements.py",
        "unit/lib/test_annotation_lookup_type_parameters.py",
    ]

if sys.version_info < (3, 14):
    collect_ignore += ["unit/lib/test_annotation_lookup_deferred_annotations.py"]
