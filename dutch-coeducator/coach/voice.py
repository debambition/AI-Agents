"""Offline transcription and Dutch speech synthesis; no audio persistence."""

from io import BytesIO
from pathlib import Path
import threading
import wave

from coach.rag import CoachError

SPEECH_LOCK = threading.Lock()


def transcribe(audio, model_path):
    if not model_path or not Path(model_path).is_dir():
        raise CoachError("Select an existing local faster-whisper model directory first.")
    if len(audio) > 12 * 1024 * 1024:
        raise CoachError("Use a short recording under 12 MB.")
    from faster_whisper import WhisperModel

    try:
        model = WhisperModel(str(Path(model_path).resolve()), device="cpu", compute_type="int8", local_files_only=True)
        segments, _ = model.transcribe(BytesIO(audio), language="nl", vad_filter=True)
        text = " ".join(segment.text.strip() for segment in segments).strip()
    except (OSError, ValueError, RuntimeError) as error:
        raise CoachError(f"Local transcription failed: {error}") from error
    if not text:
        raise CoachError("No Dutch speech was detected. Try a clearer recording.")
    return text


def synthesize(text, model_path):
    if not text.strip():
        raise CoachError("There is no Dutch text to read aloud in this turn.")
    if not model_path or not Path(model_path).is_file():
        raise CoachError("Select an existing local Dutch Piper .onnx voice model first.")
    from piper import PiperVoice

    with SPEECH_LOCK:
        try:
            voice = PiperVoice.load(str(Path(model_path).resolve()))
            if not voice.config.espeak_voice.startswith("nl"):
                raise CoachError("Choose a Dutch Piper voice, not an English substitute.")
            output = BytesIO()
            with wave.open(output, "wb") as audio:
                voice.synthesize_wav(text[:3000], audio)
            if len(output.getvalue()) < 44:
                raise CoachError("The Dutch voice did not produce audio.")
            return output.getvalue()
        except (OSError, ValueError, RuntimeError) as error:
            raise CoachError(f"Local speech synthesis failed: {error}") from error
