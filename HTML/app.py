from __future__ import annotations

import json
import sqlite3
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import parse_qs, urlparse


BASE_DIR = Path(__file__).resolve().parent
DATABASE_PATH = BASE_DIR / "todo.db"
HOST = "127.0.0.1"
PORT = 8000


def get_db() -> sqlite3.Connection:
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def parse_iso_date(value: str) -> date:
    return date.fromisoformat(value)


def day_name_for(task_date: date) -> str:
    return task_date.strftime("%A")


def recurrence_description(recurrence_type: str, recurrence_every: int, recurrence_count: int) -> str:
    if recurrence_type == "none" or recurrence_count <= 1:
        return "Once"

    unit = "day" if recurrence_type == "daily" else "week"
    unit_label = unit if recurrence_every == 1 else f"{unit}s"
    return f"Every {recurrence_every} {unit_label}, {recurrence_count} times"


def current_date_value() -> str:
    return date.today().isoformat()


def serialize_task(row: sqlite3.Row) -> dict:
    task = dict(row)
    task["is_done"] = bool(task["is_done"])
    task["recurrence_type"] = task.get("recurrence_type", "none")
    task["recurrence_every"] = int(task.get("recurrence_every", 1))
    task["recurrence_count"] = int(task.get("recurrence_count", 1))
    task["recurrence_label"] = recurrence_description(
        task["recurrence_type"], task["recurrence_every"], task["recurrence_count"]
    )
    return task


def ensure_column(connection: sqlite3.Connection, table_name: str, column_name: str, definition: str) -> None:
    columns = {row["name"] for row in connection.execute(f"PRAGMA table_info({table_name})")}
    if column_name not in columns:
        connection.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {definition}")


def expansion_dates(start_date: date, recurrence_type: str, recurrence_every: int, recurrence_count: int) -> list[date]:
    if recurrence_type == "none" or recurrence_count <= 1:
        return [start_date]

    step_days = recurrence_every if recurrence_type == "daily" else recurrence_every * 7
    return [start_date + timedelta(days=step_days * index) for index in range(recurrence_count)]


