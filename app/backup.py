"""Database backups and disaster recovery.

Backups are gzip snapshots of the SQLite file, written to S3 when BACKUP_S3_BUCKET is set,
otherwise to a local folder (fine for rehearsal, but it doesn't survive losing the server).
A heartbeat written alongside them records when the last server was alive, so a replacement
server can report how long the outage lasted and how much data was recovered.
"""
import gzip
import io
import json
import os
import shutil
import sqlite3
import tempfile
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

from app import db, telemetry
from app.core import ROOT

PREFIX = os.getenv("BACKUP_PREFIX", "loan-risk-review")
INTERVAL_S = int(float(os.getenv("BACKUP_INTERVAL_MIN", "5")) * 60)
HEARTBEAT_S = 30
KEEP = 48

state = {"last_backup": None, "last_error": None, "recovery": None, "running": False}


# ---------- storage backends ----------

class LocalStore:
    kind = "local"

    def __init__(self, root: Path):
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)

    def put(self, key, data: bytes):
        path = self.root / key
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_bytes(data)
        tmp.replace(path)

    def get(self, key) -> bytes | None:
        path = self.root / key
        return path.read_bytes() if path.exists() else None

    def list(self, prefix) -> list[dict]:
        base = self.root / prefix
        if not base.exists():
            return []
        return [{"key": f"{prefix}{p.name}", "size": p.stat().st_size} for p in base.iterdir() if p.is_file() and not p.name.endswith(".tmp")]

    def delete(self, key):
        (self.root / key).unlink(missing_ok=True)

    def describe(self):
        return f"local folder {self.root}"


class S3Store:
    kind = "s3"

    def __init__(self, bucket: str):
        import boto3  # only needed when S3 is configured
        self.bucket = bucket
        self.s3 = boto3.client("s3", region_name=os.getenv("AWS_REGION", os.getenv("AWS_DEFAULT_REGION", "us-east-2")))

    def put(self, key, data: bytes):
        self.s3.put_object(Bucket=self.bucket, Key=key, Body=data, ServerSideEncryption="AES256")

    def get(self, key) -> bytes | None:
        try:
            return self.s3.get_object(Bucket=self.bucket, Key=key)["Body"].read()
        except self.s3.exceptions.NoSuchKey:
            return None

    def list(self, prefix) -> list[dict]:
        res = self.s3.list_objects_v2(Bucket=self.bucket, Prefix=prefix)
        return [{"key": o["Key"], "size": o["Size"]} for o in res.get("Contents", [])]

    def delete(self, key):
        self.s3.delete_object(Bucket=self.bucket, Key=key)

    def describe(self):
        return f"s3://{self.bucket}/{PREFIX}/"


_store = None


def store():
    global _store
    if _store is None:
        bucket = os.getenv("BACKUP_S3_BUCKET")
        _store = S3Store(bucket) if bucket else LocalStore(Path(os.getenv("BACKUP_DIR", str(ROOT / "data" / "backups"))))
    return _store


# ---------- snapshots ----------

def _record_count(path: Path) -> int:
    try:
        conn = sqlite3.connect(path)
        n = conn.execute("SELECT COUNT(*) FROM applications").fetchone()[0]
        conn.close()
        return n
    except sqlite3.Error:
        return 0


def create_backup(reason="scheduled", user_id=None) -> dict:
    """Consistent snapshot via SQLite's online backup API, gzipped and uploaded."""
    started = time.time()
    with tempfile.TemporaryDirectory() as tmp:
        snap = Path(tmp) / "snap.db"
        with db._lock:
            src = db.connect()
            dst = sqlite3.connect(snap)
            src.backup(dst)
            dst.close()
            src.close()
        records = _record_count(snap)
        data = gzip.compress(snap.read_bytes())
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H-%M-%SZ")
    key = f"{PREFIX}/backups/{stamp}_{records}.db.gz"
    store().put(key, data)
    store().put(f"{PREFIX}/latest.json", json.dumps({"key": key, "records": records, "created_at": time.time()}).encode())
    _prune()
    info = {"key": key, "records": records, "bytes": len(data), "created_at": time.time(),
            "duration_ms": round((time.time() - started) * 1000), "reason": reason}
    state["last_backup"], state["last_error"] = info, None
    if reason != "scheduled":
        with db.tx() as conn:
            db.audit(conn, user_id, "backup_created", key.rsplit("/", 1)[-1], f"{records} applications, {reason}")
    return info


def _prune():
    items = sorted(store().list(f"{PREFIX}/backups/"), key=lambda o: o["key"], reverse=True)
    for old in items[KEEP:]:
        store().delete(old["key"])


