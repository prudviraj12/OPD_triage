"""Voice intake.

MOCKED tests replace the transcriber to check API behaviour (consent, limits, failures,
fallback, concurrency). REAL tests (marker ``real_ai``) run faster-whisper on synthetic
speech fixtures in tests/fixtures/audio (see scripts/testing/make_voice_fixtures.py).
"""
import importlib.util
import io
import threading
import time
import wave
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from backend.app.services.speech import audio_processor, language_detector
from backend.app.services.speech.transcriber import SpeechUnavailable, Transcriber

AUDIO = Path(__file__).resolve().parents[1] / "fixtures" / "audio"
# Decoding uploaded audio needs PyAV, part of the optional intake packages (setup_intake.bat).
needs_decoder = pytest.mark.skipif(importlib.util.find_spec("av") is None,
                                   reason="optional intake packages not installed (setup_intake.bat)")


def wav(samples: np.ndarray) -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(16000)
        out.writeframes((np.clip(samples, -1, 1) * 32767).astype(np.int16).tobytes())
    return buffer.getvalue()


def tone(seconds=1.5):
    t = np.arange(int(16000 * seconds)) / 16000
    return wav(0.3 * np.sin(2 * np.pi * 220 * t).astype(np.float32))


class FakeTranscriber:
    def __init__(self, text="Patient is 45 years old, male, complaining of stomach pain since yesterday.", delay=0.0,
                 fail=None):
        self.text, self.delay, self.fail = text, delay, fail

    def status(self):
        return {"available": self.fail is None, "loaded": True, "model": "fake", "device": "cpu",
                "compute_type": "int8", "reason": None}

    def transcribe(self, data, language):
        audio_processor.decode(data)  # real validation of the upload
        time.sleep(self.delay)
        if self.fail:
            raise self.fail
        return {"text": self.text, "segments": [{"start": 0, "end": 1, "text": self.text, "confidence": 0.9}],
                "language": "en", "language_probability": 0.99, "language_candidates": [], "language_basis": "detected",
                "mixed_language": False, "no_speech": False, "duration_seconds": 1.5, "latency_ms": 5,
                "quality": {"warnings": [], "silent": False}, "model": "fake", "device": "cpu", "compute_type": "int8"}


def post_audio(client, data, path="/api/voice/transcribe", consent="true", language="auto"):
    return client.post(path, files={"audio": ("clip.wav", data, "audio/wav")},
                       data={"consent": consent, "language": language})


# ---------------------------------------------------------------- mocked: API behaviour
def test_consent_is_required_before_processing(app, client):
    app.state.transcriber = FakeTranscriber()
    response = post_audio(client, tone(), consent="false")
    assert response.status_code == 422 and "consent" in response.json()["message"].lower()


@needs_decoder
def test_transcript_returns_structured_proposals(app, client):
    app.state.transcriber = FakeTranscriber()
    body = post_audio(client, tone()).json()
    fields = {row["field"]: row for row in body["analysis"]["fields"]}
    assert fields["age"]["value"] == "45" and fields["gender"]["value"] == "male"
    assert all(row["status"] == "new" for row in fields.values())


@needs_decoder
def test_form_snapshot_turns_differences_into_conflicts(app, client):
    """Values already in the form are never overwritten: a different value is a conflict."""
    app.state.transcriber = FakeTranscriber()
    response = client.post("/api/voice/transcribe", files={"audio": ("clip.wav", tone(), "audio/wav")},
                           data={"consent": "true", "language": "auto",
                                 "current": '{"age": "50", "gender": "male"}', "verified": '["age"]'})
    fields = {row["field"]: row for row in response.json()["analysis"]["fields"]}
    assert fields["age"]["status"] == "conflict" and fields["age"]["current"] == "50"
    assert fields["gender"]["status"] == "matches"
    bad = client.post("/api/voice/transcribe", files={"audio": ("clip.wav", tone(), "audio/wav")},
                      data={"consent": "true", "current": "not json", "verified": "{}"})
    assert bad.status_code == 200 and all(row["status"] == "new" for row in bad.json()["analysis"]["fields"])


