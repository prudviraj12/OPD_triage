"""Local multilingual speech-to-text with faster-whisper (CTranslate2).

* Model: ``OPD_WHISPER_MODEL`` (default: faster-whisper large-v3-turbo, loaded from the local
  Hugging Face cache only — no network at runtime).
* Device: ``OPD_WHISPER_DEVICE`` = auto | cuda | cpu. "auto" tries CUDA int8_float16 and
  falls back to CPU int8 if CUDA libraries or memory are unavailable.
* The model is loaded once, lazily, and reused. Calls are serialised by the AI executor.
* Confidence reported per segment is exp(mean token log-probability) from the model itself.
"""
import logging
import math
import os
import threading
import time

from . import audio_processor, language_detector
from backend.app.core.ai_runtime import installed, register_cuda_dlls

logger = logging.getLogger(__name__)
DEFAULT_MODEL = "mobiuslabsgmbh/faster-whisper-large-v3-turbo"


class SpeechUnavailable(RuntimeError):
    pass


class Transcriber:
    def __init__(self, model: str | None = None, device: str | None = None):
        self.model_name = model or os.getenv("OPD_WHISPER_MODEL") or DEFAULT_MODEL
        self.requested_device = (device or os.getenv("OPD_WHISPER_DEVICE") or "auto").lower()
        self.model = None
        self.device = None
        self.compute_type = None
        self.load_seconds = None
        self.error: str | None = None
        self.lock = threading.Lock()

    def status(self) -> dict:
        available = installed("faster_whisper")
        return {
            "available": available and self.error is None,
            "loaded": self.model is not None,
            "model": self.model_name, "device": self.device, "compute_type": self.compute_type,
            "reason": None if available and self.error is None else (self.error or "faster-whisper is not installed."),
        }

    def _load(self):
        if self.model is not None:
            return self.model
        with self.lock:
            if self.model is not None:
                return self.model
            if not installed("faster_whisper"):
                self.error = "faster-whisper is not installed."
                raise SpeechUnavailable(self.error)
            register_cuda_dlls()
            from faster_whisper import WhisperModel
            attempts = []
            if self.requested_device in ("auto", "cuda"):
                attempts.append(("cuda", "int8_float16"))
            if self.requested_device in ("auto", "cpu"):
                attempts.append(("cpu", "int8"))
            started = time.perf_counter()
            for device, compute in attempts:
                try:
                    model = WhisperModel(self.model_name, device=device, compute_type=compute,
                                         cpu_threads=min(4, os.cpu_count() or 4), local_files_only=True)
                    self.model, self.device, self.compute_type = model, device, compute
                    self.load_seconds = round(time.perf_counter() - started, 2)
                    self.error = None
                    logger.info("Speech model loaded on %s (%s) in %ss", device, compute, self.load_seconds)
                    return model
                except Exception as error:  # CUDA DLLs missing, out of memory, model not cached...
                    logger.warning("Speech model could not load on %s: %s", device, type(error).__name__)
            self.error = "The local speech model could not be loaded. Run setup_intake.bat."
            raise SpeechUnavailable(self.error)

    def warmup(self):
        try:
            self._load()
        except SpeechUnavailable:
            pass

    def transcribe(self, data: bytes, selected_language: str = "auto") -> dict:
        started = time.perf_counter()
        audio = audio_processor.decode(data)
        signal = audio_processor.quality(audio.samples)
        base = {"duration_seconds": round(audio.seconds, 2), "quality": signal, "model": self.model_name}
        if signal["silent"]:
            return {**base, "text": "", "segments": [], "language": None, "no_speech": True,
                    "latency_ms": round((time.perf_counter() - started) * 1000), "device": self.device}
        model = self._load()
        choice = {"language": selected_language, "probability": None, "candidates": [], "basis": "selected"}
        if selected_language not in language_detector.SUPPORTED:
            _, _, probabilities = model.detect_language(audio.samples)
            choice = language_detector.choose(probabilities, "auto")
        kept, dropped = self._decode(model, audio.samples, choice["language"])
        if (choice["basis"] == "detected" and choice["language"] == "hi"
                and language_detector.looks_like_telugu(" ".join(item["text"] for item in kept))):
            # Telugu speech transcribed into Devanagari: transcribe again as Telugu.
            choice = {**choice, "language": "te", "basis": "redetected_telugu"}
            kept, dropped = self._decode(model, audio.samples, "te")
        text = " ".join(item["text"] for item in kept).strip()
        warnings = list(signal["warnings"])
        if dropped:
            warnings.append("Part of the recording was unclear and was not transcribed.")
        if kept and min(item["confidence"] for item in kept) < 0.5:
            warnings.append("Some words have low recognition confidence. Check the transcript before applying it.")
        if not text:
            warnings.append("No speech was recognised. Record again or type the details.")
        signal["warnings"] = warnings
        return {
            **base, "text": text, "segments": kept, "no_speech": not text,
            "language": choice["language"], "language_probability": choice["probability"],
            "language_candidates": choice["candidates"], "language_basis": choice["basis"],
            "mixed_language": bool(text) and language_detector.is_mixed(text),
            "device": self.device, "compute_type": self.compute_type,
            "latency_ms": round((time.perf_counter() - started) * 1000),
        }

    @staticmethod
    def _decode(model, samples, language):
        segments, _info = model.transcribe(
            samples, language=language, task="transcribe", beam_size=5,
            vad_filter=True, vad_parameters={"min_silence_duration_ms": 500},
            condition_on_previous_text=False, no_speech_threshold=0.6,
        )
        kept, dropped = [], 0
        for segment in segments:
            # Guard against Whisper hallucinations on noise/silence.
            if (segment.no_speech_prob > 0.6 and segment.avg_logprob < -1.0) or segment.compression_ratio > 2.4:
                dropped += 1
                continue
            text = segment.text.strip()
            if text:
                kept.append({"start": round(segment.start, 2), "end": round(segment.end, 2), "text": text,
                             "confidence": round(math.exp(segment.avg_logprob), 3)})
        return kept, dropped
