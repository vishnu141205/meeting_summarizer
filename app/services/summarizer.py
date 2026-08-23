import json
import re
from typing import List

import requests

from app.config import OLLAMA_BASE_URL, OLLAMA_MODEL
from app.schemas import ActionItem


class Summarizer:
    def __init__(self) -> None:
        self.base_url = OLLAMA_BASE_URL.rstrip("/")
        self.model = self._resolve_model()

    def _resolve_model(self) -> str:
        try:
            response = requests.get(f"{self.base_url}/api/tags", timeout=10)
            response.raise_for_status()
            payload = response.json()
            models = payload.get("models", [])

            available = [str(item.get("name", "")).strip() for item in models if isinstance(item, dict)]
            if OLLAMA_MODEL in available:
                return OLLAMA_MODEL

            for item in models:
                if not isinstance(item, dict):
                    continue
                capabilities = item.get("capabilities", [])
                if "completion" in capabilities:
                    name = str(item.get("name", "")).strip()
                    if name:
                        return name
        except requests.RequestException:
            pass

        return OLLAMA_MODEL

    def summarize(self, transcript: str) -> tuple[str, List[ActionItem]]:
        normalized_transcript = self._normalize_whitespace(transcript)
        prompt = (
            "You are an expert meeting assistant. "
            "Use ONLY information explicitly present in the transcript. "
            "The transcript is in English. Write the summary and action-item values in clear English. "
            "Keep the JSON property names in English. "
            "Do not invent owners, dates, tasks, decisions, or risks. "
            "If details are missing, clearly say they are not specified. "
            "Return strict JSON only with this schema:\n"
            "{\n"
            '  "summary": "string markdown with sections: Overview, Key Decisions, Risks, Open Questions",\n'
            '  "action_items": [\n'
            '    {"task": "string", "owner": "string", "due_date": "string"}\n'
            "  ]\n"
            "}\n"
            "Rules for action_items:\n"
            "1) Include an item only when transcript has a clear commitment/task.\n"
            "2) Set owner to exact person/role from transcript only if explicitly assigned; otherwise use 'Unassigned'.\n"
            "3) Set due_date only when explicit in transcript; otherwise use 'Not specified'.\n"
            "4) If no clear tasks, return an empty array.\n\n"
            "Transcript:\n"
            f"{normalized_transcript}\n"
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

        parsed = self._parse_json_response(raw)
        summary = self._normalize_summary(parsed.get("summary", ""), normalized_transcript)
        raw_items = parsed.get("action_items", [])

        action_items: List[ActionItem] = []
        for item in raw_items:
            if not isinstance(item, dict):
                continue
            task = str(item.get("task", "")).strip()
            if not task or self._is_low_value_task(task):
                continue

            if not self._is_task_grounded(task, normalized_transcript):
                continue

            owner = self._normalize_owner(str(item.get("owner", "")).strip(), normalized_transcript)
            due_date = self._normalize_due_date(str(item.get("due_date", "")).strip(), normalized_transcript)

            action_items.append(
                ActionItem(
                    task=task,
                    owner=owner,
                    due_date=due_date,
                )
            )

        if not action_items:
            action_items = self._extract_transcript_action_items(normalized_transcript)

        if not action_items:
            action_items = [ActionItem(task="No explicit action items found in transcript.")]

        return summary, action_items

    def _parse_json_response(self, raw: str) -> dict:
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass

        start = raw.find("{")
        end = raw.rfind("}")
        if start != -1 and end != -1 and end > start:
            candidate = raw[start : end + 1]
            parsed = json.loads(candidate)
            if isinstance(parsed, dict):
                return parsed

        raise json.JSONDecodeError("Invalid JSON response", raw, 0)

    def _normalize_whitespace(self, text: str) -> str:
        return re.sub(r"\s+", " ", text).strip()

    def _normalize_summary(self, summary: str, transcript: str) -> str:
        if isinstance(summary, dict):
            sections = []
            for name in ["Overview", "Key Decisions", "Risks", "Open Questions"]:
                value = summary.get(name) or summary.get(name.lower())
                if isinstance(value, list):
                    value = "\n".join(f"- {item}" for item in value)
                if value:
                    sections.append(f"{name}:\n{value}")
            summary = "\n\n".join(sections)
        elif not isinstance(summary, str):
            summary = ""

        cleaned = self._normalize_whitespace(summary)
        if not cleaned or self._looks_placeholder(cleaned):
            return self._fallback_summary(transcript)

        required_sections = ["Overview", "Key Decisions", "Risks", "Open Questions"]
        if all(section.lower() in cleaned.lower() for section in required_sections) and "\n" in cleaned:
            return cleaned

        return self._fallback_summary(transcript)

    def _looks_placeholder(self, text: str) -> bool:
        placeholders = [
            "currently being generated",
            "provide more details",
            "wait for further instructions",
            "summary unavailable",
            "string markdown with sections",
        ]
        lowered = text.lower()
        return any(phrase in lowered for phrase in placeholders)

    def _fallback_summary(self, transcript: str) -> str:
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", transcript) if s.strip()]
        overview = sentences[0] if sentences else "No usable transcript content detected."

        decisions = [
            s
            for s in sentences
            if re.search(r"\b(decide|decision|approved|finalized|agree|agreed)\b", s, flags=re.IGNORECASE)
        ]
        risks = [
            s
            for s in sentences
            if re.search(r"\b(risk|issue|blocker|delay|concern)\b", s, flags=re.IGNORECASE)
        ]
        questions = [s for s in sentences if "?" in s]

        decisions_text = "\n".join(f"- {d}" for d in decisions) or "- No clear decisions stated in transcript."
        risks_text = "\n".join(f"- {r}" for r in risks) or "- No explicit risks mentioned in transcript."
        questions_text = "\n".join(f"- {q}" for q in questions) or "- No explicit open questions captured."

        return (
            f"Overview: {overview}\n\n"
            f"Key Decisions:\n{decisions_text}\n\n"
            f"Risks:\n{risks_text}\n\n"
            f"Open Questions:\n{questions_text}"
        )

    def _is_low_value_task(self, task: str) -> bool:
        patterns = [
            r"generate the summary",
            r"summary section",
            r"provide more details",
            r"wait for further instructions",
            r"summarize the transcript",
        ]
        lowered = task.lower()
        return any(re.search(pattern, lowered) for pattern in patterns)

    def _is_task_grounded(self, task: str, transcript: str) -> bool:
        transcript_lower = transcript.lower()
        task_tokens = re.findall(r"\S+", task.lower())
        if not task_tokens:
            return False

        stop_words = {
            "about",
            "after",
            "before",
            "there",
            "their",
            "should",
            "would",
            "could",
            "please",
            "meeting",
            "project",
        }
        significant = [token for token in task_tokens if token not in stop_words]
        if not significant:
            return False

        matches = sum(1 for token in significant if token in transcript_lower)
        has_action_cue = self._transcript_has_action_cues(transcript_lower)
        return (has_action_cue and matches >= 2) or (matches / len(significant)) >= 0.5

    def _transcript_has_action_cues(self, transcript_lower: str) -> bool:
        cues = [
            r"\bwill\b",
            r"\bneed to\b",
            r"\bshould\b",
            r"\bmust\b",
            r"\baction item\b",
            r"\bassigned to\b",
            r"\bresponsible for\b",
            r"\bfollow up\b",
            r"\bdeadline\b",
            r"\bdue\b",
        ]
        return any(re.search(pattern, transcript_lower) for pattern in cues)

    def _extract_transcript_action_items(self, transcript: str) -> List[ActionItem]:
        action_items: List[ActionItem] = []
        patterns = [
            r"\bthe ask would be to\s+([^.!?]+)",
            r"\b(?:can you|please)\s+(comment on the issue[^.!?]*)",
        ]

        for pattern in patterns:
            for match in re.finditer(pattern, transcript, flags=re.IGNORECASE):
                task = match.group(1).strip(" ,")
                if not task or self._is_low_value_task(task):
                    continue
                if not self._is_task_grounded(task, transcript):
                    continue
                if any(item.task.lower() == task.lower() for item in action_items):
                    continue
                action_items.append(ActionItem(task=task))

        return action_items

    def _normalize_owner(self, owner: str, transcript: str) -> str:
        if not owner:
            return "Unassigned"

        generic_roles = {
            "project manager",
            "manager",
            "team",
            "team member",
            "developer",
        }
        lowered_owner = owner.lower().strip()
        transcript_lower = transcript.lower()

        if lowered_owner in generic_roles:
            return "Unassigned"

        if lowered_owner not in transcript_lower:
            return "Unassigned"

        return owner

    def _normalize_due_date(self, due_date: str, transcript: str) -> str:
        if not due_date:
            return "Not specified"

        transcript_lower = transcript.lower()
        normalized_due = due_date.strip()
        lowered_due = normalized_due.lower()

        if lowered_due in {"not specified", "none", "n/a", "unknown"}:
            return "Not specified"

        date_patterns = [
            r"\b\d{4}-\d{2}-\d{2}\b",
            r"\b\d{1,2}/\d{1,2}/\d{2,4}\b",
            r"\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+\d{1,2}(?:,\s*\d{4})?\b",
            r"\b(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|tomorrow|next week)\b",
        ]

        has_date_shape = any(re.search(pattern, lowered_due, flags=re.IGNORECASE) for pattern in date_patterns)
        if not has_date_shape:
            return "Not specified"

        if lowered_due not in transcript_lower:
            return "Not specified"

        return normalized_due
