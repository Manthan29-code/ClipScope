import os
from fastmcp import FastMCP
from starlette.responses import JSONResponse
import config
from tools import inspect, edit, voice, subtitles, graphics, timeline, animation, audio_analysis, assets, glb

for d in ("raw", "work", "out", "assets", "assets/png", "assets/svg", "assets/jpg", "assets/webp", "assets/glb", "models", "reference"):
    (config.ROOT / d).mkdir(parents=True, exist_ok=True)
mcp = FastMCP("ClipScope", mask_error_details=False)

# Add each part's tools here as you finish it
TOOLS = [
    inspect.list_media, inspect.get_media_info, inspect.extract_frames,
    inspect.contact_sheet, inspect.view_frame,                                   # Part 1
    edit.trim_and_speed_clip, edit.zoom_focus,
    edit.concat_with_transitions, edit.mux_final_video,                          # Part 2
    voice.list_tts_voices, voice.generate_tts, voice.mix_audio_timeline,         # Part 3
    subtitles.generate_subtitles, subtitles.burn_subtitles,
    graphics.create_overlay_png, graphics.apply_overlay,                         # Part 4
    timeline.update_scene, timeline.delete_scene, timeline.clear_timeline,
    timeline.render_timeline, timeline.get_job_status, timeline.get_project_state,  # Part 5
    graphics.render_motion_graphic,                                              # Part 6
    animation.render_manim_animation,                                            # Part 7
    animation.render_3d_showcase,                                                # Part 8
    audio_analysis.transcribe_audio, audio_analysis.analyze_audio_pace,          # Part 9
    assets.fetch_asset, assets.render_asset_png,
    assets.save_svg, assets.edit_svg, assets.rename_asset,                       # SVG & Asset Memory
    animation.render_3d_scene,                                                   # Part 12
    glb.inspect_glb, glb.edit_glb,                                               # Part 13
]
for fn in TOOLS:
    mcp.tool(fn)


@mcp.custom_route("/health", methods=["GET"])
async def health(_request):
    return JSONResponse({"status": "ok"})

def main() -> None:
    if len(config.SECRET) < 24:
        raise SystemExit("Set MCP_SECRET (24+ random characters)")
    mcp.run(transport="http", host="127.0.0.1", port=config.PORT,
            path=f"/{config.SECRET}/mcp", stateless_http=True,
            uvicorn_config={"access_log": False},
            allowed_hosts=[config.NGROK_HOST] if config.NGROK_HOST else None)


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
