import json
from core import ffmpeg, paths


def _stamp(t: float) -> str:
    ms = int(round(t * 1000))
    return f"{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}"


def generate_subtitles(schedule: list[dict], out_srt: str, words_per_line: int = 6) -> dict:
    """Build one .srt from the same schedule used for audio mixing."""
    out, lines = paths.new_file(out_srt), []
    for item in sorted(schedule, key=lambda s: s["start"]):
        mp3 = paths.safe(item["path"])
        words = json.loads(paths.safe(paths.rel(mp3.with_suffix(".words.json"))).read_text(encoding="utf-8"))
        for i in range(0, len(words), words_per_line):
            group = words[i:i + words_per_line]
            lines.append((item["start"] + group[0]["start"], item["start"] + group[-1]["end"],
                          " ".join(w["word"] for w in group)))
    out.write_text("".join(f"{n}\n{_stamp(a)} --> {_stamp(b)}\n{t}\n\n"
                           for n, (a, b, t) in enumerate(lines, 1)), encoding="utf-8")
    return {"path": paths.rel(out), "lines": len(lines)}


def burn_subtitles(video_path: str, srt_path: str, out_mp4: str) -> dict:
    """Draw subtitles permanently on the video."""
    v, srt, out = paths.safe(video_path), paths.safe(srt_path), paths.new_file(out_mp4)
    if not srt.name.replace("_", "").replace("-", "").replace(".", "").isalnum():
        raise ValueError("Use only letters, numbers, - and _ in the subtitle name")
    # run inside the srt folder: avoids Windows drive-letter problems in filters
    ffmpeg.run(["-i", v, "-vf", f"subtitles={srt.name}:force_style='FontSize=18,MarginV=40'",
                *ffmpeg.ENC, out], cwd=srt.parent)
    return {"path": paths.rel(out)}
