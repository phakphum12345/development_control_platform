#!/usr/bin/env python3
"""Read-only AST inventory for the DCP-CEEP WP-00C test audit.

The report describes source declarations only. It does not claim that a test
was collected, selected by a workflow, executed, or passed. Runtime evidence
must be recorded separately against an exact commit SHA and workflow job.
"""
from __future__ import annotations

import argparse
import ast
import json
from pathlib import Path
from typing import Any


LIFECYCLE_METHODS = {
    "setUpModule",
    "tearDownModule",
    "setUp",
    "tearDown",
    "setUpClass",
    "tearDownClass",
    "asyncSetUp",
    "asyncTearDown",
    "addCleanup",
    "addClassCleanup",
    "enterContext",
    "enterClassContext",
}
SKIP_DECORATORS = {"skip", "skipIf", "skipUnless", "skipif", "xfail"}
SUBPROCESS_CALLS = {
    "subprocess.run",
    "subprocess.Popen",
    "subprocess.call",
    "subprocess.check_call",
    "subprocess.check_output",
    "asyncio.create_subprocess_exec",
    "asyncio.create_subprocess_shell",
    "multiprocessing.Process",
}


def _call_name(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        prefix = _call_name(node.value)
        return f"{prefix}.{node.attr}" if prefix else node.attr
    return ""


def _decorator_name(node: ast.AST) -> str:
    target = node.func if isinstance(node, ast.Call) else node
    return _call_name(target)


class _ModuleInventory(ast.NodeVisitor):
    def __init__(self) -> None:
        self.class_stack: list[str] = []
        self.tests: list[dict[str, Any]] = []
        self.lifecycle_hooks: list[dict[str, Any]] = []
        self.skip_decorators: list[dict[str, Any]] = []
        self.runtime_skips: list[dict[str, Any]] = []
        self.subprocess_calls: list[dict[str, Any]] = []
        self.pytest_fixtures: list[dict[str, Any]] = []
        self.parametrize_decorators: list[dict[str, Any]] = []
        self.classes: list[dict[str, Any]] = []
        self.class_methods: list[dict[str, str]] = []
        self.module_aliases: dict[str, str] = {}
        self.base_aliases: dict[str, str] = {}
        self.has_load_tests_hook = False

    def visit_Import(self, node: ast.Import) -> None:
        for item in node.names:
            if item.name == "unittest":
                self.module_aliases[item.asname or "unittest"] = "unittest"

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        if node.module in {"unittest", "unittest.case"}:
            for item in node.names:
                if item.name in {"TestCase", "IsolatedAsyncioTestCase"}:
                    self.base_aliases[item.asname or item.name] = (
                        f"unittest.{item.name}"
                    )

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        qualified = ".".join([*self.class_stack, node.name])
        self.classes.append({
            "name": qualified,
            "simple_name": node.name,
            "module_level": not self.class_stack,
            "bases": [_call_name(base) for base in node.bases],
            "line": node.lineno,
        })
        for decorator in node.decorator_list:
            name = _decorator_name(decorator)
            if name.rsplit(".", 1)[-1] in SKIP_DECORATORS:
                self.skip_decorators.append({
                    "function": qualified,
                    "decorator": name,
                    "line": getattr(decorator, "lineno", node.lineno),
                })
        self.class_stack.append(node.name)
        for child in node.body:
            self.visit(child)
        self.class_stack.pop()

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._record_function(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._record_function(node)

    def _record_function(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        qualified = ".".join([*self.class_stack, node.name])
        if not self.class_stack and node.name == "load_tests":
            self.has_load_tests_hook = True
        decorators = [_decorator_name(item) for item in node.decorator_list]
        if self.class_stack:
            self.class_methods.append({
                "class": self.class_stack[-1] if len(self.class_stack) == 1 else "",
                "method": node.name,
            })
        if node.name.startswith("test_"):
            self.tests.append({
                "name": qualified,
                "line": node.lineno,
                "async": isinstance(node, ast.AsyncFunctionDef),
                "skip_decorators": [
                    name for name in decorators
                    if name.rsplit(".", 1)[-1] in SKIP_DECORATORS
                ],
            })
        if node.name in LIFECYCLE_METHODS:
            self.lifecycle_hooks.append({"name": qualified, "line": node.lineno})
        for decorator in node.decorator_list:
            name = _decorator_name(decorator)
            if name.rsplit(".", 1)[-1] in SKIP_DECORATORS:
                self.skip_decorators.append({
                    "function": qualified,
                    "decorator": name,
                    "line": getattr(decorator, "lineno", node.lineno),
                })
            if name in {"pytest.fixture", "fixture"}:
                self.pytest_fixtures.append({"function": qualified, "line": node.lineno})
            if name == "pytest.mark.parametrize":
                self.parametrize_decorators.append({"function": qualified, "line": node.lineno})
        for child in ast.walk(node):
            if isinstance(child, ast.Call):
                name = _call_name(child.func)
                if name in {"self.skipTest", "pytest.skip"}:
                    self.runtime_skips.append({
                        "function": qualified,
                        "call": name,
                        "line": child.lineno,
                    })
                if name in SUBPROCESS_CALLS:
                    self.subprocess_calls.append({
                        "function": qualified,
                        "call": name,
                        "line": child.lineno,
                    })





def _unittest_discovery_inventory(visitor: _ModuleInventory) -> dict[str, Any]:
    """Statically estimate unittest discovery through the local class MRO.

    unittest discovers callable test_* attributes visible on each TestCase
    subclass. Such methods can be inherited from ordinary mixins as well as
    TestCase subclasses. Local C3 MRO resolution models that behavior; external
    bases and dynamic/class-level attribute assignment remain explicit limits.
    """
    classes = {
        item["simple_name"]: item
        for item in visitor.classes
        if item["module_level"]
    }
    methods_by_class: dict[str, list[str]] = {name: [] for name in classes}
    for item in visitor.class_methods:
        owner = item["class"]
        if owner in methods_by_class:
            methods_by_class[owner].append(item["method"])

    direct_test_bases = {
        "TestCase",
        "unittest.TestCase",
        "unittest.case.TestCase",
        "IsolatedAsyncioTestCase",
        "unittest.IsolatedAsyncioTestCase",
    }

    def normalize_base(base: str) -> str:
        if base in visitor.base_aliases:
            return visitor.base_aliases[base]
        first, separator, rest = base.partition(".")
        if separator and first in visitor.module_aliases:
            return visitor.module_aliases[first] + "." + rest
        return base

    normalized_bases = {
        name: [normalize_base(base) for base in item["bases"]]
        for name, item in classes.items()
    }
    mro_cache: dict[str, list[str]] = {}
    unresolved_external: set[str] = set()
    unresolved_test_case: set[str] = set()

    def class_mro(name: str, active: set[str] | None = None) -> list[str]:
        if name in mro_cache:
            return list(mro_cache[name])
        active = set() if active is None else active
        if name in active:
            return [name]
        active.add(name)
        bases = normalized_bases.get(name, [])
        sequences: list[list[str]] = []
        for base in bases:
            simple = base.rsplit(".", 1)[-1]
            if simple in classes:
                sequences.append(class_mro(simple, active))
            else:
                sequences.append([base])
                if base not in direct_test_bases:
                    unresolved_external.add(f"{name}:{base}")
                if base not in direct_test_bases and (
                    simple.endswith("TestCase") or "Test" in simple
                ):
                    unresolved_test_case.add(f"{name}:{base}")
        sequences.append(list(bases))
        merged: list[str] = []
        while any(sequences):
            sequences = [sequence for sequence in sequences if sequence]
            candidate = None
            for sequence in sequences:
                head = sequence[0]
                if not any(head in other[1:] for other in sequences):
                    candidate = head
                    break
            if candidate is None:
                unresolved_external.add(f"{name}:inconsistent-mro")
                break
            merged.append(candidate)
            for sequence in sequences:
                if sequence and sequence[0] == candidate:
                    sequence.pop(0)
        active.remove(name)
        result = [name, *merged]
        mro_cache[name] = result
        return list(result)

    def is_test_case(name: str) -> bool:
        return any(base in direct_test_bases for base in class_mro(name)[1:])

    def effective_test_methods(name: str) -> set[str]:
        resolved: set[str] = set()
        for owner in class_mro(name):
            if owner not in methods_by_class:
                continue
            # First definition in the Python MRO wins. Duplicate definitions
            # within one class are collapsed to the final class-body binding.
            for method in methods_by_class[owner]:
                if method.startswith("test_"):
                    resolved.add(method)
        return resolved

    test_case_names = sorted(name for name in classes if is_test_case(name))
    test_method_counts: dict[tuple[str, str], int] = {}
    for item in visitor.tests:
        if "." not in item["name"]:
            continue
        owner, method = item["name"].rsplit(".", 1)
        if owner in test_case_names:
            key = (owner, method)
            test_method_counts[key] = test_method_counts.get(key, 0) + 1
    duplicate_test_definitions = [
        {"class": owner, "method": method, "definition_count": count}
        for (owner, method), count in sorted(test_method_counts.items())
        if count > 1
    ]
    unittest_test_method_definition_count = sum(test_method_counts.values())
    unittest_duplicate_test_definition_count = sum(
        count - 1 for count in test_method_counts.values() if count > 1
    )

    class_records = []
    inherited_total = 0
    overridden_total = 0
    discovery_total = 0
    for name in test_case_names:
        own = {
            method
            for (owner, method) in test_method_counts
            if owner == name
        }
        parent_methods: set[str] = set()
        for ancestor in class_mro(name)[1:]:
            if ancestor in methods_by_class:
                parent_methods.update(
                    method for method in methods_by_class[ancestor]
                    if method.startswith("test_")
                )
        inherited = parent_methods - own
        overridden = parent_methods & own
        all_methods = effective_test_methods(name)
        inherited_total += len(inherited)
        overridden_total += len(overridden)
        discovery_total += len(all_methods)
        class_records.append({
            "class": name,
            "bases": classes[name]["bases"],
            "mro": class_mro(name),
            "line": classes[name]["line"],
            "own_test_methods": sorted(own),
            "inherited_test_methods": sorted(inherited),
            "overridden_test_methods": sorted(overridden),
            "unittest_discovery_method_count": len(all_methods),
        })

    return {
        "unittest_test_case_class_count": len(test_case_names),
        "unittest_test_method_definition_count": unittest_test_method_definition_count,
        "unittest_duplicate_test_definition_count": unittest_duplicate_test_definition_count,
        "unittest_duplicate_test_definitions": duplicate_test_definitions,
        "unittest_discovery_test_count": discovery_total,
        "inherited_test_method_count": inherited_total,
        "overridden_test_method_count": overridden_total,
        "unresolved_test_case_bases": sorted(unresolved_test_case),
        "unresolved_external_bases": sorted(unresolved_external),
        "unittest_test_classes": class_records,
        "has_load_tests_hook": visitor.has_load_tests_hook,
        "estimate_kind": "static_local_c3_mro",
        "estimate_limit": (
            "Static estimate resolves local C3 inheritance, including callable "
            "test_* methods inherited from ordinary local mixins. External base "
            "implementations, dynamic load_tests hooks, metaclass generation and "
            "class-level/dynamic attribute assignment may change actual collection."
        ),
    }


def inventory_repository(root: Path) -> dict[str, Any]:
    """Inventory tests/test_*.py without importing or executing repository code."""
    root = root.resolve()
    tests_root = root / "tests"
    if not tests_root.is_dir():
        raise ValueError(f"tests directory does not exist: {tests_root}")

    modules: list[dict[str, Any]] = []
    for path in sorted(tests_root.rglob("test_*.py")):
        if not path.is_file():
            continue
        relative = path.relative_to(root).as_posix()
        try:
            source = path.read_text(encoding="utf-8-sig")
            tree = ast.parse(source, filename=relative)
        except (OSError, UnicodeError, SyntaxError) as exc:
            modules.append({
                "path": relative,
                "parse_error": f"{type(exc).__name__}: {exc}",
                "test_count": 0,
            })
            continue

        visitor = _ModuleInventory()
        visitor.visit(tree)
        unittest_inventory = _unittest_discovery_inventory(visitor)
        modules.append({
            "path": relative,
            "class_count": sum(isinstance(node, ast.ClassDef) for node in ast.walk(tree)),
            "test_count": len(visitor.tests),
            "tests": sorted(visitor.tests, key=lambda item: (item["line"], item["name"])),
            "lifecycle_hooks": sorted(visitor.lifecycle_hooks, key=lambda item: (item["line"], item["name"])),
            "skip_decorators": sorted(visitor.skip_decorators, key=lambda item: (item["line"], item["function"])),
            "runtime_skips": sorted(visitor.runtime_skips, key=lambda item: (item["line"], item["function"])),
            "pytest_fixtures": sorted(visitor.pytest_fixtures, key=lambda item: (item["line"], item["function"])),
            "parametrize_decorators": sorted(visitor.parametrize_decorators, key=lambda item: (item["line"], item["function"])),
            "subprocess_calls": sorted(visitor.subprocess_calls, key=lambda item: (item["line"], item["function"])),
            **unittest_inventory,
        })

    valid_modules = [item for item in modules if "parse_error" not in item]
    return {
        "schema_version": 1,
        "inventory_kind": "source_declarations_only",
        "repository_root": ".",
        "module_count": len(modules),
        "parse_error_count": len(modules) - len(valid_modules),
        "test_definition_count": sum(item["test_count"] for item in valid_modules),
        "lifecycle_hook_count": sum(len(item["lifecycle_hooks"]) for item in valid_modules),
        "skip_decorator_count": sum(len(item["skip_decorators"]) for item in valid_modules),
        "runtime_skip_call_count": sum(len(item["runtime_skips"]) for item in valid_modules),
        "pytest_fixture_count": sum(len(item["pytest_fixtures"]) for item in valid_modules),
        "parametrize_decorator_count": sum(len(item["parametrize_decorators"]) for item in valid_modules),
        "subprocess_call_count": sum(len(item["subprocess_calls"]) for item in valid_modules),
        "unittest_test_case_class_count": sum(item["unittest_test_case_class_count"] for item in valid_modules),
        "unittest_test_method_definition_count": sum(item["unittest_test_method_definition_count"] for item in valid_modules),
        "unittest_duplicate_test_definition_count": sum(item["unittest_duplicate_test_definition_count"] for item in valid_modules),
        "unittest_duplicate_test_definitions": [
            {"path": item["path"], **duplicate}
            for item in valid_modules
            for duplicate in item["unittest_duplicate_test_definitions"]
        ],
        "unittest_discovery_test_count": sum(item["unittest_discovery_test_count"] for item in valid_modules),
        "inherited_test_method_count": sum(item["inherited_test_method_count"] for item in valid_modules),
        "overridden_test_method_count": sum(item["overridden_test_method_count"] for item in valid_modules),
        "unresolved_test_case_base_count": sum(len(item["unresolved_test_case_bases"]) for item in valid_modules),
        "unresolved_external_base_count": sum(len(item["unresolved_external_bases"]) for item in valid_modules),
        "unresolved_test_case_base_examples": [
            {"path": item["path"], "base": base}
            for item in valid_modules
            for base in item["unresolved_test_case_bases"]
        ][:30],
        "unresolved_external_base_examples": [
            {"path": item["path"], "base": base}
            for item in valid_modules
            for base in item["unresolved_external_bases"]
        ][:30],
        "test_count_reconciliation": {
            "unittest_test_method_definitions": sum(item["unittest_test_method_definition_count"] for item in valid_modules),
            "duplicate_definitions_collapsed": sum(item["unittest_duplicate_test_definition_count"] for item in valid_modules),
            "inherited_methods_added": sum(item["inherited_test_method_count"] for item in valid_modules),
            "static_unittest_discovery_count": sum(item["unittest_discovery_test_count"] for item in valid_modules),
            "arithmetic_reconciles": (
                sum(item["unittest_test_method_definition_count"] for item in valid_modules)
                - sum(item["unittest_duplicate_test_definition_count"] for item in valid_modules)
                + sum(item["inherited_test_method_count"] for item in valid_modules)
                == sum(item["unittest_discovery_test_count"] for item in valid_modules)
            ),
        },
        "modules": modules,
        "evidence_limit": (
            "AST declarations and static local-inheritance estimates do not establish actual "
            "test-runner collection, workflow selection, execution, pass/fail, or target-host acceptance."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parents[1],
        help="Repository root (defaults to the parent of scripts/).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="Optional JSON output path. Without this option, no files are written.",
    )
    args = parser.parse_args()
    report = inventory_repository(args.root)
    encoded = json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if args.output is None:
        print(encoded, end="")
    else:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(encoded, encoding="utf-8")
    return 1 if report["parse_error_count"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
