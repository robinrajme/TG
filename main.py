#!/usr/bin/env python3
# 🎥 Telegram Downloader Bot (By EMon-BHai) — Multi-token concurrent runner
# Website: https://emonbhai.xyz
# Works on Termux & Hosting (YouTube / Facebook / Instagram / TikTok)
# Modified to accept multiple tokens and run each bot concurrently without blocking.

import os
import sys
import asyncio
from functools import partial
from yt_dlp import YoutubeDL
from aiohttp import web
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

# ----------- Setup -----------
DOWNLOAD_PATH = "/sdcard/Download/EmonDownloader" if os.path.exists("/sdcard") else "./downloads"
os.makedirs(DOWNLOAD_PATH, exist_ok=True)

HTML_PAGE = """
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>🎬 Telegram Downloader Bot | By EMon-BHai</title>
<style>
body {
    background: #000;
    color: #0ff;
    font-family: monospace;
    text-align: center;
    padding: 40px;
}
textarea {
    padding: 10px;
    width: 80%;
    height: 120px;
    border-radius: 8px;
    border: 1px solid #0ff;
    background: #111;
    color: #0ff;
    margin: 10px;
    resize: vertical;
}
button {
    padding: 10px 25px;
    background: #0ff;
    border: none;
    border-radius: 8px;
    cursor: pointer;
    color: #000;
    font-weight: bold;
}
h1 { color: #0ff; }
a { color: #0ff; text-decoration: none; }
footer { margin-top: 40px; color: #999; font-size: 14px; }
.note { color: #fff; margin-bottom: 8px; }
</style>
</head>
<body>
<h1>🎬 Telegram Downloader Bot</h1>
<p class="note">Paste one Bot Token per line. You can paste multiple tokens and start them all at once.</p>
<form action="/start" method="POST">
<textarea name="tokens" placeholder="Paste one Bot token per line..."></textarea>
<br><button type="submit">🚀 Start Bots</button>
</form>
<footer>
By <b>EMon-BHai</b> | 🌐 <a href="https://emonbhai.xyz" target="_blank">emonbhai.xyz</a>
</footer>
</body>
</html>
"""

# Registry to keep running bot applications and tasks
# key: short_token (first 8 chars) ; value: {'token': token, 'app': Application, 'task': asyncio.Task}
bot_registry = {}
registry_lock = asyncio.Lock()

loop = asyncio.get_event_loop()

# ----------- Downloader (blocking) -----------
def _download_sync(url, quality="best"):
    """
    Blocking download executed in an executor to avoid blocking the event loop.
    Returns the filepath (string) or raises.
    """
    ydl_opts = {
        "outtmpl": f"{DOWNLOAD_PATH}/%(title)s.%(ext)s",
        "format": quality,
        "quiet": True,
        "noplaylist": True,
        "retries": 3,
    }
    with YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        # prepare_filename works on the info dict
        return ydl.prepare_filename(info)

async def download_video_async(url, quality="best"):
    # run blocking download in default ThreadPool executor
    func = partial(_download_sync, url, quality)
    return await loop.run_in_executor(None, func)

# ----------- Telegram Bot Logic (works per-Application) -----------
async def start_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = (
        "🎉 *Welcome to Telegram Downloader Bot!*\n\n"
        "🌐 Powered by [EMon-BHai](https://emonbhai.xyz)\n\n"
        "🎥 Send me any video link (YouTube / Facebook / Instagram / TikTok)\n\n"
        "👇 I’ll give you options to download as:\n"
        "🎬 *Video*  or  🎵 *Audio*"
    )
    await update.message.reply_text(msg, parse_mode="Markdown", disable_web_page_preview=True)

