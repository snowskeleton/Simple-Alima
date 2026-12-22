import json
import logging
import sqlite3
from datetime import datetime
from pathlib import Path

logger = logging.getLogger(__name__)

DB_PATH = Path.home() / "Library" / "Application Support" / "Alima" / "downloads.db"


class DownloadDB:
    def __init__(self, db_path=None):
        self._db_path = str(db_path or DB_PATH)
        self._init_db()

    def _connect(self):
        conn = sqlite3.connect(self._db_path)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        conn = self._connect()
        try:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS downloads (
                    asin TEXT PRIMARY KEY,
                    title TEXT,
                    author TEXT,
                    filepath TEXT,
                    status TEXT NOT NULL DEFAULT 'downloaded',
                    downloaded_at TEXT
                )
            """)
            conn.commit()
        finally:
            conn.close()

    def mark_downloaded(self, asin, filepath, title=None, author=None):
        conn = self._connect()
        try:
            conn.execute("""
                INSERT INTO downloads (asin, filepath, title, author, status, downloaded_at)
                VALUES (?, ?, ?, ?, 'downloaded', ?)
                ON CONFLICT(asin) DO UPDATE SET
                    filepath = excluded.filepath,
                    title = COALESCE(excluded.title, title),
                    author = COALESCE(excluded.author, author),
                    status = 'downloaded',
                    downloaded_at = excluded.downloaded_at
            """, (asin, filepath, title, author, datetime.now().isoformat()))
            conn.commit()
        finally:
            conn.close()

    def is_downloaded(self, asin):
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT 1 FROM downloads WHERE asin = ? AND status = 'downloaded'",
                (asin,),
            ).fetchone()
            return row is not None
        finally:
            conn.close()

    def get_downloaded_path(self, asin):
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT filepath FROM downloads WHERE asin = ? AND status = 'downloaded'",
                (asin,),
            ).fetchone()
            return row["filepath"] if row else None
        finally:
            conn.close()

    def get_all_downloaded(self):
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT asin, filepath FROM downloads WHERE status = 'downloaded'"
            ).fetchall()
            return {row["asin"]: row["filepath"] for row in rows}
        finally:
            conn.close()

    def mark_missing(self, asin):
        conn = self._connect()
        try:
            conn.execute(
                "UPDATE downloads SET status = 'missing' WHERE asin = ?",
                (asin,),
            )
            conn.commit()
        finally:
            conn.close()

    def validate_files(self):
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT asin, filepath FROM downloads WHERE status = 'downloaded'"
            ).fetchall()
            missing = []
            for row in rows:
                if not row["filepath"] or not Path(row["filepath"]).exists():
                    missing.append(row["asin"])
            if missing:
                conn.executemany(
                    "UPDATE downloads SET status = 'missing' WHERE asin = ?",
                    [(asin,) for asin in missing],
                )
                conn.commit()
                logger.info(f"Marked {len(missing)} downloads as missing")
            return missing
        finally:
            conn.close()

    def migrate_from_json(self, json_path):
        json_path = Path(json_path)
        if not json_path.exists():
            return

        try:
            with open(json_path, "r") as f:
                data = json.load(f)
        except (json.JSONDecodeError, IOError):
            logger.warning(f"Could not read {json_path} for migration")
            return

        asins = data.get("asins", {})
        if not asins:
            json_path.rename(json_path.with_suffix(".json.migrated"))
            return

        conn = self._connect()
        try:
            for asin, filepath in asins.items():
                conn.execute("""
                    INSERT INTO downloads (asin, filepath, status, downloaded_at)
                    VALUES (?, ?, 'downloaded', ?)
                    ON CONFLICT(asin) DO NOTHING
                """, (asin, filepath, datetime.now().isoformat()))
            conn.commit()
            logger.info(f"Migrated {len(asins)} entries from downloaded.json")
        finally:
            conn.close()

        json_path.rename(json_path.with_suffix(".json.migrated"))
