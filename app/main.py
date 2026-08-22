import json
from pathlib import Path
from uuid import uuid4

import requests
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.config import MAX_UPLOAD_MB, OUTPUT_DIR, UPLOAD_DIR
from app.database import init_db
from app.schemas import MeetingListItem, MeetingResponse
from app.services.storage import get_meeting, list_meetings, save_meeting
from app.services.summarizer import Summarizer
from app.services.transcriber import Transcriber

app = FastAPI(title="Meeting Summarizer", version="1.0.0")
app.mount("/static", StaticFiles(directory="app/static"), name="static")
templates = Jinja2Templates(directory="app/templates")

transcriber = Transcriber()
summarizer = Summarizer()


@app.on_event("startup")
def startup_event() -> None:
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    init_db()


@app.get("/", response_class=HTMLResponse)
def index(request: Request) -> HTMLResponse:
    return templates.TemplateResponse("index.html", {"request": request})


@app.get("/api/meetings", response_model=list[MeetingListItem])
def get_meetings() -> list[MeetingListItem]:
    rows = list_meetings()
    return [MeetingListItem(**row) for row in rows]


@app.get("/api/meetings/{meeting_id}", response_model=MeetingResponse)
def get_meeting_by_id(meeting_id: int) -> MeetingResponse:
    row = get_meeting(meeting_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Meeting not found")
    return MeetingResponse(**row)


@app.post("/api/process", response_model=MeetingResponse)
async def process_meeting(
    audio_file: UploadFile = File(...),
    language: str = Form("en"),
) -> MeetingResponse:
    extension = Path(audio_file.filename or "audio").suffix.lower()
    if extension not in {".mp3", ".wav", ".m4a", ".mp4", ".flac", ".ogg"}:
        raise HTTPException(status_code=400, detail="Unsupported audio format")

    content = await audio_file.read()
    file_size_mb = len(content) / (1024 * 1024)
    if file_size_mb > MAX_UPLOAD_MB:
        raise HTTPException(status_code=413, detail=f"File too large. Max {MAX_UPLOAD_MB} MB")

    stored_filename = f"{uuid4().hex}{extension}"
    stored_path = UPLOAD_DIR / stored_filename
    stored_path.write_bytes(content)

    try:
        transcript = transcriber.transcribe(str(stored_path), language=language)
        if not transcript:
            raise HTTPException(status_code=422, detail="No speech content detected in audio")

        summary, action_items = summarizer.summarize(transcript)

    except requests.RequestException as exc:
        raise HTTPException(
            status_code=503,
            detail=(
                "LLM service unavailable. Ensure Ollama is running and a completion model is installed. "
                "Try: ollama pull qwen2.5:3b"
            ),
        ) from exc
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=502, detail="LLM response parsing failed") from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=f"Transcription error: {exc}") from exc

    meeting_id = save_meeting(
        original_filename=audio_file.filename or "audio",
        stored_filename=stored_filename,
        transcript=transcript,
        summary=summary,
        action_items=action_items,
    )

    transcript_path = OUTPUT_DIR / f"meeting_{meeting_id}_transcript.txt"
    summary_path = OUTPUT_DIR / f"meeting_{meeting_id}_summary.txt"
    transcript_path.write_text(transcript, encoding="utf-8")
    summary_payload = (
        f"{summary}\n\n"
        "Action Items:\n"
        + "\n".join(
            f"- {item.task} | Owner: {item.owner} | Due: {item.due_date}" for item in action_items
        )
    )
    summary_path.write_text(summary_payload, encoding="utf-8")

    row = get_meeting(meeting_id)
    if row is None:
        raise HTTPException(status_code=500, detail="Saved meeting could not be retrieved")

    return MeetingResponse(**row)
