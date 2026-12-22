import asyncio
import json
import os
import subprocess
import wave
import numpy as np
import edge_tts
import config
from core import ffmpeg, paths


async def list_tts_voices(locale: str = "en-IN") -> list[dict]:
    """Available neural voices for a locale."""
    voices = await edge_tts.list_voices()
    return [{"voice": v["ShortName"], "gender": v["Gender"]}
            for v in voices if v["Locale"].startswith(locale)]


async def generate_tts(text: str, out_mp3: str, voice: str = "en-IN-PrabhatNeural",
                       rate: str = "+0%") -> dict:
    """Speech to mp3. Also saves word timings next to it (.words.json)."""
    out = paths.new_file(out_mp3)
    tmp = out.with_name(f".tmp_{out.name}")
    for attempt in range(3):
        words = []
        try:
            com = edge_tts.Communicate(text, voice, rate=rate, boundary="WordBoundary")
            with open(tmp, "wb") as f:
                async for chunk in com.stream():
                    if chunk["type"] == "audio":
                        f.write(chunk["data"])
                    elif chunk["type"] == "WordBoundary":      # times are in 100 ns units
                        start = chunk["offset"] / 1e7
                        words.append({"word": chunk["text"], "start": start,
                                      "end": start + chunk["duration"] / 1e7})
            if tmp.stat().st_size == 0:
                raise RuntimeError("edge-tts returned empty audio")
            os.replace(tmp, out)
            break
        except Exception:
            tmp.unlink(missing_ok=True)
            if attempt == 2:
                raise
            await asyncio.sleep(1.5)
    out.with_suffix(".words.json").write_text(json.dumps(words), encoding="utf-8")
    return {"path": paths.rel(out), "duration": ffmpeg.probe(out)["duration"]}


def _decode(path) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "f32le",
                          "-ac", "2", "-ar", str(config.RATE), "-"],
                         capture_output=True, check=True, stdin=subprocess.DEVNULL).stdout
    return np.frombuffer(raw, dtype=np.float32).reshape(-1, 2)


def mix_audio_timeline(total_duration_sec: float, schedule: list[dict], out_wav: str,
                       bgm_path: str | None = None) -> dict:
    """schedule = [{"path": "audio/s1.mp3", "start": 0.0}, ...]. BGM is ducked under speech."""
    out = paths.new_file(out_wav)
    buf = np.zeros((int(round(total_duration_sec * config.RATE)), 2), dtype=np.float32)
    for item in schedule:
        clip = _decode(paths.safe(item["path"]))
        i = int(round(item["start"] * config.RATE))
        n = max(0, min(len(clip), len(buf) - i))
        buf[i:i + n] += clip[:n]
    peak = float(np.abs(buf).max())
    if peak > 0.95:
        buf *= 0.95 / peak
    voice = out.with_name(out.stem + "_voice.wav") if bgm_path else out
    with wave.open(str(voice), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(config.RATE)
        w.writeframes((buf * 32767).astype(np.int16).tobytes())
    if bgm_path:
        graph = ("[0:a]asplit=2[v][key];[1:a]volume=0.25[m];"
                 "[m][key]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=400[duck];"
                 "[v][duck]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95")
        ffmpeg.run(["-i", voice, "-stream_loop", "-1", "-i", paths.safe(bgm_path),
                    "-filter_complex", graph, "-t", total_duration_sec, "-ar", config.RATE, out])
    return {"path": paths.rel(out), "duration": total_duration_sec}
