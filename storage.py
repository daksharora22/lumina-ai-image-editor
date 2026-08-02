from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image

from .search import rank_assets


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class LibraryStore:
    def __init__(self, data_dir: Path):
        self.data_dir = Path(data_dir)
        self.images_dir = self.data_dir / "images"
        self.db_path = self.data_dir / "lumina.db"
        self.images_dir.mkdir(parents=True, exist_ok=True)
        self._initialize()

    @contextmanager
    def connect(self):
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def _initialize(self) -> None:
        with self.connect() as connection:
            connection.executescript("""
                CREATE TABLE IF NOT EXISTS assets (
                    id TEXT PRIMARY KEY, original_filename TEXT NOT NULL, title TEXT NOT NULL,
                    caption TEXT NOT NULL, tags TEXT NOT NULL DEFAULT '[]',
                    dominant_colors TEXT NOT NULL DEFAULT '[]', embedding TEXT,
                    width INTEGER NOT NULL, height INTEGER NOT NULL, current_version_id TEXT,
                    created_at TEXT NOT NULL, updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS versions (
                    id TEXT PRIMARY KEY, asset_id TEXT NOT NULL, version_number INTEGER NOT NULL,
                    file_path TEXT NOT NULL, edit_prompt TEXT NOT NULL, operation TEXT NOT NULL,
                    model_note TEXT NOT NULL DEFAULT '', caption TEXT NOT NULL DEFAULT '',
                    tags TEXT NOT NULL DEFAULT '[]', dominant_colors TEXT NOT NULL DEFAULT '[]',
                    embedding TEXT, width INTEGER, height INTEGER, created_at TEXT NOT NULL,
                    FOREIGN KEY(asset_id) REFERENCES assets(id) ON DELETE CASCADE,
                    UNIQUE(asset_id, version_number)
                );
                CREATE INDEX IF NOT EXISTS idx_versions_asset ON versions(asset_id, version_number DESC);
            """)
            existing = {row["name"] for row in connection.execute("PRAGMA table_info(versions)")}
            migrations = {
                "caption": "ALTER TABLE versions ADD COLUMN caption TEXT NOT NULL DEFAULT ''",
                "tags": "ALTER TABLE versions ADD COLUMN tags TEXT NOT NULL DEFAULT '[]'",
                "dominant_colors": "ALTER TABLE versions ADD COLUMN dominant_colors TEXT NOT NULL DEFAULT '[]'",
                "embedding": "ALTER TABLE versions ADD COLUMN embedding TEXT",
                "width": "ALTER TABLE versions ADD COLUMN width INTEGER",
                "height": "ALTER TABLE versions ADD COLUMN height INTEGER",
            }
            for column, statement in migrations.items():
                if column not in existing:
                    connection.execute(statement)

    def create_asset(self, image: Image.Image, original_filename: str, title: str, caption: str,
                     tags: list[str], dominant_colors: list[str], embedding: list[float] | None) -> dict:
        asset_id, version_id = uuid.uuid4().hex, uuid.uuid4().hex
        relative_path = Path("images") / asset_id / "v001.png"
        absolute_path = self.data_dir / relative_path
        absolute_path.parent.mkdir(parents=True, exist_ok=True)
        image.convert("RGB").save(absolute_path, "PNG", optimize=True)
        timestamp = utc_now()
        with self.connect() as connection:
            connection.execute("""
                INSERT INTO assets (id, original_filename, title, caption, tags, dominant_colors,
                    embedding, width, height, current_version_id, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (asset_id, original_filename, title, caption, json.dumps(tags), json.dumps(dominant_colors),
                  json.dumps(embedding) if embedding else None, image.width, image.height,
                  version_id, timestamp, timestamp))
            connection.execute("""
                INSERT INTO versions (id, asset_id, version_number, file_path, edit_prompt,
                    operation, model_note, caption, tags, dominant_colors, embedding,
                    width, height, created_at)
                VALUES (?, ?, 1, ?, '', 'Original', '', ?, ?, ?, ?, ?, ?, ?)
            """, (version_id, asset_id, relative_path.as_posix(), caption, json.dumps(tags),
                  json.dumps(dominant_colors), json.dumps(embedding) if embedding else None,
                  image.width, image.height, timestamp))
        return self.get_asset(asset_id)

    def add_version(self, asset_id: str, image: Image.Image, edit_prompt: str, operation: str,
                    caption: str, tags: list[str], dominant_colors: list[str],
                    embedding: list[float] | None, model_note: str = "") -> dict:
        with self.connect() as connection:
            row = connection.execute(
                "SELECT COALESCE(MAX(version_number), 0) + 1 AS next_number FROM versions WHERE asset_id = ?",
                (asset_id,),
            ).fetchone()
            version_number, version_id = int(row["next_number"]), uuid.uuid4().hex
            relative_path = Path("images") / asset_id / f"v{version_number:03d}.png"
            image.convert("RGB").save(self.data_dir / relative_path, "PNG", optimize=True)
            timestamp = utc_now()
            connection.execute("""
                INSERT INTO versions (id, asset_id, version_number, file_path, edit_prompt,
                    operation, model_note, caption, tags, dominant_colors, embedding,
                    width, height, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (version_id, asset_id, version_number, relative_path.as_posix(), edit_prompt,
                  operation, model_note, caption, json.dumps(tags), json.dumps(dominant_colors),
                  json.dumps(embedding) if embedding else None, image.width, image.height, timestamp))
            connection.execute("""
                UPDATE assets SET caption = ?, tags = ?, dominant_colors = ?, embedding = ?,
                    width = ?, height = ?, current_version_id = ?, updated_at = ? WHERE id = ?
            """, (caption, json.dumps(tags), json.dumps(dominant_colors),
                  json.dumps(embedding) if embedding else None, image.width, image.height,
                  version_id, timestamp, asset_id))
        return self.get_asset(asset_id)

    def restore_version(self, asset_id: str, version_id: str) -> None:
        with self.connect() as connection:
            version = connection.execute("""
                SELECT id, caption, tags, dominant_colors, embedding, width, height
                FROM versions WHERE id = ? AND asset_id = ?
            """, (version_id, asset_id)).fetchone()
            if not version:
                raise ValueError("Version does not belong to this image.")
            connection.execute("""
                UPDATE assets SET current_version_id = ?, caption = ?, tags = ?,
                    dominant_colors = ?, embedding = ?, width = COALESCE(?, width),
                    height = COALESCE(?, height), updated_at = ? WHERE id = ?
            """, (version_id, version["caption"], version["tags"], version["dominant_colors"],
                  version["embedding"], version["width"], version["height"], utc_now(), asset_id))

    def get_asset(self, asset_id: str | None) -> dict | None:
        if not asset_id:
            return None
        with self.connect() as connection:
            row = connection.execute("""
                SELECT a.*, v.version_number AS current_version_number, v.file_path
                FROM assets a JOIN versions v ON v.id = a.current_version_id WHERE a.id = ?
            """, (asset_id,)).fetchone()
        return self._asset_dict(row) if row else None

    def list_assets(self) -> list[dict]:
        with self.connect() as connection:
            rows = connection.execute("""
                SELECT a.*, v.version_number AS current_version_number, v.file_path
                FROM assets a JOIN versions v ON v.id = a.current_version_id ORDER BY a.updated_at DESC
            """).fetchall()
        return [self._asset_dict(row) for row in rows]

    def search_assets(self, query: str, query_embedding: list[float] | None) -> list[dict]:
        return rank_assets(self.list_assets(), query, query_embedding)

    def search_index_stats(self) -> dict:
        with self.connect() as connection:
            row = connection.execute("""
                SELECT COUNT(*) AS total,
                    SUM(CASE WHEN embedding IS NOT NULL THEN 1 ELSE 0 END) AS indexed
                FROM assets
            """).fetchone()
        total = int(row["total"] or 0)
        indexed = int(row["indexed"] or 0)
        return {"total": total, "indexed": indexed, "missing": total - indexed}

    def list_assets_missing_embeddings(self) -> list[dict]:
        return [asset for asset in self.list_assets() if not asset["embedding"]]

    def update_asset_embedding(self, asset_id: str, embedding: list[float]) -> None:
        if not embedding:
            raise ValueError("A non-empty embedding vector is required.")
        serialized = json.dumps(embedding)
        with self.connect() as connection:
            asset = connection.execute(
                "SELECT current_version_id FROM assets WHERE id = ?",
                (asset_id,),
            ).fetchone()
            if not asset:
                raise ValueError("Image not found.")
            connection.execute(
                "UPDATE assets SET embedding = ?, updated_at = ? WHERE id = ?",
                (serialized, utc_now(), asset_id),
            )
            connection.execute(
                "UPDATE versions SET embedding = ? WHERE id = ?",
                (serialized, asset["current_version_id"]),
            )
    def list_versions(self, asset_id: str) -> list[dict]:
        with self.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM versions WHERE asset_id = ? ORDER BY version_number DESC",
                (asset_id,),
            ).fetchall()
        return [self._version_dict(row) for row in rows]

    def count_versions(self) -> int:
        with self.connect() as connection:
            return int(connection.execute("SELECT COUNT(*) FROM versions").fetchone()[0])

    def current_image_path(self, asset_id: str) -> Path:
        asset = self.get_asset(asset_id)
        if not asset:
            raise ValueError("Image not found.")
        return self.resolve_path(asset["file_path"])

    def asset_image_path(self, asset: dict) -> Path:
        return self.resolve_path(asset["file_path"])

    def resolve_path(self, relative_path: str) -> Path:
        path = (self.data_dir / relative_path).resolve()
        if self.data_dir.resolve() not in path.parents:
            raise ValueError("Invalid library path.")
        return path

    def formatted_storage_size(self) -> str:
        size = sum(path.stat().st_size for path in self.images_dir.rglob("*") if path.is_file())
        if size < 1024 * 1024:
            return f"{size / 1024:.0f} KB"
        if size < 1024 * 1024 * 1024:
            return f"{size / 1024 / 1024:.1f} MB"
        return f"{size / 1024 / 1024 / 1024:.1f} GB"

    @staticmethod
    def _asset_dict(row: sqlite3.Row) -> dict:
        asset = dict(row)
        asset["tags"] = json.loads(asset["tags"] or "[]")
        asset["dominant_colors"] = json.loads(asset["dominant_colors"] or "[]")
        asset["embedding"] = json.loads(asset["embedding"]) if asset["embedding"] else None
        asset["updated_at_human"] = LibraryStore._human_time(asset["updated_at"])
        return asset

    @staticmethod
    def _version_dict(row: sqlite3.Row) -> dict:
        version = dict(row)
        version["tags"] = json.loads(version.get("tags") or "[]")
        version["dominant_colors"] = json.loads(version.get("dominant_colors") or "[]")
        version["embedding"] = json.loads(version["embedding"]) if version.get("embedding") else None
        version["created_at_human"] = LibraryStore._human_time(version["created_at"])
        return version

    @staticmethod
    def _human_time(value: str) -> str:
        timestamp = datetime.fromisoformat(value).astimezone()
        if timestamp.date() == datetime.now().astimezone().date():
            return f"today at {timestamp.strftime('%H:%M')}"
        return timestamp.strftime("%d %b %Y")


