import re
import subprocess
import tempfile
from pathlib import Path
from core import ffmpeg, paths

MODELS = {"tiny", "base", "small", "medium", "large-v3"}
_WHISPER_CACHE: dict = {}


def _get_whisper(model_size: str):
    if model_size not in _WHISPER_CACHE:
        from faster_whisper import WhisperModel
        _WHISPER_CACHE[model_size] = WhisperModel(model_size, device="cpu", compute_type="int8")
    return _WHISPER_CACHE[model_size]


def transcribe_audio(media_path: str, model_size: str = "tiny") -> dict:
    """Transcribe speech from a video or audio file using faster-whisper."""
    if model_size not in MODELS:
        raise ValueError(f"model_size must be one of {sorted(MODELS)}")
    src = paths.safe(media_path)
    if not ffmpeg.probe(src)["has_audio"]:
        raise ValueError(f"No audio stream found in: {media_path}")

    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "audio.wav"
        ffmpeg.run(["-i", src, "-vn", "-ac", "1", "-ar", "16000", wav])
        segs, info = _get_whisper(model_size).transcribe(str(wav), vad_filter=True, beam_size=1)
        segments = [{"start": round(s.start, 2), "end": round(s.end, 2), "text": s.text.strip()}
                    for s in segs]
    return {
        "language": info.language,
        "duration": round(info.duration, 2),
        "text": " ".join(s["text"] for s in segments).strip(),
        "segments": segments,
    }


def analyze_audio_pace(media_path: str) -> dict:
    """Measure silence gaps and speech ratio to match reference video pacing."""
    src = paths.safe(media_path)
    info = ffmpeg.probe(src)
    dur = round(info["duration"], 2)
    if not info["has_audio"]:
        return {"duration": dur, "has_audio": False, "silences": [], "speech_ratio": 0.0}
    r = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", str(src), "-af", "silencedetect=noise=-35dB:d=0.4",
         "-f", "null", "-"],
        capture_output=True, text=True, stdin=subprocess.DEVNULL,
    )
    silences, start_t = [], None
    for line in r.stderr.splitlines():
        if m := re.search(r"silence_start:\s*([0-9.]+)", line):
            start_t = float(m.group(1))
        elif (m := re.search(r"silence_end:\s*([0-9.]+)", line)) and start_t is not None:
            end_t = float(m.group(1))
            silences.append({"start": round(start_t, 2), "end": round(end_t, 2)})
            start_t = None
    if start_t is not None and dur > start_t:
        silences.append({"start": round(start_t, 2), "end": dur})
    silent_sec = sum(s["end"] - s["start"] for s in silences)
    speech_ratio = round(max(0.0, 1.0 - silent_sec / dur), 2) if dur > 0 else 0.0
    return {"duration": dur, "has_audio": True, "silences": silences, "speech_ratio": speech_ratio}


def analyze_audio(media_path: str, transcribe: bool = True, model_size: str = "tiny") -> dict:
    """Analyze audio pace (silences, speech_ratio) and optionally transcribe speech with faster-whisper."""
    res = analyze_audio_pace(media_path)
    if transcribe and res.get("has_audio"):
        tr = transcribe_audio(media_path, model_size=model_size)
        res.update({"language": tr["language"], "text": tr["text"], "segments": tr["segments"]})
    return res
