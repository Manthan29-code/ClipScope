import os
from pathlib import Path
from dotenv import load_dotenv
import static_ffmpeg

load_dotenv(override=True)
static_ffmpeg.add_paths()

ROOT = Path(os.getenv("WORKSPACE_ROOT", "workspace")).resolve()
SECRET = os.getenv("MCP_SECRET", "")          # long random string, forms part of the URL
PORT = int(os.getenv("PORT", "8000"))
NGROK_HOST = os.getenv("NGROK_HOST", "").strip().removeprefix("https://").removeprefix("http://").rstrip("/")
FONT = os.getenv("FONT_FILE", "C:/Windows/Fonts/arialbd.ttf")
W, H, FPS, RATE = 1920, 1080, 30, 48000
