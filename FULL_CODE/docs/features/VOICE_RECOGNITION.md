# Voice recognition

Audience: judges and developers. Speech is transcribed **on the local machine** with
faster-whisper. No audio leaves the hospital network, and neither audio nor transcripts are stored.
Voice is optional, and manual entry always works.

## Pipeline

```mermaid
flowchart TD
    A[Browser MediaRecorder<br/>features/voice/VoiceRecorder<br/>max 90 s, level meter] -->|consent ticked| B[POST /api/voice/transcribe nurse<br/>or /api/check-in/voice patient]
    B --> C[core/ai_runtime<br/>1 worker, max 3 waiting, else 503 busy]
    C --> D[audio_processor.decode<br/>signature check, PyAV to 16 kHz mono,<br/>≤ 8 MB, 0.4-120 s]
    D --> E[audio_processor.quality<br/>loudness, clipping, SNR, active speech]
    E -->|silent| X[No speech, record again or type]
    E --> F{Language chosen?}
    F -- en / hi / te --> H[Transcribe in that language]
    F -- auto --> G[Whisper language detection<br/>restricted to en, hi, te]
    G --> H
    H --> I{Detected Hindi but text looks<br/>like Telugu in Devanagari?}
    I -- yes --> J[Transcribe again as Telugu]
    I -- no --> K[Transcript + segment confidences + warnings]
    J --> K
    K -->|nurse only| L[intake.entity_extractor<br/>+ field_mapper + conflict_resolver]
    L --> M[Verify panel: accept, edit or reject each field]
    K -->|patient| N[Editable complaint text only]
```

## Implementation

| Step | Code | Details |
|---|---|---|
| Model | `services/speech/transcriber.py` | `mobiuslabsgmbh/faster-whisper-large-v3-turbo` (override with `OPD_WHISPER_MODEL`). CUDA `int8_float16` when available, else CPU `int8` (`OPD_WHISPER_DEVICE`). Loaded once and warmed at start-up when `OPD_AI_WARMUP=1` |
| Decoding | `_decode` | `beam_size=5`, VAD filter (500 ms silence), `condition_on_previous_text=False`, `no_speech_threshold=0.6`. Segments that look like non-speech (no-speech probability > 0.6 with average log-probability < −1.0) or hallucinated repetition (compression ratio > 2.4) are dropped and reported |
| Audio | `services/speech/audio_processor.py` | In-memory decode, file signature check, length 0.4–120 s, 8 MB limit, silence and noise warnings |
| Language | `services/speech/language_detector.py` | Supports English, Hindi and Telugu only. Telugu re-check; mixed-language flag |
| Extraction | `services/intake/` | Same rule-based engine as typed text and OCR. See [SMART_INTAKE.md](SMART_INTAKE.md) |
| Runtime | `core/ai_runtime.py` | Heavy inference never blocks the emergency endpoints |
| Frontend | `features/voice/`, `hooks/useVoiceRecorder.ts`, `services/voiceApi.ts` | Recording, waveform, transcript review |

## Safeguards

- Consent is required: the endpoint rejects requests without the flag (`test_consent_is_required_before_processing`).
- The patient endpoint returns the transcript only, with no extraction or history, and is limited
  to 12 recordings per hour per session.
- Observers and anonymous users cannot use the staff endpoint.
- The transcript is editable, and nothing reaches the form until the nurse accepts it.
- Hindi and Telugu spoken numbers are converted and flagged for review.

## Measured performance (development laptop, synthetic clips)

From `scripts/evaluation/benchmark_intake.py` on an RTX 3050 6 GB: model load 4.4 s; English 9.9 s
clip transcribed in 0.53 s median; Hindi 9.3 s in 0.71 s; Telugu 6.6 s in 0.90 s; Hindi–English mix
6.4 s in 0.92 s. CPU only: 7.5–14.9 s per clip. Full table: [SMART_INTAKE.md](SMART_INTAKE.md#measured-performance).

**Not measured:** word error rate on real patient speech. The fixtures in `tests/fixtures/audio` are
synthetic text-to-speech clips (`scripts/testing/make_voice_fixtures.py`).

## Tests

`tests/integration/test_voice.py` has 18 tests. Five (`test_real_*`) run the real model on the
fixtures and are marked `real_ai`. Playwright `voice-mic.spec.ts` drives a fake Chrome microphone
end to end, and `mic-denied.spec.ts` checks the fallback to manual entry.

## Limitations

- Only English, Hindi and Telugu. Other Indian languages are not supported for speech.
- Automatic detection often labels Telugu as Hindi. Selecting Telugu works much better.
- Microphone access needs `localhost` or HTTPS.
