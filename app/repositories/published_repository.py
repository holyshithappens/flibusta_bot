"""
Репозиторий для работы с опубликованными на telegra.ph книгами (SQLite).

БД: FlibustaPublished.sqlite
Таблица: PublishedBooks
"""

from typing import Any, Dict, List, Optional, cast

from ..constants import FLIBUSTA_DB_PUBLISHED_PATH
from .base_sqlite import BaseSQLiteRepository


class PublishedBooksRepository(BaseSQLiteRepository):
    """Хранит соответствие book_id -> опубликованная страница telegra.ph.

    Таблица PublishedBooks (минимальная, без дублирования метаданных книги):
        book_id          INTEGER PRIMARY KEY
        first_page_url   TEXT NOT NULL
        first_page_path  TEXT NOT NULL
        page_paths_json  TEXT    -- JSON-массив путей всех страниц
        page_count       INTEGER
        created_at       TEXT
        last_checked_at  TEXT
    """

    def __init__(self, db_path: str = FLIBUSTA_DB_PUBLISHED_PATH):
        super().__init__(db_path)

    def _init_schema(self) -> None:
        schema_sql = """
        CREATE TABLE IF NOT EXISTS PublishedBooks (
            book_id INTEGER PRIMARY KEY,
            first_page_url TEXT NOT NULL,
            first_page_path TEXT NOT NULL,
            page_paths_json TEXT,
            page_count INTEGER,
            created_at TEXT,
            last_checked_at TEXT
        );

        CREATE INDEX IF NOT EXISTS idx_published_created_at
            ON PublishedBooks(created_at);
        """
        with self.get_connection() as conn:
            conn.executescript(schema_sql)

    def list_ids(self) -> List[int]:
        """Возвращает book_id всех опубликованных книг (created_at DESC)."""
        rows = cast(List[Any], self.execute_query("SELECT book_id FROM PublishedBooks ORDER BY created_at DESC"))
        return [row["book_id"] for row in rows]

    def get(self, book_id: int) -> Optional[Dict[str, Any]]:
        """Возвращает запись по book_id или None."""
        row = cast(
            Optional[Any],
            self.execute_query(
                "SELECT * FROM PublishedBooks WHERE book_id = ?",
                (book_id,),
                fetch_one=True,
            ),
        )
        return dict(row) if row else None

    def upsert(self, row: Dict[str, Any]) -> None:
        """Вставляет или обновляет запись (created_at сохраняется при обновлении)."""
        query = """
        INSERT INTO PublishedBooks (
            book_id, first_page_url, first_page_path,
            page_paths_json, page_count, created_at, last_checked_at
        ) VALUES (:book_id, :first_page_url, :first_page_path,
                  :page_paths_json, :page_count, :created_at, :last_checked_at)
        ON CONFLICT(book_id) DO UPDATE SET
            first_page_url = excluded.first_page_url,
            first_page_path = excluded.first_page_path,
            page_paths_json = excluded.page_paths_json,
            page_count = excluded.page_count,
            last_checked_at = excluded.last_checked_at
        """
        params = {
            "book_id": row["book_id"],
            "first_page_url": row["first_page_url"],
            "first_page_path": row["first_page_path"],
            "page_paths_json": row.get("page_paths_json"),
            "page_count": row.get("page_count"),
            "created_at": row.get("created_at"),
            "last_checked_at": row.get("last_checked_at"),
        }
        self.execute_update(query, params)

    def delete(self, book_id: int) -> None:
        """Удаляет запись по book_id."""
        self.execute_update("DELETE FROM PublishedBooks WHERE book_id = ?", (book_id,))

    def mark_checked(self, book_id: int, ts: str) -> None:
        """Обновляет время последней проверки доступности страницы."""
        self.execute_update(
            "UPDATE PublishedBooks SET last_checked_at = ? WHERE book_id = ?",
            (ts, book_id),
        )