async def ask_format(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text:
        return
    url = update.message.text.strip()
    if not ("http://" in url or "https://" in url):
        await update.message.reply_text("⚠️ Please send a valid video link.")
        return

    context.user_data["url"] = url
    keyboard = [
        [InlineKeyboardButton("🎥 Video", callback_data="video"),
         InlineKeyboardButton("🎵 Audio", callback_data="audio")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text("Select your format:", reply_markup=reply_markup)

async def button_click(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    url = context.user_data.get("url")
    if not url:
        await query.edit_message_text("❌ No link found! Send again.")
        return

    choice = query.data
    await query.edit_message_text("⏬ Downloading... Please wait!")

    try:
        quality = "bestaudio" if choice == "audio" else "best"
        # use async downloader to avoid blocking
        filepath = await download_video_async(url, quality)
        if filepath and os.path.exists(filepath):
            if choice == "audio":
                # reply_audio expects file-like; open in binary
                with open(filepath, "rb") as f:
                    await query.message.reply_audio(
                        audio=f,
                        caption="✅ Audio Download Complete\nBy [EMon-BHai](https://emonbhai.xyz)",
                        parse_mode="Markdown"
                    )
            else:
                with open(filepath, "rb") as f:
                    await query.message.reply_video(
                        video=f,
                        caption="✅ Video Download Complete\nBy [EMon-BHai](https://emonbhai.xyz)",
                        parse_mode="Markdown"
                    )
        else:
            await query.message.reply_text("❌ Download failed. Try again.")
    except Exception as e:
        # Detailed error to user (optional)
        await query.message.reply_text(f"⚠️ Download error: {e}")

# ----------- Bot Runner per token -----------
async def run_single_bot(token: str):
    """
    Create and run a single Application (bot). This function should be scheduled as a task.
    It will remain running until cancelled or an exception occurs.
    """
    short = token[:8]
    try:
        app = ApplicationBuilder().token(token).build()
        # add handlers
        app.add_handler(CommandHandler("start", start_cmd))
        app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, ask_format))
        app.add_handler(CallbackQueryHandler(button_click))

        # initialize and start the bot
        await app.initialize()
        await app.start()
        # note: start_polling is fine for background polling
        await app.updater.start_polling()

        # store app in registry so we can manage it later
        async with registry_lock:
            bot_registry[short] = {"token": token, "app": app, "task": asyncio.current_task()}

        print(f"🤖 Bot [{short}] started and polling.")
        # keep the task alive until cancelled
        while True:
            await asyncio.sleep(3600)

    except asyncio.CancelledError:
        # Task cancelled -> shutdown app gracefully
        print(f"🛑 Bot [{short}] cancelled, shutting down.")
        try:
            await app.updater.stop_polling()
            await app.stop()
            await app.shutdown()
        except Exception:
            pass
        raise

    except Exception as e:
        print(f"⚠️ Bot [{short}] error: {e}")
    finally:
        # cleanup from registry
        async with registry_lock:
            if short in bot_registry and bot_registry[short].get("app") is app:
                bot_registry.pop(short, None)
        print(f"ℹ️ Bot [{short}] stopped.")

# ----------- Web Interface -----------
async def handle_root(request):
    return web.Response(text=HTML_PAGE, content_type="text/html")

async def handle_start(request):
    """
    Expects form field 'tokens' -> newline separated bot tokens.
    Starts each token as a separate background task.
    """
    data = await request.post()
    tokens_raw = data.get("tokens", "")
    if not tokens_raw:
        return web.Response(text="❌ No tokens provided! Paste one token per line.", content_type="text/plain")

    # split tokens by newlines/commas/spaces and filter empty
    tokens = []
    for line in tokens_raw.splitlines():
        line = line.strip()
        if not line:
            continue
        # also allow comma separated in a line
        for part in line.split(","):
            tok = part.strip()
            if tok:
                tokens.append(tok)

    started = []
    already = []
    failed = []
    for tok in tokens:
        short = tok[:8]
        async with registry_lock:
            if short in bot_registry:
                already.append(short)
                continue
            # create task
            task = asyncio.create_task(run_single_bot(tok))
            # tentatively store (task will update its app later)
            bot_registry[short] = {"token": tok, "app": None, "task": task}
            started.append(short)

    resp_lines = []
    if started:
        resp_lines.append("✅ Started bots: " + ", ".join(started))
    if already:
        resp_lines.append("ℹ️ Already running: " + ", ".join(already))
    if failed:
        resp_lines.append("⚠️ Failed to start: " + ", ".join(failed))

    resp_lines.append("\nOpen Telegram and type /start in each bot.")
    resp_text = "\n".join(resp_lines)
    return web.Response(text=resp_text, content_type="text/plain")

async def handle_status(request):
    """
    Simple status page showing which bots are running.
    """
    async with registry_lock:
        lines = []
        if not bot_registry:
            lines.append("No bots running.")
        else:
            for short, info in bot_registry.items():
                task = info.get("task")
                status = "running" if task and not task.done() else "stopped"
                lines.append(f"{short} — {status}")
    return web.Response(text="\n".join(lines), content_type="text/plain")

# Optional: endpoint to stop a bot by short token (first 8 chars)
async def handle_stop(request):
    data = await request.post()
    short = (data.get("short") or "").strip()
    if not short:
        return web.Response(text="Provide 'short' (first 8 chars of token).", content_type="text/plain")
    async with registry_lock:
        info = bot_registry.get(short)
        if not info:
            return web.Response(text=f"No bot with id {short}", content_type="text/plain")
        task = info.get("task")
        if task and not task.done():
            task.cancel()
            return web.Response(text=f"Cancelling bot {short}", content_type="text/plain")
        else:
            return web.Response(text=f"Bot {short} not running", content_type="text/plain")

# ----------- Main (web + management) -----------
async def main():
    app = web.Application()
    app.router.add_get("/", handle_root)
    app.router.add_post("/start", handle_start)
    app.router.add_get("/status", handle_status)
    app.router.add_post("/stop", handle_stop)

    print("🌐 Web Dashboard running at http://0.0.0.0:8080")
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", 8080)
    await site.start()

    # keep main task alive
    try:
        while True:
            await asyncio.sleep(3600)
    finally:
        # On shutdown, cancel all bot tasks gracefully
        async with registry_lock:
            for short, info in list(bot_registry.items()):
                task = info.get("task")
                if task and not task.done():
                    task.cancel()
            # wait a bit for cancellations
            await asyncio.sleep(2)

if __name__ == "__main__":
    try:
        loop.run_until_complete(main())
    except KeyboardInterrupt:
        print("\n🛑 Server stopped by user.")
