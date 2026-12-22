# Configuration Guide

ClipScope MCP reads its settings from `.env` in the project root (`c:\MyProject\ClipScope\.env`).  
If `.env` does not exist yet, copy `.env.example` to `.env`.

> **Hot-reloading `.env`:** [config.py](file:///c:/MyProject/ClipScope/config.py) uses `load_dotenv(override=True)`, and you can run the server with `watchfiles` so saving `.env` automatically restarts `server.py` with the new values.

---

## 1. Generate `MCP_SECRET`

`MCP_SECRET` is a random password embedded in your server's URL path (`/{MCP_SECRET}/mcp`) so only you can access your local tools over `ngrok`. It must be **at least 24 characters** long.

Run this command in `c:\MyProject\ClipScope`:

```powershell
uv run python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Copy the printed string and paste it into `.env` right after `MCP_SECRET=` (no spaces or quotes):

```env
MCP_SECRET=your_generated_secret_here
```

Save and reuse this secret if you want your Gemini MCP connector URL to stay the same across restarts.

---

## 2. Start `ngrok` and Set `NGROK_HOST`

In **Terminal 1**, expose port `8000` (or whatever `PORT` you configured):

```powershell
ngrok http 8000
```

`ngrok` will print a forwarding URL such as `https://abc123.ngrok-free.app`.  
Copy **only the hostname** (without `https://` and without any trailing `/`) and paste it into `.env`:

```env
NGROK_HOST=abc123.ngrok-free.app
```

> **Why is `NGROK_HOST` needed?** FastMCP validates the HTTP `Host` header against DNS-rebinding attacks. Without `NGROK_HOST` matching your ngrok domain, requests through ngrok return an **HTTP 421** error.

---

## 3. Environment Variables Reference

| Variable | Example / Default | Description |
|---|---|---|
| `WORKSPACE_ROOT` | `C:/MyProject/ClipScope/workspace` | Single folder the MCP server is allowed to read/write (`raw/`, `work/`, `out/`). Must be one folder path (not comma-separated). |
| `MCP_SECRET` | *(24+ char random string)* | Secret path segment for the MCP endpoint (`/{MCP_SECRET}/mcp`). |
| `PORT` | `8000` | Local port the MCP HTTP server listens on. Must match the port passed to `ngrok http <PORT>`. |
| `NGROK_HOST` | `abc123.ngrok-free.app` | Hostname from `ngrok` (no `https://`). |
| `FONT_FILE` | `C:/Windows/Fonts/arialbd.ttf` | TrueType font used for overlay banners (Part 4). Change if you need a different style or non-Latin script support (e.g. Hindi/Gujarati). |

---

## 4. Start the Server and Connect Gemini

In **Terminal 2** (inside `c:\MyProject\ClipScope`):

```powershell
# Standard start:
uv run python server.py

# Hot-reload mode (auto-restarts whenever .env, server.py, config.py, tools/, or core/ change):
uv run watchfiles "python server.py" .env server.py config.py tools core
```

In your Gemini / MCP client, add this custom MCP server URL:

```text
https://<NGROK_HOST>/<MCP_SECRET>/mcp
```

*(Replace `<NGROK_HOST>` and `<MCP_SECRET>` with the values from your `.env` file.)*
