#!/usr/bin/env python3
"""Build and verify the cross-layer contract graph (standard library only).

    python tools/graph/build_contract_graph.py           # writes docs/architecture/contract-graph.json + CONTRACT_GRAPH.md
    python tools/graph/build_contract_graph.py --check   # verifies code and manifest agree (use in CI); exit 1 on drift

It statically scans:
  backend   routers (endpoints), models (tables), schemas (Pydantic classes)
  admin-web lib/types.ts (TS types), lib/api.ts (client calls), pages/features (screens)
  kmp-app   data/dto/Dtos.kt (DTOs), data/api/BabySharkApi.kt (client calls), ui/** (screens)

and joins them through tools/graph/contracts.json. The JSON output uses the
node-link layout (nodes/links), so Graphify, networkx and other tools can load it.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "tools/graph/contracts.json"
OUT_DIR = ROOT / "docs/architecture"

BACKEND = ROOT / "backend/app"
ADMIN = ROOT / "admin-web/src"
KMP = ROOT / "kmp-app/shared/src/commonMain/kotlin/com/babyshark/app"


def rel(p: Path) -> str:
    return str(p.relative_to(ROOT))


def norm_path(path: str) -> str:
    """'/babies/{baby_id}/weeks/{week_number}' -> '/babies/{}/weeks/{}'. A query string is not part of the path."""
    return re.sub(r"\{[^}]*\}", "{}", "/" + path.split("?", 1)[0].strip("/"))


# ------------------------------------------------------------------ scanners
def scan_endpoints() -> dict[str, str]:
    eps: dict[str, str] = {}
    for f in sorted((BACKEND / "routers").glob("*.py")) + [BACKEND / "main.py"]:
        src = f.read_text()
        m = re.search(r'APIRouter\(\s*prefix="([^"]*)"', src)
        prefix = m.group(1) if m else ""
        for verb, path in re.findall(r'@(?:router|app)\.(get|post|put|patch|delete)\(\s*"([^"]*)"', src):
            eps[f"{verb.upper()} {prefix}{path}"] = rel(f)
    return eps


def scan_tables() -> dict[str, str]:
    f = BACKEND / "models.py"
    # Firestore collections (app/models.py: __collection__); they keep the former SQL table names.
    return {t: rel(f) for t in re.findall(r'__collection__(?::\s*ClassVar\[str\])?\s*=\s*"([^"]+)"', f.read_text())}


def scan_classes(files: list[Path], pattern: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for f in files:
        for name in re.findall(pattern, f.read_text(), flags=re.M):
            out[name] = rel(f)
    return out


def scan_schemas() -> dict[str, str]:
    return scan_classes(sorted((BACKEND / "schemas").glob("*.py")), r"^class (\w+)\(")


def scan_ts_types() -> dict[str, str]:
    return scan_classes([ADMIN / "lib/types.ts"], r"^export (?:interface|type) (\w+)")


def scan_kt_dtos() -> dict[str, str]:
    return scan_classes([KMP / "data/dto/Dtos.kt"], r"^(?:@Serializable\s+)?(?:data |enum )class (\w+)")


def scan_screens() -> dict[str, str]:
    files = [p for p in ADMIN.rglob("*.tsx")]
    out = scan_classes(files, r"^export (?:default )?function (\w+)")
    kt = [p for p in (KMP / "ui").rglob("*.kt")]
    out.update(scan_classes(kt, r"^fun (\w+(?:Screen|Flow))\("))
    return out


def scan_client_calls() -> list[tuple[str, str, str]]:
    """(client, 'VERB /normalized/path', file) for every HTTP call the clients make."""
    calls: list[tuple[str, str, str]] = []
    api_ts = ADMIN / "lib/api.ts"
    for verb, path in re.findall(r'request<[^>]*>\(\s*"(\w+)",\s*[`"]([^`"]+)[`"]', api_ts.read_text()):
        calls.append(("admin-web", f"{verb} {norm_path(re.sub(r'\$\{[^}]*\}', '{}', path))}", rel(api_ts)))
    if 'fetch(`${BASE}/auth/refresh`' in api_ts.read_text():
        calls.append(("admin-web", "POST /auth/refresh", rel(api_ts)))

    api_kt = KMP / "data/api/BabySharkApi.kt"
    src = api_kt.read_text()
    for verb, path in re.findall(r'client\.(get|post|put|patch|delete)\("([^"]+)"', src):
        p = re.sub(r"\$\{[^}]*\}|\$\w+", "{}", path)
        calls.append(("kmp-app", f"{verb.upper()} {norm_path(p)}", rel(api_kt)))
    # `val path = "..."` followed by client.post(path) / client.delete(path)
    for path in re.findall(r'val path = "([^"]+)"', src):
        p = norm_path(re.sub(r"\$\{[^}]*\}|\$\w+", "{}", path))
        for verb in ("POST", "DELETE"):
            calls.append(("kmp-app", f"{verb} {p}", rel(api_kt)))
    return calls


# ------------------------------------------------------------------ build + check
def build() -> tuple[dict, list[str]]:
    manifest = json.loads(MANIFEST.read_text())
    endpoints, tables, schemas = scan_endpoints(), scan_tables(), scan_schemas()
    ts_types, kt_dtos, screens = scan_ts_types(), scan_kt_dtos(), scan_screens()
    calls = scan_client_calls()
    rules = manifest["domain_rules"]
    errors: list[str] = []

    nodes: dict[str, dict] = {}
    links: list[dict] = []

    def node(nid: str, kind: str, label: str, file: str | None) -> str:
        nodes.setdefault(nid, {"id": nid, "kind": kind, "label": label, "file": file})
        return nid

    def link(a: str, b: str, relation: str) -> None:
        links.append({"source": a, "target": b, "relation": relation})

    for rid, r in rules.items():
        if not (ROOT / r["file"]).exists():
            errors.append(f"{rid}: file {r['file']} missing")
        node(rid, "domain_rule", r["summary"], r["file"])
        if "mirror" in r:
            m = node(f"mirror:{rid}", "domain_rule_mirror", f"{rid} (client mirror)", r["mirror"])
            link(m, rid, "mirrors")

    claimed_eps: set[str] = set()
    claimed_tables: set[str] = set()
    for feat in manifest["features"]:
        fid = node(f"feature:{feat['id']}", "feature", feat["id"], None)
        checks = [
            ("endpoints", endpoints, "endpoint", "exposes"),
            ("schemas", schemas, "schema", "uses_schema"),
            ("tables", tables, "table", "reads_writes"),
            ("ts_types", ts_types, "ts_type", "admin_type"),
            ("kt_dtos", kt_dtos, "kt_dto", "mobile_dto"),
            ("screens", screens, "screen", "shown_in"),
        ]
        for key, found, kind, relation in checks:
            for item in feat.get(key, []):
                if item not in found:
                    errors.append(f"feature '{feat['id']}': {kind} '{item}' not found in code")
                    continue
                link(fid, node(f"{kind}:{item}", kind, item, found[item]), relation)
        # Event flows (e.g. a push notification event) and the deep-link route each one opens.
        for ev in feat.get("events", []):
            if not (ROOT / ev["emitted_by"]).exists():
                errors.append(f"feature '{feat['id']}': event {ev['id']} emitter {ev['emitted_by']} missing")
            e = node(f"event:{ev['id']}", "event", ev["id"], ev["emitted_by"])
            link(fid, e, "emits")
            if ev.get("route"):
                link(e, node(f"route:{ev['route']}", "deep_link_route", ev["route"], None), "opens")
        # Client components that aren't DTOs or screens (push bridges, parsers, coordinators).
        for c in feat.get("components", []):
            if not (ROOT / c["file"]).exists():
                errors.append(f"feature '{feat['id']}': component {c['id']} file {c['file']} missing")
            link(fid, node(f"component:{c['id']}", "component", c["id"], c["file"]), "implemented_by")
        for r in feat.get("rules", []):
            if r not in rules:
                errors.append(f"feature '{feat['id']}': unknown rule {r}")
            else:
                link(fid, r, "applies_rule")
        claimed_eps.update(feat.get("endpoints", []))
        claimed_tables.update(feat.get("tables", []))

    for ep in sorted(set(endpoints) - claimed_eps):
        errors.append(f"endpoint '{ep}' ({endpoints[ep]}) is not in contracts.json. Add it to a feature.")
    for t in sorted(set(tables) - claimed_tables):
        errors.append(f"table '{t}' is not referenced by any feature in contracts.json")

    by_norm = {f"{e.split()[0]} {norm_path(e.split()[1])}": e for e in endpoints}
    for client, call, file in calls:
        target = by_norm.get(call)
        if target is None:
            errors.append(f"{client} calls '{call}' ({file}) but no such backend endpoint exists")
            continue
        link(node(f"client:{client}", "client", client, file), f"endpoint:{target}", "calls")

    graph = {
        "directed": True,
        "multigraph": False,
        "graph": {"name": "babyshark-contract-graph", "scope": "infant weeks 0..52"},
        "nodes": sorted(nodes.values(), key=lambda n: n["id"]),
        "links": links,
    }
    return graph, errors


def render_md(graph: dict) -> str:
    nodes = {n["id"]: n for n in graph["nodes"]}
    by_feature: dict[str, list[dict]] = {}
    for link in graph["links"]:
        if link["source"].startswith("feature:"):
            by_feature.setdefault(link["source"], []).append(link)

    lines = [
        "# Contract graph",
        "",
        "> Generated by `python tools/graph/build_contract_graph.py`. Don't edit by hand.",
        "> Source of truth: `tools/graph/contracts.json` plus a static scan of the code.",
        "",
        "Before changing a node, find it here (or with `graphify query`) and update every connected layer.",
        "",
        "## Domain rules (single source of truth)",
        "",
        "| Rule | File | Summary |",
        "|---|---|---|",
    ]
    for n in graph["nodes"]:
        if n["kind"] == "domain_rule":
            lines.append(f"| `{n['id']}` | `{n['file']}` | {n['label']} |")
        if n["kind"] == "domain_rule_mirror":
            lines.append(f"| `{n['id']}` | `{n['file']}` | {n['label']} |")

    lines += ["", "## Features", ""]
    for fid, links in sorted(by_feature.items()):
        lines.append(f"### {nodes[fid]['label']}")
        lines.append("")
        groups: dict[str, list[str]] = {}
        for l in links:
            t = nodes[l["target"]]
            groups.setdefault(t["kind"], []).append(f"`{t['label']}`")
        for kind in ("endpoint", "schema", "table", "domain_rule", "event", "ts_type", "kt_dto", "screen", "component"):
            if kind in groups:
                lines.append(f"- **{kind}**: {', '.join(groups[kind])}")
        lines.append("")
        # Mermaid flow: endpoints -> feature -> tables / screens
        lines.append("```mermaid")
        lines.append("flowchart LR")
        safe = lambda s: re.sub(r"[^A-Za-z0-9_]", "_", s)
        lines.append(f'  {safe(fid)}(["{nodes[fid]["label"]}"])')
        for l in links:
            t = nodes[l["target"]]
            if t["kind"] in ("endpoint", "table", "screen", "domain_rule", "event"):
                shape = {"endpoint": '["{}"]', "table": '[("{}")]', "screen": '[/"{}"/]', "domain_rule": '{{"{}"}}',
                         "event": '>"{}"]'}[t["kind"]]
                lines.append(f"  {safe(t['id'])}{shape.format(t['label'])}")
                if t["kind"] == "endpoint":
                    lines.append(f"  {safe(t['id'])} --> {safe(fid)}")
                else:
                    lines.append(f"  {safe(fid)} --> {safe(t['id'])}")
        lines.append("```")
        lines.append("")

    counts: dict[str, int] = {}
    for n in graph["nodes"]:
        counts[n["kind"]] = counts.get(n["kind"], 0) + 1
    lines += ["## Totals", "", "| Kind | Count |", "|---|---|"]
    lines += [f"| {k} | {v} |" for k, v in sorted(counts.items())]
    lines.append(f"| links | {len(graph['links'])} |")
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="verify only; exit 1 on drift")
    args = ap.parse_args()

    graph, errors = build()
    if errors:
        print("Contract graph drift detected:", file=sys.stderr)
        for e in errors:
            print(f"  - {e}", file=sys.stderr)
        return 1
    if args.check:
        print(f"Contract graph OK: {len(graph['nodes'])} nodes, {len(graph['links'])} links.")
        return 0

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "contract-graph.json").write_text(json.dumps(graph, indent=2) + "\n")
    (OUT_DIR / "CONTRACT_GRAPH.md").write_text(render_md(graph))
    print(f"Wrote {rel(OUT_DIR / 'contract-graph.json')} and CONTRACT_GRAPH.md "
          f"({len(graph['nodes'])} nodes, {len(graph['links'])} links).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
