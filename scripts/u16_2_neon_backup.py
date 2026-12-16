"""U16.2 read-only Neon backup via parallel chunked binary COPY.

Single-stream COPY from the suspended free compute egresses at ~11 KB/s
(cold TOAST storage); parallel id-range COPY scales ~16x. Every session is
read-only and asserted. Outputs binary COPY files + sha256 manifest under
/tmp/u16_2_neon_backup/ (off-repository). No secrets printed or written.
"""

from __future__ import annotations

import hashlib
import json
import pathlib
import re
import threading
import time

import psycopg

OUT = pathlib.Path("/tmp/u16_2_neon_backup")
RDONLY = "-c default_transaction_read_only=on -c statement_timeout=1800000"
SEM = threading.Semaphore(6)


def url() -> str:
    txt = pathlib.Path(".env.local").read_text()
    return (
        re.search(r"^NEON_DATABASE_URL_UNPOOLED=(.*)$", txt, re.MULTILINE)
        .group(1)
        .strip()
        .strip('"')
    )


def ranges(conn, table: str, workers: int) -> list[tuple[int, int]]:
    lo, hi = conn.execute(f"SELECT min(id), max(id) FROM {table}").fetchone()
    if lo is None:
        return []
    step = (hi - lo + 1 + workers - 1) // workers
    return [
        (lo + i * step, min(hi, lo + (i + 1) * step - 1))
        for i in range(workers)
        if lo + i * step <= hi
    ]


def copy_range(
    u: str, table: str, a: int | None, b: int | None, path: pathlib.Path
) -> None:
    where = "" if a is None else f" WHERE id BETWEEN {a} AND {b}"
    with SEM, psycopg.connect(u, options=RDONLY) as c:
        assert c.execute("SHOW transaction_read_only").fetchone()[0] == "on"
        with (
            c.cursor() as cur,
            open(path, "wb") as f,
            cur.copy(
                f"COPY (SELECT * FROM {table}{where}) TO STDOUT (FORMAT binary)"
            ) as cp,
        ):
            f.writelines(cp)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    u = url()
    with psycopg.connect(u, options=RDONLY) as c:
        assert c.execute("SHOW transaction_read_only").fetchone()[0] == "on"
        tables = [
            r[0]
            for r in c.execute(
                "SELECT table_name FROM information_schema.tables WHERE table_schema='public' ORDER BY 1"
            )
        ]
        counts = {
            t: c.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in tables
        }
        has_id = {
            t: bool(
                c.execute(
                    "SELECT 1 FROM information_schema.columns WHERE table_schema='public' AND table_name=%s AND column_name='id'",
                    (t,),
                ).fetchone()
            )
            for t in tables
        }
        spans = {
            t: ranges(c, t, 8 if counts[t] > 10000 else 4 if counts[t] > 2000 else 1)
            for t in tables
            if has_id[t] and counts[t]
        }
    manifest = {"read_only": True, "tables": {}}
    threads: list[threading.Thread] = []
    jobs: list[tuple[str, pathlib.Path]] = []
    errors: list[str] = []

    def run(table: str, a: int | None, b: int | None, p: pathlib.Path) -> None:
        try:
            copy_range(u, table, a, b, p)
        except Exception as e:  # noqa: BLE001 - record and fail the backup
            errors.append(f"{p.name}: {e!r}")

    for t in tables:
        n = counts[t]
        rs = spans.get(t) or ([(None, None)] if n else [])
        files = []
        for i, (a, b) in enumerate(rs):
            p = OUT / f"{t}.part{i}.bin"
            files.append(p)
            jobs.append((t, p))
            threads.append(threading.Thread(target=run, args=(t, a, b, p), daemon=True))
        if not n:
            p = OUT / f"{t}.part0.bin"
            p.write_bytes(b"")
            files.append(p)
        manifest["tables"][t] = {"rows": n, "files": [f.name for f in files]}
    t0 = time.time()
    for th in threads:
        th.start()
    for th in threads:
        th.join()
    if errors:
        print("backup-FAILED:", errors)
        return 1
    for t, p in jobs:
        manifest["tables"][t].setdefault("sha256", {})[p.name] = hashlib.sha256(
            p.read_bytes()
        ).hexdigest()
    manifest["secs"] = round(time.time() - t0, 1)
    (OUT / "manifest.json").write_text(
        json.dumps(manifest, indent=1, sort_keys=True) + "\n"
    )
    print("backup-done secs:", manifest["secs"], "tables:", len(tables))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
