from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
UPLOAD_DIR = BASE_DIR / "uploads"
OUTPUT_DIR = BASE_DIR / "outputs"
DATABASE_PATH = BASE_DIR / "meeting_summarizer.db"

WHISPER_MODEL_SIZE = "small"
WHISPER_COMPUTE_TYPE = "int8"

OLLAMA_BASE_URL = "http://localhost:11434"
OLLAMA_MODEL = "llama3.1:8b"

MAX_UPLOAD_MB = 100
