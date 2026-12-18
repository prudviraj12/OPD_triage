"""Regenerate the synthetic speech fixtures used by tests/test_voice.py.

All sentences are fictional. English uses the offline Windows SAPI voice. Hindi, Telugu and
mixed-language clips need the optional `edge-tts` package (Microsoft online neural voices);
it is not a project dependency. Install it somewhere outside the project venv and pass its
path, e.g.:

    python -m pip install --target %TEMP%\\edgetts edge-tts
    python -m scripts.testing.make_voice_fixtures --edge-tts-path %TEMP%\\edgetts

Each clip is also converted to 16 kHz WebM/Opus with ffmpeg to match browser recordings.
"""
import argparse
import asyncio
import subprocess
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "audio"

CLIPS = {
    # name: (voice, text) — voice "sapi" means offline Windows speech
    "en_intake": ("sapi", "Patient is 45 years old, male, diabetic, complaining of stomach pain since yesterday. "
                          "He does not have chest pain."),
    "hi_intake": ("hi-IN-SwaraNeural", "मेरी उम्र 60 साल है। मुझे दो दिन से बुखार और खांसी है। सीने में दर्द नहीं है।"),
    "te_intake": ("te-IN-ShrutiNeural", "నా వయస్సు 35 సంవత్సరాలు. నాకు మూడు రోజులుగా జ్వరం మరియు తలనొప్పి ఉంది."),
    "mixed_hinglish": ("en-IN-NeerjaNeural", "Mujhe kal se pet mein dard hai, and I am also vomiting. Mujhe sugar hai."),
}


def sapi(text: str, target: Path) -> None:
    script = (
        "Add-Type -AssemblyName System.Speech;"
        "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer;"
        f"$s.SetOutputToWaveFile('{target}'); $s.Speak(@'\n{text}\n'@); $s.Dispose()"
    )
    subprocess.run(["powershell", "-NoProfile", "-Command", script], check=True)


async def neural(voice: str, text: str, target: Path) -> None:
    import edge_tts
    await edge_tts.Communicate(text, voice).save(str(target))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--edge-tts-path", help="Folder containing the edge-tts package")
    args = parser.parse_args()
    if args.edge_tts_path:
        sys.path.insert(0, args.edge_tts_path)
    OUT.mkdir(parents=True, exist_ok=True)
    for name, (voice, text) in CLIPS.items():
        source = OUT / (name + (".wav" if voice == "sapi" else ".mp3"))
        if voice == "sapi":
            sapi(text, source)
        else:
            asyncio.run(neural(voice, text, source))
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(source), "-ac", "1", "-ar", "16000",
                        "-c:a", "libopus", "-b:a", "24k", str(OUT / (name + ".webm"))], check=True)
        source.unlink()
        print("wrote", name + ".webm")
    (OUT / "TRANSCRIPTS.txt").write_text(
        "Synthetic fixtures (fictional). Source text per clip:\n" +
        "".join(f"{name}: {text}\n" for name, (_, text) in CLIPS.items()), encoding="utf-8")


if __name__ == "__main__":
    main()
