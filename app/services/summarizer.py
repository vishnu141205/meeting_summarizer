import json
from typing import List

import requests

from app.config import OLLAMA_BASE_URL, OLLAMA_MODEL
from app.schemas import ActionItem


class Summarizer:
    def __init__(self) -> None:
        self.base_url = OLLAMA_BASE_URL.rstrip("/")
        self.model = OLLAMA_MODEL

    def summarize(self, transcript: str) -> tuple[str, List[ActionItem]]:
        prompt = (
            "You are an expert meeting assistant. "
            "Given a transcript, produce output in strict JSON with this schema:\n"
            "{\n"
            '  "summary": "string markdown with sections: Overview, Key Decisions, Risks, Open Questions",\n'
            '  "action_items": [\n'
            '    {"task": "string", "owner": "string", "due_date": "string"}\n'
            "  ]\n"
            "}\n\n"
            "Transcript:\n"
            f"{transcript}\n"
        )

        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "format": "json",
            "options": {"temperature": 0.2},
        }

        response = requests.post(f"{self.base_url}/api/generate", json=payload, timeout=180)
        response.raise_for_status()
        raw = response.json().get("response", "")

        parsed = json.loads(raw)
        summary = parsed.get("summary", "Summary unavailable.").strip()
        raw_items = parsed.get("action_items", [])

        action_items: List[ActionItem] = []
        for item in raw_items:
            if not isinstance(item, dict):
                continue
            task = str(item.get("task", "")).strip()
            if not task:
                continue
            action_items.append(
                ActionItem(
                    task=task,
                    owner=str(item.get("owner", "Unassigned")).strip() or "Unassigned",
                    due_date=str(item.get("due_date", "Not specified")).strip() or "Not specified",
                )
            )

        if not action_items:
            action_items = [ActionItem(task="No explicit action items extracted.")]

        return summary, action_items
