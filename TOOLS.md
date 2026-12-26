# ClipScope MCP — Consolidated Tools Reference (24 Tools)

All **24** tools registered in [server.py](file:///c:/MyProject/ClipScope/server.py) are sandboxed inside `WORKSPACE_ROOT` via [core/paths.py](file:///c:/MyProject/ClipScope/core/paths.py).

| # | Tool | Module | Mode | Purpose |
|---|---|---|---|---|
| 1 | `list_media` | [tools/inspect.py](file:///c:/MyProject/ClipScope/tools/inspect.py) | Sync | Recursively lists supported media/SVG/GLB files in a workspace folder. |
| 2 | `get_media_info` | [tools/inspect.py](file:///c:/MyProject/ClipScope/tools/inspect.py) | Sync | Probes duration, width, height, FPS, and audio stream presence. |
| 3 | `extract_frames` | [tools/inspect.py](file:///c:/MyProject/ClipScope/tools/inspect.py) | Sync | Saves numbered JPEG frames from a video time range. |
| 4 | `contact_sheet` | [tools/inspect.py](file:///c:/MyProject/ClipScope/tools/inspect.py) | Sync | Saves a 4×4 timestamped grid (`work/contact_<stem>.jpg`) and returns its path/stats. |
| 5 | `view_frame` | [tools/inspect.py](file:///c:/MyProject/ClipScope/tools/inspect.py) | Sync | Returns a resized image to the AI client for visual inspection. |
| 6 | `analyze_audio` | [tools/audio_analysis.py](file:///c:/MyProject/ClipScope/tools/audio_analysis.py) | Sync | Measures silence/speech ratio and optionally transcribes speech (`faster-whisper`). |
| 7 | `trim_and_speed_clip` | [tools/edit.py](file:///c:/MyProject/ClipScope/tools/edit.py) | Sync | Trims, speed-ramps/fits to `target_duration`, and normalizes to 1080p/30fps. |
| 8 | `zoom_focus` | [tools/edit.py](file:///c:/MyProject/ClipScope/tools/edit.py) | Sync | Smooth eased zoom to `(x, y)` between `start_sec` and `end_sec`. |
| 9 | `concat_with_transitions` | [tools/edit.py](file:///c:/MyProject/ClipScope/tools/edit.py) | Sync | Joins 2+ normalized clips with `xfade` + `acrossfade`. |
| 10 | `mux_final_video` | [tools/edit.py](file:///c:/MyProject/ClipScope/tools/edit.py) | Sync | Muxes master audio onto video (`+faststart` web-ready MP4). |
| 11 | `list_tts_voices` | [tools/voice.py](file:///c:/MyProject/ClipScope/tools/voice.py) | Sync | Lists `edge-tts` neural voices by locale. |
| 12 | `generate_tts` | [tools/voice.py](file:///c:/MyProject/ClipScope/tools/voice.py) | Sync | Generates speech MP3 + `.words.json` word timings (with 3x retry). |
| 13 | `mix_audio_timeline` | [tools/voice.py](file:///c:/MyProject/ClipScope/tools/voice.py) | Sync | Mixes scheduled speech clips and sidechain-ducks BGM. |
| 14 | `generate_subtitles` | [tools/subtitles.py](file:///c:/MyProject/ClipScope/tools/subtitles.py) | Sync | Builds a synced `.srt` file from `.words.json` timings. |
| 15 | `create_overlay_png` | [tools/graphics.py](file:///c:/MyProject/ClipScope/tools/graphics.py) | Sync | Renders a transparent 1920×1080 lower-third banner PNG. |
| 16 | `apply_overlay` | [tools/graphics.py](file:///c:/MyProject/ClipScope/tools/graphics.py) | Sync | Composites a `.png` overlay or burns an `.srt` subtitle file onto video. |
| 17 | `update_scene` | [tools/timeline.py](file:///c:/MyProject/ClipScope/tools/timeline.py) | Sync | Adds/updates a scene, deletes one (`delete=True`), or clears all (`clear=True`). |
| 18 | `render_timeline` | [tools/timeline.py](file:///c:/MyProject/ClipScope/tools/timeline.py) | Job | Pre-validates scenes and runs TTS + edit + mix + subtitles in background. |
| 19 | `get_job_status` | [tools/timeline.py](file:///c:/MyProject/ClipScope/tools/timeline.py) | Sync | Polls a background `job_id` backed by `workspace/jobs.json`. |
| 20 | `get_project_state` | [tools/timeline.py](file:///c:/MyProject/ClipScope/tools/timeline.py) | Sync | Returns `timeline.json`, `jobs.json`, `assets_index.json`, and `work/`/`out/` files. |
| 21 | `render_scene` | [tools/animation.py](file:///c:/MyProject/ClipScope/tools/animation.py) | Job | Unified background renderer (`job_id`) for `engine="remotion"`, `"manim"`, or `"3d"`. |
| 22 | `glb_tool` | [tools/glb.py](file:///c:/MyProject/ClipScope/tools/glb.py) | Sync | Inspects (`action="inspect"`) or edits/recolors (`action="edit"`) `.glb` models. |
| 23 | `fetch_asset` | [tools/assets.py](file:///c:/MyProject/ClipScope/tools/assets.py) | Sync | Downloads `.png`/`.jpg`/`.webp`/`.svg`/`.glb`/`.gltf` into extension subfolders. |
| 24 | `manage_asset` | [tools/assets.py](file:///c:/MyProject/ClipScope/tools/assets.py) | Sync | `render_png`, `save_svg`, `edit_svg`, or `rename` assets with `assets_index.json` sync. |
