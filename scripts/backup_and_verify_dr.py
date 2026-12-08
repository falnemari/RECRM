#!/usr/bin/env python3
"""
Disaster Recovery (DR) Schema & Table-Integrity Verification Utility (TASK-18).
Exports schema DDL via pg_dump (if available) and verifies all 55 PostgreSQL tables
and row counts on the target database (defaults to 'redb' to respect database isolation).
"""
import argparse
import asyncio
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import asyncpg

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src", "backend")))
from app.config import settings


async def verify_database_integrity(db_name: str, out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    conn = await asyncpg.connect(
        host=settings.DB_HOST,
        port=settings.DB_PORT,
        user=settings.DB_USER,
        password=settings.DB_PASSWORD,
        database=db_name,
    )
    try:
        tables = await conn.fetch(
            """
            SELECT table_name FROM information_schema.tables
            WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
            ORDER BY table_name ASC
            """
        )
        table_counts = {}
        for r in tables:
            tname = r["table_name"]
            cnt = await conn.fetchval(f'SELECT count(*) FROM "{tname}"')
            table_counts[tname] = int(cnt or 0)
    finally:
        await conn.close()

    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    schema_file = out_dir / f"{db_name}_schema_{ts}.sql"
    env = os.environ.copy()
    if settings.DB_PASSWORD:
        env["PGPASSWORD"] = settings.DB_PASSWORD

    pg_dump_ok = False
    try:
        proc = subprocess.run(
            [
                "pg_dump",
                "--schema-only",
                "-h", settings.DB_HOST,
                "-p", str(settings.DB_PORT),
                "-U", settings.DB_USER,
                "-d", db_name,
                "-f", str(schema_file),
            ],
            env=env,
            capture_output=True,
            text=True,
            timeout=30,
        )
        pg_dump_ok = proc.returncode == 0 and schema_file.exists()
    except Exception:
        pg_dump_ok = False

    manifest = {
        "database": db_name,
        "verified_at_utc": ts,
        "tables_verified": len(table_counts),
        "total_rows": sum(table_counts.values()),
        "pg_dump_schema_exported": pg_dump_ok,
        "schema_path": str(schema_file) if pg_dump_ok else None,
        "table_counts": table_counts,
    }
    manifest_path = out_dir / f"{db_name}_dr_manifest_{ts}.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def main():
    parser = argparse.ArgumentParser(description="RECRM DR Backup & Integrity Verifier")
    parser.add_argument("--db", default="redb", help="Target database to inspect (default: redb)")
    parser.add_argument("--out", default="/home/nemro/RECRM/storage/backups", help="Output folder")
    args = parser.parse_args()
    res = asyncio.run(verify_database_integrity(args.db, Path(args.out)))
    print(json.dumps({"database": res["database"], "tables_verified": res["tables_verified"], "total_rows": res["total_rows"], "pg_dump_schema_exported": res["pg_dump_schema_exported"]}, indent=2))


if __name__ == "__main__":
    main()
