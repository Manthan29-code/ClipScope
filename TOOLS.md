# ClipScope MCP — Tools Reference (35 Tools)

All tools registered in [server.py](file:///c:/MyProject/ClipScope/server.py) are sandboxed inside `WORKSPACE_ROOT` via [core/paths.py](file:///c:/MyProject/ClipScope/core/paths.py).

---

## 1. Inspection & Vision ([tools/inspect.py](file:///c:/MyProject/ClipScope/tools/inspect.py))

| Tool | Mode | Purpose |
|---|---|---|
| `list_media` | Sync | Recursively lists `.mp4`, `.mov`, `.mkv`, `.mp3`, `.wav`, `.png`, `.jpg`, `.jpeg`, `.webp`, `.svg`, `.glb`, `.gltf` files in a workspace folder (returns `[]` if missing). |
| `get_media_info` | Sync | Probes duration, width, height, FPS, and whether an audio stream exists (`ffprobe`). |
| `extract_frames` | Sync | Saves numbered JPEG frames (`f_001.jpg`, ...) from a video time range (`fps <= 5`, max 200 frames). |
| `contact_sheet` | Sync | Builds a 4×4 timestamped JPEG grid (`work/contact_<stem>.jpg`) and returns its path, duration, and frame count. |
| `view_frame` | Sync | Loads an image (resized to max 1280px) and returns it to the AI client for visual inspection. |

---

## 2. Reference Audio Analysis ([tools/audio_analysis.py](file:///c:/MyProject/ClipScope/tools/audio_analysis.py))

| Tool | Mode | Purpose |
|---|---|---|
| `transcribe_audio` | Sync | Locally transcribes speech using cached `faster-whisper` (`tiny` default, `vad_filter=True`), returning language, duration, full text, and timestamped segments. |
| `analyze_audio_pace` | Sync | Runs FFmpeg `silencedetect` to measure silence gaps and `speech_ratio` for matching reference video pacing. |

---

## 3. Video Editing ([tools/edit.py](file:///c:/MyProject/ClipScope/tools/edit.py))

| Tool | Mode | Purpose |
|---|---|---|
| `trim_and_speed_clip` | Sync | Trims a clip, adjusts speed (`0.5x`–`8x`) or fits to `target_duration` (`0.75x`–`1.5x` + freeze frame), and normalizes to `1920x1080 @ 30fps`. |
| `zoom_focus` | Sync | Applies smooth eased-in/out `zoompan` to `(x, y)` coordinates between `start_sec` and `end_sec`. |
| `concat_with_transitions` | Sync | Joins 2+ normalized clips with `xfade` + `acrossfade` (`fade`, `slideleft`, `slideright`, `wipeleft`, `dissolve`). |
| `mux_final_video` | Sync | Muxes master audio onto video (`-c:v copy`, AAC, `+faststart`), matching video duration. |

---

## 4. Voice & Audio Mixing ([tools/voice.py](file:///c:/MyProject/ClipScope/tools/voice.py))

| Tool | Mode | Purpose |
|---|---|---|
| `list_tts_voices` | Sync | Lists available `edge-tts` neural voices filtered by locale (default `en-IN`). |
| `generate_tts` | Sync | Generates speech MP3 (with 3x retry & atomic write) plus a sibling `.words.json` word-timing file. |
| `mix_audio_timeline` | Sync | Mixes scheduled speech clips at 48kHz stereo and optionally loops & sidechain-ducks background music (`bgm_path`). |

---

## 5. Subtitles & Overlays ([tools/subtitles.py](file:///c:/MyProject/ClipScope/tools/subtitles.py), [tools/graphics.py](file:///c:/MyProject/ClipScope/tools/graphics.py))

| Tool | Mode | Purpose |
|---|---|---|
| `generate_subtitles` | Sync | Builds a synced `.srt` subtitle file from `.words.json` files using the audio mix schedule. |
| `burn_subtitles` | Sync | Permanently burns `.srt` subtitles onto a video. |
| `create_overlay_png` | Sync | Renders a transparent `1920x1080` lower-third banner PNG (title, subtitle, optional badge). |
| `apply_overlay` | Sync | Composites a transparent PNG onto a video between `start_sec` and `end_sec`. |

---

## 6. Timeline & Background Jobs ([tools/timeline.py](file:///c:/MyProject/ClipScope/tools/timeline.py))

| Tool | Mode | Purpose |
|---|---|---|
| `update_scene` | Sync | Adds or updates a scene (`s01`, `s02`, ...) in `workspace/timeline.json` (`video`, `start`, `end`, `text`, `voice`, `rate`, `zoom`, `overlay`). |
| `delete_scene` | Sync | Removes a single scene from `timeline.json`. |
| `clear_timeline` | Sync | Clears all scenes in `timeline.json` for a fresh project. |
| `render_timeline` | Job | Pre-validates all scenes, then queues TTS, speed-fitting, per-scene zooms/overlays, transitions, BGM mix, subtitle burn, and muxing in the background. |
| `get_job_status` | Sync | Polls a background `job_id` (`running`, `done`, `failed`, `unknown`) backed by `workspace/jobs.json`. |
| `get_project_state` | Sync | Returns `timeline.json` scenes, recent jobs (`jobs.json`), remembered assets (`assets_index.json`), and non-zero `work/` & `out/` files. |

---

## 7. Motion Graphics & Diagrams ([tools/graphics.py](file:///c:/MyProject/ClipScope/tools/graphics.py), [tools/animation.py](file:///c:/MyProject/ClipScope/tools/animation.py))

| Tool | Mode | Purpose |
|---|---|---|
| `render_motion_graphic` | Sync | Renders Remotion 2D presets (`Intro`, `Outro`, `FeatureCard`, `BulletList`, `StatCounter`, `SplitCompare`, `CodeBlock`, `CallToAction`) or falls back to general JSON `MotionScene` (including `image` blocks). |
| `render_manim_animation` | Job | Renders plain-text Manim animations (`BubbleSort`, `BinaryTree`, `GraphBFS`, `Flowchart`, `SystemDesign`) normalized to `1920x1080 @ 30fps`. |

---

## 8. 3D Scenes & `.glb` Models ([tools/animation.py](file:///c:/MyProject/ClipScope/tools/animation.py), [tools/glb.py](file:///c:/MyProject/ClipScope/tools/glb.py))

| Tool | Mode | Purpose |
|---|---|---|
| `render_3d_showcase` | Job | Renders `PhoneRotate` or `FloatingScreen` 3D device mockups from a screenshot (`2`–`10s`). |
| `render_3d_scene` | Job | Renders 3D scenes (`GlbShowcase`, `LaptopShowcase`, `ServerRack3D`, `FloatingCards3D`, or prompt-driven `Custom3D` with `spin`/`move`/`bob`/`road`/`animateMeshes`/`playAnimation`, `2`–`30s`). |
| `inspect_glb` | Sync | Inspects a `.glb`/`.gltf` model (including Draco-compressed) and returns meshes, nodes, animations, materials, and bounding box. |
| `edit_glb` | Sync | Scales, rotates, centers, and recolors materials (clearing baseColorTexture on override) and saves to `workspace/models/<out_name>`. |

---

## 9. Asset Ingestion, HTML & SVG Tools ([tools/assets.py](file:///c:/MyProject/ClipScope/tools/assets.py))

| Tool | Mode | Purpose |
|---|---|---|
| `fetch_asset` | Sync | Downloads `.png`/`.jpg`/`.webp`/`.svg`/`.glb`/`.gltf` from a public `http`/`https` URL (SSRF-checked, 25 MB max) into `assets/`, `reference/`, or `models/` (with optional `subfolder` & `description`). |
| `render_asset_png` | Sync | Renders self-contained HTML/CSS/SVG via Remotion's `chrome-headless-shell` into a PNG (`256`–`3840`) in `workspace/assets/`. |
| `save_svg` | Sync | Creates/updates a sanitized `.svg` file (strips `<script>`) in `workspace/assets/[subfolder/]` and records it in `assets_index.json`. |
| `edit_svg` | Sync | Applies text/color/attribute replacements to an existing `.svg` file and updates `assets_index.json`. |
| `rename_asset` | Sync | Safely renames a file inside its workspace folder and updates `assets_index.json`. |