def test_unsupported_and_oversized_audio_rejected(app, client):
    app.state.transcriber = FakeTranscriber()
    assert post_audio(client, b"not audio at all").status_code == 422
    huge = b"RIFF" + b"\0" * (audio_processor.MAX_BYTES + 10)
    assert post_audio(client, huge).status_code == 413


@needs_decoder
def test_too_short_recording_rejected(app, client):
    app.state.transcriber = FakeTranscriber()
    response = post_audio(client, tone(0.1))
    assert response.status_code == 422 and "too short" in response.json()["message"]


@needs_decoder
def test_speech_service_failure_falls_back_to_manual(app, client):
    app.state.transcriber = FakeTranscriber(fail=SpeechUnavailable("The local speech model could not be loaded."))
    response = post_audio(client, tone())
    assert response.status_code == 503 and "manual entry" in response.json()["message"]
    # Manual registration still works while voice is unavailable.
    assert client.post("/api/patients", json={"name": "Fictional Manual", "age": 30, "complaint": "Rash."}).status_code == 201


def test_observer_and_anonymous_cannot_use_staff_voice(app):
    from tests.conftest import login
    with TestClient(app) as anonymous:
        assert post_audio(anonymous, tone()).status_code == 401
    with TestClient(app) as observer:
        login(observer, "observer")
        assert post_audio(observer, tone()).status_code == 403


@needs_decoder
def test_patient_voice_needs_session_and_returns_transcript_only(app):
    app.state.transcriber = FakeTranscriber()
    with TestClient(app) as patient:
        assert post_audio(patient, tone(), path="/api/check-in/voice").status_code == 401
        patient.post("/api/check-in/session")
        body = post_audio(patient, tone(), path="/api/check-in/voice").json()
        assert set(body) == {"text", "language", "no_speech", "duration_seconds", "latency_ms", "warnings"}


def test_emergency_request_not_blocked_by_running_transcription(app, client):
    app.state.transcriber = FakeTranscriber(delay=3.0)
    worker = threading.Thread(target=lambda: post_audio(client, tone()))
    worker.start()
    time.sleep(0.3)
    with TestClient(app) as patient:
        patient.post("/api/check-in/session")
        started = time.perf_counter()
        response = patient.post("/api/check-in/emergency", json={"conditions": ["unable_to_speak"]})
        elapsed = time.perf_counter() - started
    worker.join()
    assert response.status_code == 201
    assert elapsed < 1.0, f"emergency request waited {elapsed:.2f}s behind inference"