def list_backups(limit=10) -> list[dict]:
    items = sorted(store().list(f"{PREFIX}/backups/"), key=lambda o: o["key"], reverse=True)[:limit]
    out = []
    for o in items:
        name = o["key"].rsplit("/", 1)[-1]
        stamp, _, rest = name.partition("_")
        try:
            created = datetime.strptime(stamp, "%Y-%m-%dT%H-%M-%SZ").replace(tzinfo=timezone.utc).timestamp()
        except ValueError:
            created = None
        out.append({"key": o["key"], "name": name, "bytes": o["size"], "created_at": created,
                    "records": int(rest.split(".")[0]) if rest.split(".")[0].isdigit() else None})
    return out


def _download(key: str | None) -> tuple[bytes, str] | None:
    if key is None:
        latest = store().get(f"{PREFIX}/latest.json")
        if not latest:
            return None
        key = json.loads(latest)["key"]
    if not key.startswith(f"{PREFIX}/backups/"):
        raise ValueError("Unknown backup")
    blob = store().get(key)
    return (gzip.decompress(blob), key) if blob else None


def restore(key: str | None = None, user_id=None, keep_sessions=True) -> dict:
    """Replace the live database with a backup. Current sign-in sessions are kept."""
    started = time.time()
    got = _download(key)
    if not got:
        raise FileNotFoundError("No backup found")
    data, key = got
    with tempfile.TemporaryDirectory() as tmp:
        snap = Path(tmp) / "restore.db"
        snap.write_bytes(data)
        records = _record_count(snap)
        with db._lock:
            live = db.connect()
            sessions = live.execute("SELECT * FROM sessions").fetchall() if keep_sessions else []
            src = sqlite3.connect(snap)
            src.backup(live)
            src.close()
            for row in sessions:
                try:
                    live.execute("INSERT OR REPLACE INTO sessions VALUES (?, ?, ?, ?)", tuple(row))
                except sqlite3.IntegrityError:
                    pass  # that user isn't in the backup; they'll sign in again
            live.commit()
            live.close()
    info = {"key": key, "records": records, "duration_ms": round((time.time() - started) * 1000)}
    with db.tx() as conn:
        db.audit(conn, user_id, "restored_from_backup", key.rsplit("/", 1)[-1], f"{records} applications in {info['duration_ms']} ms")
    return info


# ---------- startup recovery and heartbeat ----------

def recover_on_startup():
    """On a fresh server (no database file), restore the latest backup and measure the outage."""
    path = db.db_path()
    try:
        heartbeat = store().get(f"{PREFIX}/heartbeat.json")
        last_seen = json.loads(heartbeat)["time"] if heartbeat else None
    except Exception as e:  # noqa: BLE001 - recovery must never stop the service from starting
        state["last_error"] = f"Couldn't read the backup store: {e}"
        return
    if path.exists() and path.stat().st_size > 0:
        return
    started = time.time()
    try:
        got = _download(None)
    except Exception as e:  # noqa: BLE001
        state["last_error"] = f"Couldn't download the latest backup: {e}"
        return
    if not got:
        return
    data, key = got
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    records = _record_count(path)
    restored_at = time.time()
    state["recovery"] = {
        "key": key, "records": records, "restore_ms": round((restored_at - started) * 1000),
        "last_heartbeat": last_seen, "restored_at": restored_at,
        "downtime_s": round(restored_at - last_seen) if last_seen else None,
    }


def log_recovery():
    """Write the startup recovery to the audit trail once the schema is ready."""
    r = state["recovery"]
    if r:
        with db.tx() as conn:
            db.audit(conn, None, "disaster_recovery", r["key"].rsplit("/", 1)[-1],
                     f"{r['records']} applications restored in {r['restore_ms']} ms"
                     + (f"; downtime about {r['downtime_s']} s" if r["downtime_s"] is not None else ""))


def _loop():
    last_backup = 0.0
    while True:
        try:
            store().put(f"{PREFIX}/heartbeat.json", json.dumps({"time": time.time()}).encode())
            if time.time() - last_backup >= INTERVAL_S:
                create_backup()
                last_backup = time.time()
        except Exception as e:  # noqa: BLE001 - keep trying; surface the error on the Operations page
            state["last_error"] = str(e)
        time.sleep(HEARTBEAT_S)


def start_background():
    if state["running"] or os.getenv("BACKUPS_ENABLED", "1") == "0":
        return
    state["running"] = True
    threading.Thread(target=_loop, name="backups", daemon=True).start()


def status() -> dict:
    last = state["last_backup"]
    return {
        "store": store().kind,
        "location": store().describe(),
        "interval_s": INTERVAL_S,
        "last_backup": last,
        "last_error": state["last_error"],
        "recovery": state["recovery"],
        "survives_server_loss": store().kind == "s3",
    }


def clear_store_for_tests(path: Path):
    shutil.rmtree(path, ignore_errors=True)
    global _store
    _store = None
