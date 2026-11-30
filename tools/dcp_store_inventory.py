"""Read-only inventory of configured DCP persistence paths.

This module never creates stores, opens databases read-write, or reads application
rows. It reports path metadata and SQLite schema metadata only.
"""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import stat
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Sequence


@dataclass(frozen=True)
class StoreTarget:
    name: str
    kind: str
    path: Path
    configured_by: str
    optional: bool = False


def discover_store_targets(environ: Mapping[str, str] | None = None) -> list[StoreTarget]:
    env = os.environ if environ is None else environ
    gateway_db = Path(env.get("DCP_GATEWAY_DATABASE", "dcp-gateway.sqlite3")).expanduser()
    targets = [
        StoreTarget("gateway_runner_store", "sqlite", gateway_db, "DCP_GATEWAY_DATABASE"),
        StoreTarget(
            "job_store", "sqlite",
            Path(env.get("DCP_GATEWAY_JOBS_DATABASE") or (str(gateway_db) + ".jobs")).expanduser(),
            "DCP_GATEWAY_JOBS_DATABASE or DCP_GATEWAY_DATABASE",
        ),
        StoreTarget(
            "runner_registry", "sqlite",
            Path(env.get("DCP_GATEWAY_RUNNERS_DATABASE") or (str(gateway_db) + ".runners")).expanduser(),
            "DCP_GATEWAY_RUNNERS_DATABASE or DCP_GATEWAY_DATABASE",
        ),
        StoreTarget(
            "terminal_template_store", "sqlite",
            Path(env.get("DCP_GATEWAY_TERMINAL_DATABASE") or (str(gateway_db) + ".terminal")).expanduser(),
            "DCP_GATEWAY_TERMINAL_DATABASE or DCP_GATEWAY_DATABASE",
        ),
        StoreTarget(
            "terminal_grant_store", "sqlite",
            Path(env.get("DCP_GATEWAY_TERMINAL_GRANTS_DATABASE") or (str(gateway_db) + ".terminal-grants")).expanduser(),
            "DCP_GATEWAY_TERMINAL_GRANTS_DATABASE or DCP_GATEWAY_DATABASE",
        ),
        StoreTarget(
            "infrastructure_gate_store", "sqlite",
            Path(env.get("DCP_GATEWAY_GATES_DATABASE") or (str(gateway_db) + ".gates")).expanduser(),
            "DCP_GATEWAY_GATES_DATABASE or DCP_GATEWAY_DATABASE",
        ),
        StoreTarget(
            "infrastructure_store", "sqlite",
            Path(env.get("DCP_GATEWAY_INFRA_DATABASE") or (str(gateway_db) + ".infra")).expanduser(),
            "DCP_GATEWAY_INFRA_DATABASE or DCP_GATEWAY_DATABASE",
        ),
        StoreTarget(
            "artifact_metadata", "sqlite",
            Path(env.get("DCP_GATEWAY_ARTIFACTS_ROOT") or os.path.abspath(str(gateway_db) + ".artifacts")).expanduser()
            / "metadata.sqlite3",
            "DCP_GATEWAY_ARTIFACTS_ROOT or DCP_GATEWAY_DATABASE",
        ),
    ]
    document_db = env.get("DCP_DOCUMENT_WORKFLOW_DATABASE", "").strip()
    if document_db:
        targets.append(StoreTarget(
            "document_workflow_store", "sqlite", Path(document_db).expanduser(),
            "DCP_DOCUMENT_WORKFLOW_DATABASE", optional=True,
        ))
    oidc_session_db = env.get("DCP_OIDC_SESSION_DB_PATH", "").strip()
    if oidc_session_db:
        targets.append(StoreTarget(
            "oidc_session_store", "sqlite", Path(oidc_session_db),
            "DCP_OIDC_SESSION_DB_PATH", optional=True,
        ))
    if document_db:
        document_journal = env.get("DCP_DOCUMENT_WORKFLOW_JOURNAL", "").strip() or (document_db + ".writer")
        targets.append(StoreTarget(
            "document_workflow_journal", "file", Path(document_journal).expanduser(),
            "DCP_DOCUMENT_WORKFLOW_JOURNAL or DCP_DOCUMENT_WORKFLOW_DATABASE", optional=True,
        ))
    local_registry = env.get("DCP_LOCAL_PROJECT_REGISTRY", "").strip()
    if local_registry:
        targets.append(StoreTarget(
            "local_project_registry", "json", Path(local_registry).expanduser(),
            "DCP_LOCAL_PROJECT_REGISTRY", optional=True,
        ))
    return targets


