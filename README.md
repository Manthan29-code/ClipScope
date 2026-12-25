<p align="center">
  <img src="assets/logo.svg" alt="ClipScope Logo" width="150" />
</p>

# ClipScope

**Turn Gemini into your personal video editor, voiceover studio, and motion-graphics engine—running 100% on your own PC.**

No cloud video queues. No watermarks. No manual timeline dragging.  
Describe the video you want—using raw camera clips, a reference video, or just a prompt—and let Gemini inspect your footage, write the script, animate diagrams, generate voiceovers, sync subtitles, and render a web-ready 1080p MP4 straight to your disk.

---

## What We Made

**ClipScope** is a local **FastMCP** server (`server.py`) exposed securely over `ngrok` that gives Gemini (or any HTTP MCP client) **20+ specialized video production tools** sandboxed inside `workspace/`.

Gemini acts as the **director** (deciding cuts, pacing, scripts, and visuals), while your PC does the **heavy lifting** using FFmpeg, `edge-tts`, `faster-whisper`, Manim, and Remotion.

---

## What It Can Do

| Capability | Tools | What It Delivers |
|---|---|---|
| **Vision & Inspection** | `list_media`, `get_media_info`, `extract_frames`, `contact_sheet`, `view_frame` | Lets Gemini *see* your raw clips and reference videos via 4×4 timestamped contact sheets and resized frames. |
| **Reference Audio Analysis** | `transcribe_audio`, `analyze_audio_pace` | Locally transcribes speech (`faster-whisper`) and detects pauses/speech ratio so Gemini can match a reference video's script and pacing. |
| **Video Editing** | `trim_and_speed_clip`, `zoom_focus`, `concat_with_transitions`, `mux_final_video` | Cuts, speed-ramps (`0.5x`–`8x`), eases smooth zooms, joins clips with crossfades, and normalizes everything to `1920x1080 @ 30fps`. |
| **Voice & Audio Mixing** | `list_tts_voices`, `generate_tts`, `mix_audio_timeline` | Generates `edge-tts` neural voiceovers with word-level timestamps (`.words.json`) and sidechain-ducks background music under speech. |
| **Subtitles & Overlays** | `generate_subtitles`, `burn_subtitles`, `create_overlay_png`, `apply_overlay` | Builds synced `.srt` subtitles from word timings, burns them in, and composites transparent lower-third banners. |
| **Auto Voice-Synced Timeline** | `update_scene`, `render_timeline`, `get_job_status` | Voices every scene first, fits clip speeds (`0.75x`–`1.5x`) to narration, applies per-scene `zoom` and `overlay`, burns subtitles, and renders in the background. |
| **Motion Graphics (Remotion)** | `render_motion_graphic` | Renders 8 preset templates (`Intro`, `Outro`, `FeatureCard`, `BulletList`, `StatCounter`, `SplitCompare`, `CodeBlock`, `CallToAction`) or falls back to the general JSON-driven `MotionScene` engine. |
| **Algorithm & System Diagrams (Manim)** | `render_manim_animation` | Animates `BubbleSort`, `BinaryTree`, `GraphBFS`, `Flowchart`, and `SystemDesign` (packet-flow architecture diagrams) with plain text—no LaTeX required. |
| **3D Device Mockups & Scenes** | `render_3d_showcase`, `render_3d_scene` | Renders `PhoneRotate`, `FloatingScreen`, `GlbShowcase`, `LaptopShowcase`, `ServerRack3D`, `FloatingCards3D`, and prompt-driven `Custom3D` using Three.js. |
| **Asset Ingestion, SVG & `.glb` Tools** | `fetch_asset`, `render_asset_png`, `save_svg`, `edit_svg`, `rename_asset`, `inspect_glb`, `edit_glb` | Downloads images/SVGs/3D models (with SSRF checks), creates/edits/renames SVGs, renders HTML/SVG to PNG, persists asset descriptions in `assets_index.json`, and inspects/edits `.glb` models. |

---

## How It Works

```mermaid
flowchart LR
    G["Gemini / MCP Client"] -->|"HTTPS + MCP_SECRET"| N["ngrok Tunnel"]
    N --> S["server.py (FastMCP)"]
    S --> P["core/paths.py (Workspace Sandbox)"]
    S --> T["Video / Audio / Animation Tools"]
    T --> FF["FFmpeg + edge-tts + faster-whisper"]
    T --> MN["Manim (Python Diagrams)"]
    T --> RM["Remotion (React + Three.js)"]
    FF & MN & RM --> OUT["workspace/out/*.mp4"]
```

1. **Sandboxed by design:** Every file path passes through [core/paths.py](file:///c:/MyProject/ClipScope/core/paths.py) so tools can only read/write inside `WORKSPACE_ROOT` and never overwrite existing files.
2. **Template-safe rendering:** Remotion and Manim only accept validated JSON props—Gemini never executes arbitrary code on your machine.
3. **Zero audio/subtitle drift:** `timeline.py` measures each generated voiceover first, fits each clip's duration, and subtracts crossfade overlaps (`0.5s`) when scheduling audio and `.srt` subtitles.

---

## How to Configure

See [CONFIGURATION.md](file:///c:/MyProject/ClipScope/CONFIGURATION.md) for the full step-by-step setup. Quick version:

1. **Install Python dependencies (`uv`):**
   ```powershell
   uv sync
   ```
2. **Install Remotion dependencies (for 2D/3D motion graphics):**
   ```powershell
   cd remotion
   npm install
   cd ..
   ```
3. **Create `.env` from `.env.example`** and generate your secret once:
   ```powershell
   uv run python -c "import secrets; print(secrets.token_urlsafe(32))"
   ```
   Fill in [.env](file:///c:/MyProject/ClipScope/.env):
   ```env
   WORKSPACE_ROOT=C:/MyProject/ClipScope/workspace
   MCP_SECRET=your_generated_24plus_char_secret
   PORT=8000
   NGROK_HOST=your-name.ngrok-free.app
   FONT_FILE=C:/Windows/Fonts/arialbd.ttf
   ```

---

## How to Use

### 1. Start `ngrok` and the MCP Server
**Terminal 1:**
```powershell
ngrok http 8000
```
Copy the forwarding hostname (without `https://`) into `NGROK_HOST=` in `.env`.

**Terminal 2:**
```powershell
uv run python server.py
```
*(Automatically hot-reloads whenever `.env` or Python files change if `watchfiles` is installed.)*

### 2. Connect to Gemini
Add this URL as your custom MCP server in Gemini:
```text
https://<NGROK_HOST>/<MCP_SECRET>/mcp
```

### 3. Drop Media & Prompt Gemini
Place any raw clips or reference videos in `workspace/raw/`, then try prompts from [gemini_test_prompts.md](file:///c:/MyProject/ClipScope/Plan/gemini_test_prompts.md)—for example:
- **Raw clips + voice + subtitles:** *"List `raw/`, inspect `raw/1.mp4` and `raw/2.mp4`, build a 2-scene timeline with voiceover, and render with burned subtitles."*
- **Pure prompt explainer (no raw footage):** *"Render a `MotionScene` intro, a `SystemDesign` Cache-Aside animation, and a `BulletList` summary, then combine them with voiceover and subtitles."*
- **Reference-matched video:** *"Transcribe `raw/ref.mp4`, analyze its audio pace, and build a matching Bubble Sort explainer."*

---

## Running Tests

```powershell
uv run pytest -v
```

*(Project implementation log: [feature_completion_file.md](file:///c:/MyProject/ClipScope/Plan/feature_completion_file.md))*
