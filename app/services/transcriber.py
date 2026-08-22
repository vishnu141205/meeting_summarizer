from faster_whisper import WhisperModel

from app.config import WHISPER_COMPUTE_TYPE, WHISPER_CPU_THREADS, WHISPER_DEVICE, WHISPER_MODEL_SIZE


class Transcriber:
    def __init__(self) -> None:
        self.model = WhisperModel(
            WHISPER_MODEL_SIZE,
            device=WHISPER_DEVICE,
            compute_type=WHISPER_COMPUTE_TYPE,
            cpu_threads=WHISPER_CPU_THREADS,
        )

    def transcribe(self, audio_path: str, language: str = "en") -> str:
        segments, _ = self.model.transcribe(audio_path, language=language, vad_filter=True)
        return " ".join(segment.text.strip() for segment in segments if segment.text).strip()
