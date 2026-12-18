"""Audio validation, in-memory decoding and signal-quality checks (no files are written)."""
import io
from dataclasses import dataclass

import numpy as np

SAMPLE_RATE = 16000
MAX_BYTES = 8 * 1024 * 1024
MAX_SECONDS = 120.0
MIN_SECONDS = 0.4
# Container signatures accepted from browsers (MediaRecorder) and uploads.
SIGNATURES = {
    b"\x1a\x45\xdf\xa3": "webm",  # Matroska/WebM
    b"OggS": "ogg",
    b"RIFF": "wav",
    b"ID3": "mp3",
    b"\xff\xfb": "mp3", b"\xff\xf3": "mp3", b"\xff\xf2": "mp3",
}


class AudioError(ValueError):
    """A user-facing problem with the recording (shown as-is, never a stack trace)."""


@dataclass(slots=True)
class Audio:
    samples: np.ndarray
    container: str

    @property
    def seconds(self) -> float:
        return len(self.samples) / SAMPLE_RATE


def container_of(data: bytes) -> str:
    for signature, name in SIGNATURES.items():
        if data.startswith(signature):
            return name
    if data[4:8] == b"ftyp":
        return "mp4"
    raise AudioError("Unsupported audio format. Record again or type the details.")


def _pyav_decode(data: bytes) -> np.ndarray:
    """Decode any FFmpeg-supported container from memory to 16 kHz mono float32 (PyAV)."""
    import av
    chunks = []
    limit = int(MAX_SECONDS * SAMPLE_RATE) + SAMPLE_RATE
    with av.open(io.BytesIO(data), mode="r") as container:
        stream = next((s for s in container.streams if s.type == "audio"), None)
        if stream is None:
            raise AudioError("The file contains no audio.")
        resampler = av.AudioResampler(format="s16", layout="mono", rate=SAMPLE_RATE)
        total = 0
        for frame in container.decode(stream):
            for out in resampler.resample(frame):
                chunk = out.to_ndarray().reshape(-1)
                chunks.append(chunk)
                total += chunk.size
            if total > limit:  # stop decoding early: over the length limit
                break
        for out in resampler.resample(None):
            chunks.append(out.to_ndarray().reshape(-1))
    if not chunks:
        return np.zeros(0, dtype=np.float32)
    return np.concatenate(chunks).astype(np.float32) / 32768.0


def decode(data: bytes) -> Audio:
    container = container_of(data)
    try:
        samples = _pyav_decode(data)
    except AudioError:
        raise
    except Exception:
        raise AudioError("The recording could not be decoded. Record again or type the details.") from None
    audio = Audio(samples, container)
    if audio.seconds < MIN_SECONDS:
        raise AudioError("The recording is too short. Hold the microphone button and speak, or type the details.")
    if audio.seconds > MAX_SECONDS:
        raise AudioError(f"Recordings are limited to {int(MAX_SECONDS)} seconds.")
    return audio


def quality(samples: np.ndarray) -> dict:
    """Simple, explainable signal measures: loudness, clipping, a noise-floor SNR estimate and
    the share of frames with speech-level energy."""
    frame = SAMPLE_RATE // 50  # 20 ms
    usable = len(samples) // frame * frame
    frames = samples[:usable].reshape(-1, frame) if usable else samples.reshape(1, -1)
    energy = np.sqrt(np.mean(frames ** 2, axis=1) + 1e-12)
    db = 20 * np.log10(energy + 1e-12)
    noise_floor = float(np.percentile(db, 10))
    speech_level = float(np.percentile(db, 90))
    active = float(np.mean(db > max(noise_floor + 10, -50)))
    peak = float(np.max(np.abs(samples))) if samples.size else 0.0
    result = {
        "rms_dbfs": round(float(20 * np.log10(np.sqrt(np.mean(samples ** 2)) + 1e-12)), 1),
        "peak": round(peak, 3),
        "clipped_fraction": round(float(np.mean(np.abs(samples) > 0.99)), 4),
        "snr_db_estimate": round(speech_level - noise_floor, 1),
        "active_fraction": round(active, 3),
        "warnings": [],
    }
    if peak < 0.01 or speech_level < -55:
        result["silent"] = True
        result["warnings"].append("No speech was detected. Check the microphone and speak closer, or type the details.")
    else:
        result["silent"] = False
        if result["snr_db_estimate"] < 12:
            result["warnings"].append("Background noise is high. Check every transcribed value carefully.")
        if result["clipped_fraction"] > 0.01:
            result["warnings"].append("The recording is distorted (too loud). Hold the device a little further away.")
    return result
