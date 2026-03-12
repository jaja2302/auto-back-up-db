#!/usr/bin/env python3
"""
Daily Database Backup — Auto detect MySQL + PostgreSQL
Backup separate per DB → upload ke Google Drive → auto cleanup GDrive
Install deps: pip install python-dotenv --break-system-packages
"""

import os
import subprocess
import gzip
import shutil
from datetime import datetime, timedelta
from dotenv import load_dotenv

load_dotenv()

# ─────────────────────────────────────────────
# KONFIGURASI MYSQL
# ─────────────────────────────────────────────
MYSQL_HOST     = os.getenv("MYSQL_HOST", "localhost")
MYSQL_PORT     = os.getenv("MYSQL_PORT", "3306")
MYSQL_USER     = os.getenv("MYSQL_USER", "root")
MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "")

# ─────────────────────────────────────────────
# KONFIGURASI POSTGRESQL
# ─────────────────────────────────────────────
PG_HOST     = os.getenv("PG_HOST", "127.0.0.1")
PG_PORT     = os.getenv("PG_PORT", "5432")
PG_USER     = os.getenv("PG_USER", "postgres")
PG_PASSWORD = os.getenv("PG_PASSWORD", "")

# ─────────────────────────────────────────────
# BACKUP SETTINGS
# ─────────────────────────────────────────────
BACKUP_DIR          = os.getenv("BACKUP_DIR", "/root/backups")
RETENTION_DAYS      = int(os.getenv("RETENTION_DAYS", "7"))
GDRIVE_REMOTE       = os.getenv("GDRIVE_REMOTE", "gdrive")
GDRIVE_FOLDER       = os.getenv("GDRIVE_FOLDER", "db-backups")
GDRIVE_RETENTION    = int(os.getenv("GDRIVE_RETENTION_DAYS", "7"))  # retensi di GDrive
LOG_FILE            = os.getenv("LOG_FILE", "/root/backups/backup.log")

# System DB yang di-skip
MYSQL_SKIP = {"information_schema", "performance_schema", "mysql", "sys"}
PG_SKIP    = {"postgres", "template0", "template1"}


# ─────────────────────────────────────────────
# HELPER
# ─────────────────────────────────────────────
def log(msg: str):
    line = f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {msg}"
    print(line)
    os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)
    with open(LOG_FILE, "a") as f:
        f.write(line + "\n")

def ensure_dir(path: str):
    os.makedirs(path, exist_ok=True)

def compress_file(src: str) -> str:
    gz_path = src + ".gz"
    with open(src, "rb") as f_in, gzip.open(gz_path, "wb") as f_out:
        shutil.copyfileobj(f_in, f_out)
    os.remove(src)
    return gz_path

def cleanup_local_old_backups(db_dir: str):
    """Hapus backup lokal lebih dari RETENTION_DAYS"""
    cutoff = datetime.now() - timedelta(days=RETENTION_DAYS)
    for fname in os.listdir(db_dir):
        fpath = os.path.join(db_dir, fname)
        if not os.path.isfile(fpath):
            continue
        if datetime.fromtimestamp(os.path.getmtime(fpath)) < cutoff:
            os.remove(fpath)
            log(f"  🗑  [Local] Deleted old: {fname}")


# ─────────────────────────────────────────────
# GOOGLE DRIVE CLEANUP
# ─────────────────────────────────────────────
def cleanup_gdrive_old_backups(db_type: str, db_name: str):
    """Hapus file di GDrive lebih dari GDRIVE_RETENTION hari"""
    remote_path = f"{GDRIVE_REMOTE}:{GDRIVE_FOLDER}/{db_type}/{db_name}/"
    cutoff_date = datetime.now() - timedelta(days=GDRIVE_RETENTION)

    # List semua file di folder GDrive
    cmd = ["rclone", "lsf", "--format", "tp", remote_path]
    result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    if result.returncode != 0:
        return  # folder belum ada atau error, skip

    lines = result.stdout.decode().strip().split("\n")

    deleted = 0
    for line in lines:
        if not line.strip():
            continue
        try:
            # Format: "2026-03-12 00:00:00;filename.sql.gz"
            parts = line.strip().split(";")
            if len(parts) < 2:
                continue
            file_date_str = parts[0].strip()[:19]  # ambil "YYYY-MM-DD HH:MM:SS"
            fname         = parts[1].strip()
            file_date     = datetime.strptime(file_date_str, "%Y-%m-%d %H:%M:%S")

            if file_date < cutoff_date:
                delete_cmd = ["rclone", "deletefile", f"{remote_path}{fname}"]
                del_result = subprocess.run(delete_cmd, stderr=subprocess.PIPE)
                if del_result.returncode == 0:
                    log(f"  🗑  [GDrive] Deleted old: {fname}")
                    deleted += 1
        except Exception:
            continue

    if deleted == 0:
        pass  # tidak ada yang dihapus, normal


# ─────────────────────────────────────────────
# AUTO DETECT DB
# ─────────────────────────────────────────────
def get_mysql_databases() -> list:
    if not MYSQL_PASSWORD:
        log("⚠️  MYSQL_PASSWORD kosong, skip MySQL.")
        return []

    env = os.environ.copy()
    env["MYSQL_PWD"] = MYSQL_PASSWORD

    cmd = [
        "mysql",
        f"--host={MYSQL_HOST}",
        f"--port={MYSQL_PORT}",
        f"--user={MYSQL_USER}",
        "--batch", "--skip-column-names",
        "-e", "SHOW DATABASES;"
    ]

    result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
    if result.returncode != 0:
        log(f"❌ MySQL connect failed: {result.stderr.decode().strip()}")
        return []

    dbs = result.stdout.decode().strip().split("\n")
    return [db for db in dbs if db and db not in MYSQL_SKIP]


