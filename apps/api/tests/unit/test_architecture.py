"""Architecture fitness tests for the modular monolith (ADR-0001): the domain layer (models/schemas/service)
must stay acyclic and may never import a router; only the HTTP composition layer (routers) may cross modules freely."""
from __future__ import annotations

import ast
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "forge_api" / "modules"
MODULES = {p.name for p in ROOT.iterdir() if p.is_dir() and not p.name.startswith("_")}
ALLOWED_SHARED = {"platform"}


def _imports(path: Path) -> list[str]:
    out: list[str] = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("forge_api."):
            out.append(node.module)
    return out


def _domain_graph() -> dict[str, set[str]]:
    g: dict[str, set[str]] = defaultdict(set)
    for f in ROOT.rglob("*.py"):
        mod = f.relative_to(ROOT).parts[0]
        if f.stem in ("router", "__init__") or mod == "admin":  # admin is a read-only aggregation façade
            continue
        for imp in _imports(f):
            parts = imp.split(".")
            if len(parts) > 2 and parts[1] == "modules" and parts[2] != mod:
                g[mod].add(parts[2])
    return g


def test_domain_layer_has_no_cycles() -> None:
    g = _domain_graph()
    state: dict[str, int] = {}

    def visit(n: str, stack: list[str]) -> None:
        state[n] = 1
        for d in g.get(n, ()):
            assert state.get(d) != 1, f"cycle: {' -> '.join(stack + [n, d])}"
            if d not in state:
                visit(d, stack + [n])
        state[n] = 2

    for m in list(g):
        if m not in state:
            visit(m, [])


def test_domain_layer_never_imports_routers() -> None:
    for f in ROOT.rglob("*.py"):
        if f.stem in ("router", "__init__"):
            continue
        for imp in _imports(f):
            assert not imp.endswith(".router"), f"{f.relative_to(ROOT)} imports a router ({imp})"


def test_expected_modules_exist() -> None:
    assert {"identity", "catalog", "pricing", "inventory", "orders", "quotes", "integration", "audit", "admin"} <= MODULES


def test_inventory_and_identity_are_leaf_modules() -> None:
    g = _domain_graph()
    assert not (g.get("inventory", set()) - ALLOWED_SHARED - {"audit"})
    assert g.get("identity", set()) <= {"audit"}
