import config
from core import ffmpeg, paths


def trim_and_speed_clip(video_path: str, start_sec: float, end_sec: float, out_mp4: str,
                        speed: float = 1.0, target_duration: float | None = None,
                        freeze_pad: bool = False) -> dict:
    """Cut a range and change speed. With target_duration the clip is fitted to that length."""
    src, out = paths.safe(video_path), paths.new_file(out_mp4)
    info, length = ffmpeg.probe(src), end_sec - start_sec
    if length <= 0:
        raise ValueError("end_sec must be after start_sec")
    if target_duration:                      # fit video to narration
        speed = 1.0 if (freeze_pad and length < target_duration) else min(1.5, max(0.75, length / target_duration))
    if not 0.5 <= speed <= 8:
        raise ValueError("speed must be between 0.5 and 8")
    dur = ffmpeg.on_frame(target_duration or length / speed)

    vf = f"setpts=(PTS-STARTPTS)/{speed},fps={config.FPS},{ffmpeg.FIT}"
    if target_duration:                      # freeze last frame if still short
        vf += f",tpad=stop_mode=clone:stop_duration={dur}"
    args = ["-ss", start_sec, "-t", length, "-i", src]
    if info["has_audio"]:
        args += ["-map", "0:v:0", "-map", "0:a:0", "-af", f"atempo={speed}"]
    else:                                    # add silence so later joins never fail
        args += ["-f", "lavfi", "-i", f"anullsrc=r={config.RATE}:cl=stereo", "-map", "0:v:0", "-map", "1:a:0"]
    ffmpeg.run([*args, "-vf", vf, "-t", dur, *ffmpeg.ENC, out])
    return {"path": paths.rel(out), "duration": dur, "speed": round(speed, 2)}


def zoom_focus(video_path: str, start_sec: float, end_sec: float, x: int, y: int,
               zoom_factor: float, out_mp4: str) -> dict:
    """Smoothly zoom to point (x, y) of a 1920x1080 frame between two times."""
    src, out = paths.safe(video_path), paths.new_file(out_mp4)
    if not (1 < zoom_factor <= 4 and 0 <= start_sec < end_sec):
        raise ValueError("zoom_factor must be 1-4 and start before end")
    t = f"(on/{config.FPS})"
    ramp = min(0.6, (end_sec - start_sec) / 2)
    p = f"clip(min(({t}-{start_sec})/{ramp},({end_sec}-{t})/{ramp}),0,1)"
    z = f"1+{zoom_factor - 1}*({p})*({p})*(3-2*({p}))"       # ease in and out
    vf = (f"fps={config.FPS},{ffmpeg.FIT},scale={config.W*2}:{config.H*2},"
          f"zoompan=z='{z}':x='clip({x*2}-iw/zoom/2,0,iw-iw/zoom)':"
          f"y='clip({y*2}-ih/zoom/2,0,ih-ih/zoom)':d=1:s={config.W}x{config.H}:fps={config.FPS}")
    ffmpeg.run(["-i", src, "-vf", vf, *ffmpeg.ENC, out])
    return {"path": paths.rel(out), "duration": ffmpeg.probe(out)["duration"]}


def concat_with_transitions(clip_paths: list[str], out_mp4: str, transition_type: str = "fade",
                            duration: float = 0.5) -> dict:
    """Join normalized clips (made by trim_and_speed_clip) with crossfades."""
    clips, out = [paths.safe(c) for c in clip_paths], paths.new_file(out_mp4)
    if transition_type not in {"fade", "slideleft", "slideright", "wipeleft", "dissolve"}:
        raise ValueError("Unknown transition")
    lengths = [ffmpeg.probe(c)["duration"] for c in clips]
    if len(clips) < 2 or min(lengths) <= 2 * duration:
        raise ValueError("Need 2+ clips, each longer than twice the transition")
    args, graph, v, a, offset = [], [], "0:v", "0:a", 0.0
    for c in clips:
        args += ["-i", c]
    for i in range(1, len(clips)):
        offset += lengths[i - 1] - duration      # each fade overlaps two clips
        graph.append(f"[{v}][{i}:v]xfade=transition={transition_type}:duration={duration}:offset={offset:.3f}[v{i}]")
        graph.append(f"[{a}][{i}:a]acrossfade=d={duration}[a{i}]")
        v, a = f"v{i}", f"a{i}"
    ffmpeg.run([*args, "-filter_complex", ";".join(graph), "-map", f"[{v}]", "-map", f"[{a}]", *ffmpeg.ENC, out])
    return {"path": paths.rel(out), "duration": ffmpeg.probe(out)["duration"]}


def mux_final_video(video_path: str, audio_path: str, out_mp4: str) -> dict:
    """Put the master audio on the video; web-ready MP4. Video length wins."""
    v, a, out = paths.safe(video_path), paths.safe(audio_path), paths.new_file(out_mp4)
    dur = ffmpeg.probe(v)["duration"]
    ffmpeg.run(["-i", v, "-i", a, "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy",
                "-af", "apad", "-t", dur, "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out])
    return {"path": paths.rel(out), "duration": dur}
