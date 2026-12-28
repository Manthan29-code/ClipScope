import os
from fastmcp import FastMCP
from starlette.responses import JSONResponse
import config
from tools import inspect, edit, voice, subtitles, graphics, timeline, animation, audio_analysis, assets, glb, skills, memory, ui_api

for d in ("raw", "work", "out", "assets", "assets/png", "assets/svg", "assets/jpg", "assets/webp", "assets/glb", "models", "reference", "skills", "memory"):
    (config.ROOT / d).mkdir(parents=True, exist_ok=True)
INSTRUCTIONS = (
    "ClipScope local video studio. Key routing: "
    "Use get_project_state() first to inspect timeline.json, jobs, and assets_index. "
    f"{skills.summary_line()} "
    f"{memory.summary_line()} "
    "Use describe_template(engine, template) before calling render_scene on unfamiliar templates (e.g. Custom3D, MotionScene, SystemDesign). "
    "Use contact_sheet(..., include_audio=True, qa_check=True) for all-in-one video/audio/QA inspection. "
    "Use manage_asset(action='render_png'|'save_svg'|'edit_svg'|'rename') for HTML/SVG/asset creation and edits. "
    "Use render_scene(engine='remotion'|'manim'|'3d') for motion graphics, diagrams, and 3D scenes. "
    "Use apply_overlay for both PNG overlays and burning .srt subtitles. "
    "Use update_scene(..., scenes={...}, delete=True|clear=True) to manage timeline.json, "
    "render_timeline(..., dry_run=True, sync_to_tts=True) to pre-flight check, and get_job_status(..., job_ids=[...], wait_sec=15) to poll."
)
mcp = FastMCP("ClipScope", instructions=INSTRUCTIONS, mask_error_details=False)

TOOLS = [
    inspect.list_media, inspect.get_media_info, inspect.extract_frames,
    inspect.contact_sheet, inspect.view_frame,                                   # Inspection (5)
    audio_analysis.analyze_audio,                                                # Audio Analysis (1)
    edit.trim_and_speed_clip, edit.zoom_focus,
    edit.concat_with_transitions, edit.mux_final_video,                          # Editing (4)
    voice.list_tts_voices, voice.generate_tts, voice.mix_audio_timeline,         # Voice (3)
    subtitles.generate_subtitles, graphics.create_overlay_png,
    graphics.apply_overlay,                                                      # Subtitles & Overlays (3)
    timeline.update_scene, timeline.render_timeline,
    timeline.get_job_status, timeline.get_project_state,                         # Timeline (4)
    animation.describe_template, animation.render_scene,                       # Motion, Manim & 3D (2)
    glb.glb_tool,                                                                # GLB Inspect & Edit (1)
    assets.fetch_asset, assets.manage_asset,                                     # Assets & SVG (2)
    skills.get_skill,                                                            # Workspace Skills (1)
    memory.manage_memory,                                                        # Persistent Memory (1)
]
for fn in TOOLS:
    mcp.tool(fn)


@mcp.custom_route("/health", methods=["GET"])
async def health(_request):
    return JSONResponse({"status": "ok"})


ui_api.register(mcp)

def main() -> None:
    if len(config.SECRET) < 24:
        raise SystemExit("Set MCP_SECRET (24+ random characters)")
    hosts = [config.NGROK_HOST, "127.0.0.1", "localhost", f"127.0.0.1:{config.PORT}"] if config.NGROK_HOST else None
    mcp.run(transport="http", host="127.0.0.1", port=config.PORT,
            path=f"/{config.SECRET}/mcp", stateless_http=True,
            uvicorn_config={"access_log": False},
            allowed_hosts=hosts)


if __name__ == "__main__":
    if os.getenv("CLIPSCOPE_WATCH") == "1":
        main()
    else:
        try:
            from watchfiles import run_process
        except ImportError:
            main()
        else:
            os.environ["CLIPSCOPE_WATCH"] = "1"
            run_process(".env", "server.py", "config.py", "tools", "core", target=main)
