"""U16.2 read-only re-measurement of the U16.1 parity estimates.

Reuses the U16.1 audit collectors (read-only transactions, asserted) and
compares against evidence/U16.1/parity.json. Writes sanitized JSON/Markdown
under evidence/U16.2/. No writes to either database, no secrets printed.
"""

from __future__ import annotations

import importlib.util
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "u16_1_audit", ROOT / "scripts" / "u16_1_parity_audit.py"
)
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)

OUT = ROOT / "evidence" / "U16.2"


def key_diff(local: dict, neon: dict) -> dict:
    lk, nk = local["keys"], neon["keys"]
    lset, nset = set(lk), set(nk)
    neon_only = sorted(nset - lset)
    local_only = sorted(lset - nset)
    conflicts = sorted(k for k in lset & nset if lk[k] != nk[k])
    by = lambda ks: {
        i: sum(1 for k in ks if k[0] == i) for i in sorted({k[0] for k in ks})
    }
    return {
        "neon_only": len(neon_only),
        "local_only": len(local_only),
        "value_conflicts": len(conflicts),
        "neon_only_by_indicator": by(neon_only),
        "local_only_by_indicator": by(local_only),
        "conflict_sample": [list(k) for k in conflicts[:10]],
    }


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    env = audit._env_values()
    local_url = env["DATABASE_URL"]
    neon_url = env["NEON_DATABASE_URL_UNPOOLED"]
    measurements = {}
    for label, url in (("local", local_url), ("neon", neon_url)):
        eng = audit._connect(url, label)
        try:
            measurements[label] = audit.collect(eng, label)
        finally:
            eng.dispose()
    diff = key_diff(measurements["local"], measurements["neon"])
    prior = json.loads((ROOT / "evidence" / "U16.1" / "parity.json").read_text())
    checks = []

    def chk(name, now, before):
        ok = now == before
        checks.append({"check": name, "now": now, "u16_1": before, "match": ok})
        return ok

    def n(v):
        return len(v) if isinstance(v, (list, dict)) else v

    allok = True
    allok &= chk(
        "local_only_identities",
        diff["local_only"],
        n(prior["key_diff"]["local_only_keys"]),
    )
    allok &= chk(
        "neon_only_identities",
        diff["neon_only"],
        n(prior["key_diff"]["neon_only_keys"]),
    )
    allok &= chk(
        "shared_value_conflicts",
        diff["value_conflicts"],
        n(prior["key_diff"]["common_keys_with_different_value"]),
    )
    for lab in ("local", "neon"):
        allok &= chk(
            f"{lab}_alembic", measurements[lab]["alembic"], prior[lab]["alembic"]
        )
        allok &= chk(
            f"{lab}_normalized_total",
            measurements[lab]["total_n"],
            prior[lab]["total_n"],
        )
        allok &= chk(
            f"{lab}_preserved_md5",
            measurements[lab]["preserved_md5"],
            prior[lab]["preserved_md5"],
        )
        allok &= chk(f"{lab}_tables", measurements[lab]["tables"], prior[lab]["tables"])
        allok &= chk(
            f"{lab}_usa_policy_2026_months",
            len(measurements[lab]["usa_policy_2026"]),
            len(prior[lab]["usa_policy_2026"]),
        )
    payload = {
        "read_only": True,
        "drift_free": bool(allok),
        "checks": checks,
        "key_diff": diff,
        "local": {k: v for k, v in measurements["local"].items() if k != "keys"},
        "neon": {k: v for k, v in measurements["neon"].items() if k != "keys"},
    }
    (OUT / "parity-recheck.json").write_text(
        json.dumps(audit._clean(payload), indent=1, sort_keys=True) + "\n"
    )
    lines = ["# U16.2 parity recheck (read-only)", "", f"drift_free: {bool(allok)}", ""]
    lines += ["| check | now | U16.1 | match |", "|---|---|---|---|"]
    for c in checks:
        lines.append(f"| {c['check']} | {c['now']} | {c['u16_1']} | {c['match']} |")
    lines += [
        "",
        f"key diff: neon_only={diff['neon_only']} local_only={diff['local_only']} conflicts={diff['value_conflicts']}",
        "",
    ]
    (OUT / "parity-recheck.md").write_text("\n".join(lines))
    print(
        f"drift_free={bool(allok)} neon_only={diff['neon_only']} local_only={diff['local_only']} conflicts={diff['value_conflicts']}"
    )
    return 0 if allok else 1


if __name__ == "__main__":
    sys.exit(main())
