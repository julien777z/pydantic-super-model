import sys

pytest_plugins = ["tests.fixtures.annotation_matches", "tests.fixtures.model_kinds"]

collect_ignore: list[str] = []

if sys.version_info < (3, 12):
    collect_ignore += [
        "lib/test_bound_annotation_type_statements.py",
        "lib/test_annotation_lookup_type_parameters.py",
    ]

if sys.version_info < (3, 14):
    collect_ignore += ["lib/test_annotation_lookup_deferred_annotations.py"]
