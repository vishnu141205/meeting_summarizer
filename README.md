# Meeting Summarizer

A full-stack meeting summarizer that:
- Accepts meeting audio uploads
- Transcribes speech to text using free local Whisper (`faster-whisper`)
- Summarizes the transcript and extracts action items with a free local LLM (Ollama)
- Stores processed results in SQLite
- Provides a frontend to upload files and view outputs

## Why This Matches the Assignment

- Input: Meeting audio files
- Output: Transcript + summary + action items
- ASR integration: Whisper model integration
- Backend processing + storage: FastAPI + SQLite
- LLM summarization: Prompted local Ollama model
- Frontend: Upload and view result in browser

## Tech Stack

- Backend: FastAPI
- ASR: `faster-whisper` (local, free)
- LLM: Ollama (`qwen2.5:3b`, local, free)
- Storage: SQLite
- Frontend: HTML/CSS/JS with Jinja template

## Project Structure

```
meeting_summarizer/
  app/
    main.py
    config.py
    database.py
    schemas.py
    services/
      transcriber.py
      summarizer.py
      storage.py
    static/
      app.js
      styles.css
    templates/
      index.html
  uploads/
  outputs/
  requirements.txt
  run.py
  README.md
```

## Setup

1. Create and activate a virtual environment.
2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Install FFmpeg (required by Whisper audio decoding).
4. Install Ollama and pull a free model:

```bash
ollama pull qwen2.5:3b
```

5. Start Ollama locally:

```bash
ollama serve
```

## Run

```bash
python run.py
```

Open:
- http://localhost:8000

## API Endpoints

- `POST /api/process`
  - Form fields:
    - `audio_file`: audio upload (`.mp3`, `.wav`, `.m4a`, `.mp4`, `.flac`, `.ogg`)
  - Audio is transcribed and summarized in English.
- `GET /api/meetings`
- `GET /api/meetings/{meeting_id}`

## Prompt Used for LLM

Core intent:

"Summarize this meeting transcript into key decisions and action items."

Implemented prompt asks for strict JSON with:
- Structured markdown summary (`Overview`, `Key Decisions`, `Risks`, `Open Questions`)
- `action_items` list with `task`, `owner`, `due_date`

## Outputs

For each processed meeting:
- Transcript saved to `outputs/meeting_<id>_transcript.txt`
- Summary + action items saved to `outputs/meeting_<id>_summary.txt`
- Full record stored in SQLite: `meeting_summarizer.db`

## Submission Checklist Mapping

- Keep branch as `main`
- Do not commit `.env`, `node_modules`, virtualenv, or build artifacts
- Repo is lightweight and downloadable
- Include README and project code only

## Demo Video (Suggested)

[Watch the Meeting Summarizer demo](https://drive.google.com/file/d/1x8yCW2leNBCbbWjl4ePuQJlbllyWrLuT/view?usp=sharing)

Record a 2-4 minute video showing:
1. App start (`python run.py`)
2. Upload an audio file
3. Generated transcript, summary, and action items
4. Saved files in `outputs/`
5. Recent meetings list updating

## Notes

- First run may take longer due to model initialization.
- If summarization fails, verify Ollama is running and model is available.
