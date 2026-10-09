"""Tests for app.services.static_analysis.

Section 23 explicitly calls for malformed-file and empty-file handling —
those get their own tests here, not just the happy path.
"""
from app.services.static_analysis import analyze_file

WELL_FORMED = '''\
"""Module docstring."""
import os
import json
from collections import OrderedDict

# a leading comment
TODO_MARKER = 1  # TODO: replace with a real value


class Greeter:
    def greet(self, name):
        if name:
            for i in range(3):
                print(f"hello {name}")
        return None


def add(a, b):
    return a + b
'''

MALFORMED = "def broken(:\n    pass\n"


def test_well_formed_file_has_expected_shape():
    metrics = analyze_file("greeter.py", WELL_FORMED)

    assert metrics.parse_error is None
    assert metrics.num_classes == 1
    assert metrics.num_functions == 2  # Greeter.greet + add
    assert metrics.num_imports == 3
    assert metrics.todo_count == 1
    assert metrics.max_nesting_depth == 2  # if -> for, inside greet
    assert metrics.loc > 0
    assert metrics.blank_loc >= 1


def test_empty_file_returns_zeroed_metrics_without_crashing():
    metrics = analyze_file("empty.py", "")

    assert metrics.parse_error is None
    assert metrics.num_functions == 0
    assert metrics.num_classes == 0
    assert metrics.loc == 0
    assert metrics.max_function_length == 0


def test_malformed_file_reports_parse_error_without_crashing():
    metrics = analyze_file("broken.py", MALFORMED)

    assert metrics.parse_error is not None
    assert "SyntaxError" in metrics.parse_error
    assert metrics.num_functions == 0
    assert metrics.loc == 2


def test_num_dependencies_deduplicates_multi_imports():
    code = "import os\nimport os.path\nfrom os import getcwd\nimport sys\n"
    metrics = analyze_file("imports.py", code)

    assert metrics.num_imports == 4       # 4 import statements
    assert metrics.num_dependencies == 2  # unique top-level modules: os, sys


def test_deeply_nested_control_flow_is_measured():
    code = (
        "def f():\n"
        "    if True:\n"
        "        for i in range(1):\n"
        "            while True:\n"
        "                try:\n"
        "                    pass\n"
        "                except ValueError:\n"
        "                    pass\n"
        "                break\n"
    )
    metrics = analyze_file("nested.py", code)
    assert metrics.max_nesting_depth == 4  # if -> for -> while -> try