def get_pg_databases() -> list:
    if not PG_PASSWORD:
        log("⚠️  PG_PASSWORD kosong, skip PostgreSQL.")
        return []

    env = os.environ.copy()
    env["PGPASSWORD"] = PG_PASSWORD

    cmd = [
        "psql",
        f"--host={PG_HOST}",
        f"--port={PG_PORT}",
        f"--username={PG_USER}",
        "--tuples-only",
        "-c", "SELECT datname FROM pg_database WHERE datistemplate = false;"
    ]

    result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
    if result.returncode != 0:
        log(f"❌ PostgreSQL connect failed: {result.stderr.decode().strip()}")
        return []

    dbs = [db.strip() for db in result.stdout.decode().strip().split("\n") if db.strip()]
    return [db for db in dbs if db not in PG_SKIP]


# ─────────────────────────────────────────────
# DUMP FUNCTIONS
# ─────────────────────────────────────────────
def dump_mysql(db_name: str, output_file: str) -> bool:
    env = os.environ.copy()
    env["MYSQL_PWD"] = MYSQL_PASSWORD

    cmd = [
        "mysqldump",
        f"--host={MYSQL_HOST}",
        f"--port={MYSQL_PORT}",
        f"--user={MYSQL_USER}",
        "--single-transaction",
        "--routines",
        "--triggers",
        db_name,
    ]

    with open(output_file, "w") as out:
        result = subprocess.run(cmd, stdout=out, stderr=subprocess.PIPE, env=env)

    if result.returncode != 0:
        log(f"  ❌ MySQL dump failed: {result.stderr.decode().strip()}")
        return False
    return True


def dump_postgres(db_name: str, output_file: str) -> bool:
    env = os.environ.copy()
    env["PGPASSWORD"] = PG_PASSWORD

    cmd = [
        "pg_dump",
        f"--host={PG_HOST}",
        f"--port={PG_PORT}",
        f"--username={PG_USER}",
        "--format=plain",
        "--clean",
        "--if-exists",
        db_name,
    ]

    with open(output_file, "w") as out:
        result = subprocess.run(cmd, stdout=out, stderr=subprocess.PIPE, env=env)

    if result.returncode != 0:
        log(f"  ❌ PostgreSQL dump failed: {result.stderr.decode().strip()}")
        return False
    return True


# ─────────────────────────────────────────────
# UPLOAD KE GOOGLE DRIVE
# ─────────────────────────────────────────────
def upload_to_gdrive(local_file: str, db_type: str, db_name: str) -> bool:
    remote_path = f"{GDRIVE_REMOTE}:{GDRIVE_FOLDER}/{db_type}/{db_name}/"
    result = subprocess.run(
        ["rclone", "copy", local_file, remote_path],
        stderr=subprocess.PIPE
    )
    if result.returncode != 0:
        log(f"  ❌ Upload failed: {result.stderr.decode().strip()}")
        return False
    log(f"  ☁️  Uploaded → {GDRIVE_FOLDER}/{db_type}/{db_name}/{os.path.basename(local_file)}")
    return True


# ─────────────────────────────────────────────
# BACKUP RUNNER
# ─────────────────────────────────────────────
def backup_databases(db_list: list, db_type: str, timestamp: str) -> list:
    results = []

    for db_name in db_list:
        db_dir      = os.path.join(BACKUP_DIR, db_type, db_name)
        ensure_dir(db_dir)
        output_file = os.path.join(db_dir, f"{db_name}_{timestamp}.sql")

        log(f"📦 [{db_type.upper()}] {db_name}")

        # 1. Dump
        if db_type == "mysql":
            success = dump_mysql(db_name, output_file)
        else:
            success = dump_postgres(db_name, output_file)

        if not success:
            results.append((db_name, db_type, "FAILED", "-"))
            continue

        # 2. Compress
        gz_file = compress_file(output_file)
        size_mb = os.path.getsize(gz_file) / (1024 * 1024)
        log(f"  ✅ {os.path.basename(gz_file)} ({size_mb:.2f} MB)")

        # 3. Upload ke GDrive
        uploaded = upload_to_gdrive(gz_file, db_type, db_name)

        # 4. Cleanup GDrive lama
        cleanup_gdrive_old_backups(db_type, db_name)

        # 5. Cleanup lokal lama
        cleanup_local_old_backups(db_dir)

        status = "OK + Uploaded" if uploaded else "OK (upload failed)"
        results.append((db_name, db_type, status, f"{size_mb:.2f} MB"))

    return results


# ─────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────
def run_backup():
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    ensure_dir(BACKUP_DIR)

    log("=" * 55)
    log("🚀 Starting backup — MySQL + PostgreSQL")
    log(f"📅 Retention: Local={RETENTION_DAYS}d | GDrive={GDRIVE_RETENTION}d")
    log("=" * 55)

    all_results = []

    # MySQL
    mysql_dbs = get_mysql_databases()
    if mysql_dbs:
        log(f"\n🐬 MySQL: {len(mysql_dbs)} DB ditemukan")
        all_results += backup_databases(mysql_dbs, "mysql", timestamp)

    # PostgreSQL
    pg_dbs = get_pg_databases()
    if pg_dbs:
        log(f"\n🐘 PostgreSQL: {len(pg_dbs)} DB ditemukan")
        all_results += backup_databases(pg_dbs, "postgres", timestamp)

    # Summary
    log("\n" + "=" * 55)
    log("📋 Backup Summary:")
    for name, dbtype, status, size in all_results:
        icon = "✅" if "OK" in status else "❌"
        log(f"  {icon}  [{dbtype:<8}] {name:<30} {size}")
    log("=" * 55)


if __name__ == "__main__":
    run_backup()