def archive_expired_tasks(connection: sqlite3.Connection) -> int:
    today_value = current_date_value()
    expired_rows = connection.execute(
        """
        SELECT id, task_date, day_name, title, is_done, recurrence_type, recurrence_every, recurrence_count
        FROM tasks
        WHERE task_date < ?
        ORDER BY task_date ASC, id ASC
        """,
        (today_value,),
    ).fetchall()

    if not expired_rows:
        return 0

    for row in expired_rows:
        connection.execute(
            """
            INSERT INTO archive_tasks (
                original_task_id,
                task_date,
                day_name,
                title,
                is_done,
                recurrence_type,
                recurrence_every,
                recurrence_count
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                row["id"],
                row["task_date"],
                row["day_name"],
                row["title"],
                row["is_done"],
                row["recurrence_type"],
                row["recurrence_every"],
                row["recurrence_count"],
            ),
        )

    connection.execute("DELETE FROM tasks WHERE task_date < ?", (today_value,))
    return len(expired_rows)


def init_db() -> None:
    with get_db() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_date TEXT NOT NULL,
                day_name TEXT NOT NULL,
                title TEXT NOT NULL,
                is_done INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS archive_tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                original_task_id INTEGER NOT NULL,
                task_date TEXT NOT NULL,
                day_name TEXT NOT NULL,
                title TEXT NOT NULL,
                is_done INTEGER NOT NULL,
                recurrence_type TEXT NOT NULL DEFAULT 'none',
                recurrence_every INTEGER NOT NULL DEFAULT 1,
                recurrence_count INTEGER NOT NULL DEFAULT 1,
                archived_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        ensure_column(connection, "tasks", "recurrence_type", "TEXT NOT NULL DEFAULT 'none'")
        ensure_column(connection, "tasks", "recurrence_every", "INTEGER NOT NULL DEFAULT 1")
        ensure_column(connection, "tasks", "recurrence_count", "INTEGER NOT NULL DEFAULT 1")
        archive_expired_tasks(connection)


class PlannerHandler(BaseHTTPRequestHandler):
    def _send_json(self, payload, status=HTTPStatus.OK):
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _send_text(self, payload: str, content_type: str, status=HTTPStatus.OK):
        data = payload.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _read_json(self):
        content_length = int(self.headers.get("Content-Length", "0"))
        if content_length <= 0:
            return {}
        raw = self.rfile.read(content_length).decode("utf-8")
        return json.loads(raw or "{}")

    def _read_file(self, relative_path: str) -> tuple[str, str] | None:
        file_path = BASE_DIR / relative_path.lstrip("/")
        if not file_path.exists() or not file_path.is_file():
            return None

        if file_path.suffix == ".html":
            return file_path.read_text(encoding="utf-8"), "text/html"
        if file_path.suffix == ".css":
            return file_path.read_text(encoding="utf-8"), "text/css"
        if file_path.suffix == ".js":
            return file_path.read_text(encoding="utf-8"), "application/javascript"
        return file_path.read_text(encoding="utf-8"), "text/plain"

    def do_GET(self):
        parsed = urlparse(self.path)

        if parsed.path == "/":
            with get_db() as connection:
                archive_expired_tasks(connection)
            file_data = self._read_file("templates/index.html")
            if file_data is None:
                self.send_error(HTTPStatus.NOT_FOUND, "index page not found")
                return
            self._send_text(file_data[0], file_data[1])
            return

        if parsed.path.startswith("/static/"):
            file_data = self._read_file(parsed.path)
            if file_data is None:
                self.send_error(HTTPStatus.NOT_FOUND, "static file not found")
                return
            self._send_text(file_data[0], file_data[1])
            return

        if parsed.path == "/api/archive/tasks":
            query = parse_qs(parsed.query)
            day_name = query.get("day", [""])[0]
            task_date = query.get("date", [""])[0]

            with get_db() as connection:
                archive_expired_tasks(connection)
                if task_date:
                    rows = connection.execute(
                        """
                        SELECT id, original_task_id, task_date, day_name, title, is_done, recurrence_type, recurrence_every, recurrence_count, archived_at
                        FROM archive_tasks
                        WHERE task_date = ?
                        ORDER BY task_date DESC, id DESC
                        """,
                        (task_date,),
                    ).fetchall()
                elif day_name:
                    rows = connection.execute(
                        """
                        SELECT id, original_task_id, task_date, day_name, title, is_done, recurrence_type, recurrence_every, recurrence_count, archived_at
                        FROM archive_tasks
                        WHERE day_name = ?
                        ORDER BY task_date DESC, id DESC
                        """,
                        (day_name,),
                    ).fetchall()
                else:
                    rows = connection.execute(
                        """
                        SELECT id, original_task_id, task_date, day_name, title, is_done, recurrence_type, recurrence_every, recurrence_count, archived_at
                        FROM archive_tasks
                        ORDER BY task_date DESC, id DESC
                        """
                    ).fetchall()

            tasks = [serialize_task(row) | {"original_task_id": row["original_task_id"], "archived_at": row["archived_at"]} for row in rows]
            self._send_json(tasks)
            return

        if parsed.path == "/api/tasks":
            query = parse_qs(parsed.query)
            task_date = query.get("date", [""])[0]

            with get_db() as connection:
                archive_expired_tasks(connection)
                if task_date:
                    rows = connection.execute(
                        """
                        SELECT id, task_date, day_name, title, is_done, recurrence_type, recurrence_every, recurrence_count
                        FROM tasks
                        WHERE task_date = ?
                        ORDER BY id DESC
                        """,
                        (task_date,),
                    ).fetchall()
                else:
                    rows = connection.execute(
                        """
                        SELECT id, task_date, day_name, title, is_done, recurrence_type, recurrence_every, recurrence_count
                        FROM tasks
                        ORDER BY task_date DESC, id DESC
                        """
                    ).fetchall()

            tasks = [serialize_task(row) for row in rows]
            self._send_json(tasks)
            return

        self.send_error(HTTPStatus.NOT_FOUND, "not found")

    def do_POST(self):
        if self.path != "/api/tasks":
            self.send_error(HTTPStatus.NOT_FOUND, "not found")
            return

        try:
            payload = self._read_json()
        except json.JSONDecodeError:
            self._send_json({"error": "invalid JSON"}, HTTPStatus.BAD_REQUEST)
            return

        task_date = str(payload.get("date", "")).strip()
        title = str(payload.get("title", "")).strip()
        recurrence_type = str(payload.get("recurrence_type", "none")).strip().lower()

        try:
            recurrence_every = int(payload.get("recurrence_every", 1) or 1)
            recurrence_count = int(payload.get("recurrence_count", 1) or 1)
        except (TypeError, ValueError):
            self._send_json({"error": "recurrence_every and recurrence_count must be numbers"}, HTTPStatus.BAD_REQUEST)
            return

        if recurrence_type not in {"none", "daily", "weekly"}:
            self._send_json({"error": "recurrence_type must be none, daily, or weekly"}, HTTPStatus.BAD_REQUEST)
            return

        recurrence_every = max(recurrence_every, 1)
        recurrence_count = max(recurrence_count, 1)

        if not task_date or not title:
            self._send_json(
                {"error": "date and title are required"},
                HTTPStatus.BAD_REQUEST,
            )
            return

        try:
            start_date = parse_iso_date(task_date)
        except ValueError:
            self._send_json({"error": "date must be in YYYY-MM-DD format"}, HTTPStatus.BAD_REQUEST)
            return

        if recurrence_type == "none":
            recurrence_count = 1

        created_tasks = []
        for occurrence_date in expansion_dates(start_date, recurrence_type, recurrence_every, recurrence_count):
            with get_db() as connection:
                archive_expired_tasks(connection)
                cursor = connection.execute(
                    """
                    INSERT INTO tasks (task_date, day_name, title, is_done, recurrence_type, recurrence_every, recurrence_count)
                    VALUES (?, ?, ?, 0, ?, ?, ?)
                    """,
                    (
                        occurrence_date.isoformat(),
                        day_name_for(occurrence_date),
                        title,
                        recurrence_type,
                        recurrence_every,
                        recurrence_count,
                    ),
                )
                task_id = cursor.lastrowid
                row = connection.execute(
                    """
                    SELECT id, task_date, day_name, title, is_done, recurrence_type, recurrence_every, recurrence_count
                    FROM tasks
                    WHERE id = ?
                    """,
                    (task_id,),
                ).fetchone()
                if occurrence_date.isoformat() < current_date_value():
                    archive_expired_tasks(connection)

            created_tasks.append(serialize_task(row))

        self._send_json({"created": created_tasks}, HTTPStatus.CREATED)

    def do_PATCH(self):
        if not self.path.startswith("/api/tasks/"):
            self.send_error(HTTPStatus.NOT_FOUND, "not found")
            return

        try:
            task_id = int(self.path.rsplit("/", 1)[-1])
        except ValueError:
            self.send_error(HTTPStatus.BAD_REQUEST, "invalid task id")
            return

        try:
            payload = self._read_json()
        except json.JSONDecodeError:
            self._send_json({"error": "invalid JSON"}, HTTPStatus.BAD_REQUEST)
            return

        updates = {}

        if "title" in payload:
            title = str(payload.get("title", "")).strip()
            if not title:
                self._send_json({"error": "title cannot be empty"}, HTTPStatus.BAD_REQUEST)
                return
            updates["title"] = title

        if "date" in payload:
            task_date = str(payload.get("date", "")).strip()
            try:
                parsed_date = parse_iso_date(task_date)
            except ValueError:
                self._send_json({"error": "date must be in YYYY-MM-DD format"}, HTTPStatus.BAD_REQUEST)
                return
            updates["task_date"] = parsed_date.isoformat()
            updates["day_name"] = day_name_for(parsed_date)

        if "is_done" in payload:
            is_done = payload.get("is_done")
            if not isinstance(is_done, bool):
                self._send_json({"error": "is_done must be true or false"}, HTTPStatus.BAD_REQUEST)
                return
            updates["is_done"] = 1 if is_done else 0

        if "recurrence_type" in payload:
            recurrence_type = str(payload.get("recurrence_type", "none")).strip().lower()
            if recurrence_type not in {"none", "daily", "weekly"}:
                self._send_json({"error": "recurrence_type must be none, daily, or weekly"}, HTTPStatus.BAD_REQUEST)
                return
            updates["recurrence_type"] = recurrence_type

        if "recurrence_every" in payload:
            try:
                recurrence_every = max(int(payload.get("recurrence_every", 1) or 1), 1)
            except (TypeError, ValueError):
                self._send_json({"error": "recurrence_every must be a number"}, HTTPStatus.BAD_REQUEST)
                return
            updates["recurrence_every"] = recurrence_every

        if "recurrence_count" in payload:
            try:
                recurrence_count = max(int(payload.get("recurrence_count", 1) or 1), 1)
            except (TypeError, ValueError):
                self._send_json({"error": "recurrence_count must be a number"}, HTTPStatus.BAD_REQUEST)
                return
            updates["recurrence_count"] = recurrence_count

        if not updates:
            self._send_json({"error": "no updates supplied"}, HTTPStatus.BAD_REQUEST)
            return

        with get_db() as connection:
            archive_expired_tasks(connection)
            existing = connection.execute(
                "SELECT id, task_date, day_name, title, is_done, recurrence_type, recurrence_every, recurrence_count FROM tasks WHERE id = ?",
                (task_id,),
            ).fetchone()
            if existing is None:
                self._send_json({"error": "task not found"}, HTTPStatus.NOT_FOUND)
                return

            if "recurrence_type" in updates and updates["recurrence_type"] == "none":
                updates.setdefault("recurrence_every", 1)
                updates.setdefault("recurrence_count", 1)

            assignments = ", ".join(f"{column} = ?" for column in updates)
            connection.execute(
                f"UPDATE tasks SET {assignments} WHERE id = ?",
                [*updates.values(), task_id],
            )
            row = connection.execute(
                """
                SELECT id, task_date, day_name, title, is_done, recurrence_type, recurrence_every, recurrence_count
                FROM tasks
                WHERE id = ?
                """,
                (task_id,),
            ).fetchone()

        self._send_json(serialize_task(row))

    def do_DELETE(self):
        if not self.path.startswith("/api/tasks/"):
            self.send_error(HTTPStatus.NOT_FOUND, "not found")
            return

        try:
            task_id = int(self.path.rsplit("/", 1)[-1])
        except ValueError:
            self.send_error(HTTPStatus.BAD_REQUEST, "invalid task id")
            return

        with get_db() as connection:
            archive_expired_tasks(connection)
            cursor = connection.execute("DELETE FROM tasks WHERE id = ?", (task_id,))

        if cursor.rowcount == 0:
            self._send_json({"error": "task not found"}, HTTPStatus.NOT_FOUND)
            return

        self._send_json({"deleted": True})


def main() -> None:
    init_db()
    server = ThreadingHTTPServer((HOST, PORT), PlannerHandler)
    print(f"Daily planner running at http://{HOST}:{PORT}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down...")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()