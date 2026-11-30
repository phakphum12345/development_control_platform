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

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        qualified = ".".join([*self.class_stack, node.name])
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
        decorators = [_decorator_name(item) for item in node.decorator_list]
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
        "modules": modules,
        "evidence_limit": (
            "AST declarations do not establish test-runner collection, workflow selection, "
            "execution, pass/fail, or target-host acceptance."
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