def _has_link_component(path: Path) -> bool:
    candidate = Path(path.anchor)
    for part in path.parts[1:]:
        candidate = candidate / part
        try:
            if candidate.is_symlink():
                return True
            is_junction = getattr(candidate, "is_junction", None)
            if callable(is_junction) and is_junction():
                return True
        except OSError:
            return True
    return False


def _path_metadata(path: Path) -> dict:
    info = path.stat()
    result = {
        "path": str(path),
        "exists": True,
        "size_bytes": info.st_size,
        "modified_time_ns": info.st_mtime_ns,
        "is_symlink": path.is_symlink(),
    }
    if os.name == "posix":
        result["mode"] = oct(stat.S_IMODE(info.st_mode))
    return result


def inspect_sqlite(path: Path) -> dict:
    result = {"kind": "sqlite", "status": "UNKNOWN"}
    if _has_link_component(path):
        return {**result, "status": "REFUSED_SYMLINK", "path": str(path)}
    if not path.exists():
        return {**result, "status": "MISSING", "path": str(path), "exists": False}
    if not path.is_file():
        return {**result, "status": "NOT_A_FILE", "path": str(path)}
    try:
        metadata = _path_metadata(path)
        sidecars = {
            suffix: path.with_name(path.name + suffix).exists()
            for suffix in ("-wal", "-shm", "-journal")
        }
        metadata["sidecars"] = sidecars
        if any(sidecars.values()):
            return {**result, **metadata, "status": "SIDECAR_REQUIRES_REVIEW"}
        uri = path.resolve(strict=True).as_uri() + "?mode=ro"
        connection = sqlite3.connect(uri, uri=True, timeout=1)
        try:
            connection.execute("PRAGMA query_only = ON")
            user_version = connection.execute("PRAGMA user_version").fetchone()[0]
            schema_version = connection.execute("PRAGMA schema_version").fetchone()[0]
            tables = [
                row[0] for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
                )
            ]
        finally:
            connection.close()
        return {
            **result, **metadata, "status": "READ_ONLY_OK",
            "user_version": user_version, "schema_version": schema_version,
            "table_names": tables,
        }
    except (OSError, sqlite3.Error, ValueError) as exc:
        # Do not return exception text: it may contain a sensitive configured path.
        return {**result, "status": "INSPECTION_ERROR", "path": str(path),
                "error_type": type(exc).__name__}


def inspect_target(target: StoreTarget) -> dict:
    base = {
        "name": target.name,
        "kind": target.kind,
        "configured_by": target.configured_by,
        "optional": target.optional,
    }
    if target.kind == "sqlite":
        return {**base, **inspect_sqlite(target.path)}
    if target.kind in ("json", "file"):
        if _has_link_component(target.path):
            return {**base, "status": "REFUSED_SYMLINK", "path": str(target.path)}
        if not target.path.exists():
            return {**base, "status": "MISSING", "path": str(target.path), "exists": False}
        if not target.path.is_file():
            return {**base, "status": "NOT_A_FILE", "path": str(target.path)}
        try:
            return {**base, **_path_metadata(target.path), "status": "PRESENT_METADATA_ONLY"}
        except OSError as exc:
            return {**base, "status": "INSPECTION_ERROR", "error_type": type(exc).__name__}
    return {**base, "status": "UNSUPPORTED_KIND"}


def build_inventory(environ: Mapping[str, str] | None = None) -> dict:
    targets = discover_store_targets(environ)
    stores = [inspect_target(target) for target in targets]
    return {
        "schema": "dcp.store-inventory.v1",
        "mode": "read-only",
        "mutations_performed": False,
        "database_rows_read": False,
        "secrets_read": False,
        "stores": stores,
        "summary": {
            "total": len(stores),
            "read_only_ok": sum(item.get("status") == "READ_ONLY_OK" for item in stores),
            "present_metadata_only": sum(item.get("status") == "PRESENT_METADATA_ONLY" for item in stores),
            "missing": sum(item.get("status") == "MISSING" for item in stores),
            "review_required": sum(item.get("status") == "SIDECAR_REQUIRES_REVIEW" for item in stores),
            "errors": sum(item.get("status") in ("INSPECTION_ERROR", "REFUSED_SYMLINK", "NOT_A_FILE") for item in stores),
        },
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Inspect configured DCP store paths without changing them.")
    parser.add_argument("--pretty", action="store_true", help="Format JSON output for humans.")
    args = parser.parse_args(argv)
    inventory = build_inventory()
    print(json.dumps(inventory, indent=2 if args.pretty else None, sort_keys=True))
    return 1 if inventory["summary"]["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
