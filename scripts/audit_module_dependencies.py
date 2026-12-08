#!/usr/bin/env python3
"""Build a read-only AST graph of local Python module imports.

The report does not import or execute project code. Imports outside the selected module scope are listed
separately; unresolved local/package semantics remain explicit rather than
being guessed from runtime behavior.
"""
from __future__ import annotations

import argparse
import ast
import json
import os
import stat
from collections import defaultdict
from pathlib import Path
from typing import Any


def _module_name(relative: Path) -> str:
    parts = list(relative.with_suffix("").parts)
    if parts and parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def _call_name(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        prefix = _call_name(node.value)
        return f"{prefix}.{node.attr}" if prefix else node.attr
    return ""


def _resolve_relative(current: str, is_package: bool, level: int, module: str | None) -> str:
    package = current if is_package else current.rpartition(".")[0]
    parts = package.split(".") if package else []
    ascend = max(level - 1, 0)
    if ascend > len(parts):
        return ""
    if ascend:
        parts = parts[:-ascend]
    if module:
        parts.extend(part for part in module.split(".") if part)
    return ".".join(parts)


def _local_targets(base: str, aliases: list[str], modules: set[str]) -> list[str]:
    targets: list[str] = []
    if base in modules:
        targets.append(base)
    for name in aliases:
        if name == "*":
            continue
        candidate = f"{base}.{name}" if base else name
        if candidate in modules:
            targets.append(candidate)
    return sorted(set(targets))


def _scan_file(path: Path, root: Path, module: str, modules: set[str]) -> dict[str, Any]:
    relative = path.relative_to(root).as_posix()
    try:
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=relative)
    except (OSError, UnicodeError, SyntaxError) as exc:
        return {
            "path": relative,
            "module": module,
            "parse_error": f"{type(exc).__name__}: {exc}",
            "local_imports": [],
            "unmapped_imports": [],
            "dynamic_imports": [],
        }

    is_package = path.name == "__init__.py"
    local: set[tuple[str, int, str]] = set()
    unmapped: set[tuple[str, int]] = set()
    dynamic: set[tuple[str, int]] = set()

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name in modules:
                    local.add((alias.name, node.lineno, "import"))
                else:
                    unmapped.add((alias.name, node.lineno))
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base = _resolve_relative(module, is_package, node.level, node.module)
            else:
                base = node.module or ""
            aliases = [alias.name for alias in node.names]
            targets = _local_targets(base, aliases, modules)
            if targets:
                for target in targets:
                    local.add((target, node.lineno, "from"))
            elif base:
                unmapped.add((base, node.lineno))
        elif isinstance(node, ast.Call):
            name = _call_name(node.func)
            if name in {"__import__", "importlib.import_module", "importlib.util.find_spec"}:
                dynamic.add((name, node.lineno))

    return {
        "path": relative,
        "module": module,
        "parse_error": None,
        "local_imports": [
            {"target": target, "line": line, "kind": kind}
            for target, line, kind in sorted(local)
        ],
        "unmapped_imports": [
            {"module": name, "line": line}
            for name, line in sorted(unmapped)
        ],
        "dynamic_imports": [
            {"call": name, "line": line}
            for name, line in sorted(dynamic)
        ],
    }


def build_inventory(root: str | Path, include: tuple[str, ...] = ("tools", "scripts")) -> dict[str, Any]:
    requested_root = Path(root).expanduser()
    if requested_root.is_symlink():
        raise ValueError("root must not be a symbolic link")
    base = requested_root.resolve(strict=True)
    if not base.is_dir():
        raise ValueError("root must be an existing real directory")

    paths: list[Path] = []
    for relative_dir in include:
        include_path = Path(relative_dir)
        if include_path.is_absolute() or ".." in include_path.parts:
            raise ValueError(f"include path must stay inside the root: {relative_dir}")
        start = base / include_path
        if start.is_symlink():
            raise ValueError(f"include path must be a real directory: {relative_dir}")
        if not start.exists():
            continue
        if not start.is_dir():
            raise ValueError(f"include path must be a real directory: {relative_dir}")
        for current, dirs, files in os.walk(start, followlinks=False):
            current_path = Path(current)
            dirs[:] = sorted(
                name for name in dirs
                if not (current_path / name).is_symlink()
                and name not in {".git", "__pycache__", ".venv", "venv"}
            )
            for filename in sorted(files):
                path = current_path / filename
                if filename.endswith(".py") and stat.S_ISREG(path.lstat().st_mode):
                    paths.append(path)

    paths = sorted(set(paths))
    module_paths: dict[str, list[str]] = defaultdict(list)
    for path in paths:
        module = _module_name(path.relative_to(base))
        if module:
            module_paths[module].append(path.relative_to(base).as_posix())
    modules = set(module_paths)
    # Parent directories are importable namespace packages even without __init__.py.
    for path in paths:
        parent_parts = path.relative_to(base).parts[:-1]
        for index in range(1, len(parent_parts) + 1):
            modules.add(".".join(parent_parts[:index]))

    records = [
        _scan_file(path, base, _module_name(path.relative_to(base)), modules)
        for path in paths
    ]
    parse_errors = [r for r in records if r["parse_error"]]
    collisions = [
        {"module": name, "paths": sorted(values)}
        for name, values in sorted(module_paths.items()) if len(values) > 1
    ]
    local_edge_count = sum(len(r["local_imports"]) for r in records)
    unmapped_names = sorted({
        item["module"] for record in records for item in record["unmapped_imports"]
    })
    dynamic_count = sum(len(r["dynamic_imports"]) for r in records)

    return {
        "schema_version": 1,
        "inventory_kind": "static_python_import_graph",
        "evidence_limit": (
            "AST imports do not establish runtime loading, entrypoint reachability, "
            "dependency availability, test coverage or workflow execution."
        ),
        "root": ".",
        "include": list(include),
        "module_count": len(modules),
        "file_count": len(records),
        "parse_error_count": len(parse_errors),
        "module_name_collision_count": len(collisions),
        "local_import_edge_count": local_edge_count,
        "unmapped_import_name_count": len(unmapped_names),
        "dynamic_import_call_count": dynamic_count,
        "module_name_collisions": collisions,
        "unmapped_import_names": unmapped_names,
        "modules": records,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".")
    parser.add_argument("--include", nargs="+", default=["tools", "scripts"])
    parser.add_argument("--output", default="-")
    args = parser.parse_args()
    try:
        report = build_inventory(args.root, tuple(args.include))
    except (OSError, ValueError) as exc:
        print(f"module inventory failed: {exc}")
        return 1
    rendered = json.dumps(report, indent=2, sort_keys=True)
    if args.output == "-":
        print(rendered)
    else:
        target = Path(args.output)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(rendered + "\n", encoding="utf-8")
    return 1 if report["parse_error_count"] or report["module_name_collision_count"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
