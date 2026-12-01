"""Local SQLite storage for dialogue, preferences and enrolled face embeddings."""

from contextlib import contextmanager
from pathlib import Path
import sqlite3

import numpy as np


DEFAULT_PERSONALITY = "Cortese, conciso, disponibile e concreto."


class Memory:
    def __init__(self, path: Path) -> None:
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self.db() as conn:
            conn.executescript(
                """
                PRAGMA secure_delete = ON;
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY,
                    role TEXT CHECK(role IN ('user', 'assistant')) NOT NULL,
                    content TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS preferences (name TEXT PRIMARY KEY, value TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS faces (name TEXT PRIMARY KEY, embedding BLOB NOT NULL);
                """
            )

    @contextmanager
    def db(self):
        conn = sqlite3.connect(self.path, timeout=5)
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def recent(self, limit: int = 12) -> list[dict]:
        with self.db() as conn:
            rows = conn.execute("SELECT role, content FROM messages ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [{"role": role, "content": content} for role, content in reversed(rows)]

    def append(self, prompt: str, reply: str) -> None:
        with self.db() as conn:
            conn.executemany("INSERT INTO messages(role,content) VALUES (?,?)",
                             (("user", prompt), ("assistant", reply)))

    def preference(self, name: str, default: str = "") -> str:
        with self.db() as conn:
            row = conn.execute("SELECT value FROM preferences WHERE name=?", (name,)).fetchone()
        return row[0] if row is not None else default

    def save_preference(self, name: str, value: str) -> None:
        with self.db() as conn:
            conn.execute("INSERT OR REPLACE INTO preferences VALUES (?,?)", (name, value))

    def enroll_face(self, name: str, embedding: np.ndarray) -> None:
        vector = np.asarray(embedding, dtype="<f4")
        if vector.shape != (128,) or not np.isfinite(vector).all() or not name.strip() or len(name) > 60:
            raise ValueError("Il profilo deve avere un nome e un vettore facciale valido.")
        with self.db() as conn:
            conn.execute("INSERT OR REPLACE INTO faces VALUES (?,?)", (name.strip(), vector.tobytes()))

    def faces(self) -> dict[str, np.ndarray]:
        with self.db() as conn:
            rows = conn.execute("SELECT name,embedding FROM faces ORDER BY name").fetchall()
        return {name: np.frombuffer(embedding, dtype="<f4") for name, embedding in rows}

    def clear_faces(self) -> None:
        with self.db() as conn:
            conn.execute("PRAGMA secure_delete = ON")
            conn.execute("DELETE FROM faces")

    def clear_conversation(self) -> None:
        with self.db() as conn:
            conn.execute("PRAGMA secure_delete = ON")
            conn.execute("DELETE FROM messages")