@needs_decoder
def test_ai_queue_overflow_returns_busy(app, client):
    from backend.app.core import ai_runtime
    app.state.transcriber = FakeTranscriber(delay=1.5)
    codes = []
    threads = [threading.Thread(target=lambda: codes.append(post_audio(client, tone()).status_code))
               for _ in range(ai_runtime.MAX_WAITING + 3)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert 503 in codes and 200 in codes


# ---------------------------------------------------------------- unit: signal + language
def test_silence_detected_without_model():
    result = audio_processor.quality(np.zeros(16000 * 2, dtype=np.float32))
    assert result["silent"] is True and result["warnings"]


def test_noise_warning():
    rng = np.random.default_rng(1)
    t = np.arange(32000) / 16000
    speechlike = 0.2 * np.sin(2 * np.pi * 200 * t) * (np.sin(2 * np.pi * 2 * t) > 0)
    noisy = speechlike + rng.normal(0, 0.08, t.size)
    assert any("noise" in w for w in audio_processor.quality(noisy.astype(np.float32))["warnings"])


def test_language_choice_restricted_to_supported():
    choice = language_detector.choose([("ta", 0.4), ("hi", 0.3), ("te", 0.1), ("en", 0.05)], "auto")
    assert choice["language"] == "hi" and {c["language"] for c in choice["candidates"]} == {"hi", "te", "en"}
    assert language_detector.choose([], "te")["basis"] == "selected"
    assert language_detector.is_mixed("मुझे कल से पेट में दर्द है and I am also vomiting")
    assert language_detector.looks_like_telugu("नाकु 3 रोजिलुगा ज्वरं मरियू तलनोप्पी उन्दी")


# ---------------------------------------------------------------- REAL inference
@pytest.fixture(scope="module")
def whisper():
    transcriber = Transcriber()
    try:
        transcriber._load()
    except SpeechUnavailable:
        pytest.skip("Local faster-whisper model unavailable")
    return transcriber


def clip(name):
    return (AUDIO / f"{name}.webm").read_bytes()


@pytest.mark.real_ai
def test_real_english_transcription_and_extraction(whisper):
    from backend.app.services.intake.entity_extractor import SourceText, extract
    result = whisper.transcribe(clip("en_intake"), "auto")
    assert result["language"] == "en"
    text = result["text"].lower()
    assert "45" in text and "stomach pain" in text and "diabetic" in text
    found = {c.field: c.value for c in extract([SourceText("voice", result["text"])])["candidates"]}
    assert found["age"] == 45 and found["gender"] == "male" and found["conditions"] == "Diabetes"


@pytest.mark.real_ai
def test_real_hindi_transcription(whisper):
    result = whisper.transcribe(clip("hi_intake"), "auto")
    assert result["language"] == "hi"
    assert "बुखार" in result["text"] and "खांसी" in result["text"]


@pytest.mark.real_ai
def test_real_telugu_transcription_selected_and_auto(whisper):
    selected = whisper.transcribe(clip("te_intake"), "te")
    assert "జ్వరం" in selected["text"]
    auto = whisper.transcribe(clip("te_intake"), "auto")
    # Whisper guesses Hindi for this clip; the Devanagari-Telugu check re-transcribes as Telugu.
    assert auto["language"] == "te" and auto["language_basis"] == "redetected_telugu"


@pytest.mark.real_ai
def test_real_mixed_language_transcription(whisper):
    result = whisper.transcribe(clip("mixed_hinglish"), "auto")
    assert result["mixed_language"] is True
    assert "vomiting" in result["text"].lower()


@pytest.mark.real_ai
def test_real_background_noise_and_silence(whisper):
    samples = audio_processor.decode(clip("en_intake")).samples
    rng = np.random.default_rng(0)
    noise = rng.normal(0, np.sqrt(np.mean(samples ** 2)) / 10 ** (5 / 20), samples.shape)  # 5 dB SNR
    noisy = whisper.transcribe(wav(samples + noise.astype(np.float32)), "en")
    assert "stomach pain" in noisy["text"].lower()
    assert any("noise" in w for w in noisy["quality"]["warnings"])
    silent = whisper.transcribe(wav(np.zeros(48000, dtype=np.float32)), "auto")
    assert silent["no_speech"] is True and silent["text"] == ""
    hiss = whisper.transcribe(wav(rng.normal(0, 0.05, 48000).astype(np.float32)), "auto")
    assert hiss["text"] == ""  # no hallucinated words from pure noise


@pytest.mark.real_ai
@pytest.mark.parametrize("code", ["en", "te", "hi"])
def test_language_clip_through_staff_api(client, app, whisper, code):
    app.state.transcriber = whisper
    result = post_audio(client, clip(code + "_intake"), language=code)
    assert result.status_code == 200
    body = result.json()
    assert body["language"] == code and body["text"] and body["analysis"]
    if code == "en":
        assert any(row["field"] == "age" and str(row["value"]) == "45" for row in body["analysis"]["fields"])


def test_missing_voice_dependency(monkeypatch, client):
    monkeypatch.setattr("backend.app.services.speech.transcriber.installed", lambda name: False)
    assert not client.get("/api/intake/capabilities").json()["voice"]["available"]
    response = post_audio(client, tone())
    assert response.status_code == 503 and "manual" in response.json()["message"]


@needs_decoder
def test_incomplete_local_model_fails_offline(tmp_path):
    engine = Transcriber(model=str(tmp_path))
    engine.warmup()
    assert not engine.status()["available"]
    assert "setup_intake.bat" in engine.status()["reason"]


@needs_decoder
def test_auto_retries_failed_cuda_inference_on_cpu(monkeypatch):
    engine = Transcriber(device="auto")
    engine.device = "cuda"
    monkeypatch.setattr(engine, "_load", lambda: object())

    def recognise(*args):
        if engine.requested_device == "auto":
            raise RuntimeError("simulated CUDA execution failure")
        return engine.requested_device

    monkeypatch.setattr(engine, "_recognise", recognise)
    assert engine.transcribe(tone(), "en") == "cpu"
