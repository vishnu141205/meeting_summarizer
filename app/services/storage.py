import json
from datetime import datetime, timezone
from typing import List

from app.database import get_connection
from app.schemas import ActionItem


def save_meeting(
    original_filename: str,
    stored_filename: str,
    transcript: str,
    summary: str,
    action_items: List[ActionItem],
) -> int:
    created_at = datetime.now(timezone.utc).isoformat()

    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO meetings (
                original_filename,
                stored_filename,
                transcript,
                summary,
                action_items_json,
                created_at
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                original_filename,
                stored_filename,
                transcript,
                summary,
                json.dumps([item.model_dump() for item in action_items]),
                created_at,
            ),
        )
        conn.commit()
        return int(cursor.lastrowid)


def get_meeting(meeting_id: int) -> dict | None:
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM meetings WHERE id = ?", (meeting_id,)).fetchone()
        if row is None:
            return None
        result = dict(row)
        result["action_items"] = json.loads(result.pop("action_items_json"))
        return result


def list_meetings(limit: int = 20) -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT id, original_filename, created_at FROM meetings ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [dict(row) for row in rows]
