"""Load U16.2 binary COPY backup parts into a disposable target database.

Schema DDL is applied separately (pg_dump --schema-only). This loader only
writes to the disposable target given by --url; it never touches originals.
FK triggers are deferred via session_replication_role during load, then
sequences are reset to max(id) and per-table counts are checked against the
backup manifest.
"""

from __future__ import annotations

import argparse
import json
import pathlib

import psycopg


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", required=True)
    ap.add_argument("--backup-dir", default="/tmp/u16_2_neon_backup")
    args = ap.parse_args()
    bdir = pathlib.Path(args.backup_dir)
    manifest = json.loads((bdir / "manifest.json").read_text())
    ok = True
    with psycopg.connect(args.url, autocommit=True) as c:
        c.execute("SET session_replication_role = replica")
        for t, info in manifest["tables"].items():
            for name in info["files"]:
                p = bdir / name
                if p.stat().st_size == 0:
                    continue
                with (
                    c.cursor() as cur,
                    open(p, "rb") as f,
                    cur.copy(f"COPY {t} FROM STDIN (FORMAT binary)") as cp,
                ):
                    while chunk := f.read(1 << 20):
                        cp.write(chunk)
        c.execute("SET session_replication_role = DEFAULT")
        for t, info in manifest["tables"].items():
            has_id = c.execute(
                "SELECT 1 FROM information_schema.columns WHERE table_schema='public' AND table_name=%s AND column_name='id'",
                (t,),
            ).fetchone()
            if has_id:
                seq = c.execute(
                    "SELECT pg_get_serial_sequence(%s, 'id')", (t,)
                ).fetchone()[0]
                if seq:
                    c.execute(
                        f"SELECT setval('{seq}', COALESCE((SELECT max(id) FROM {t}), 1), (SELECT count(*) > 0 FROM {t}))"
                    )
            n = c.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
            match = n == info["rows"]
            ok &= match
            print(f"{t}: loaded={n} manifest={info['rows']} match={match}")
    print("load-ok" if ok else "load-MISMATCH")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
