#!/usr/bin/env python3
# 🎥 Telegram Downloader Bot (By EMon-BHai)
# Website: https://emonbhai.xyz
# Works on Termux & Hosting (YouTube / Facebook / Instagram / TikTok)

import os
import sys
import asyncio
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
input {
    padding: 10px;
    width: 80%;
    border-radius: 8px;
    border: 1px solid #0ff;
    background: #111;
    color: #0ff;
    margin: 10px;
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
</style>
</head>
<body>
<h1>🎬 Telegram Downloader Bot</h1>
<p>Enter your Telegram Bot Token:</p>
<form action="/start" method="POST">
<input type="text" name="token" placeholder="BotFather Token Here..." required>
<br><button type="submit">🚀 Start Bot</button>
</form>
<footer>
By <b>EMon-BHai</b> | 🌐 <a href="https://emonbhai.xyz" target="_blank">emonbhai.xyz</a>
</footer>
</body>
</html>
"""

bot_app = None
loop = asyncio.get_event_loop()

# ----------- Downloader -----------
def download_video(url, quality="best"):
    ydl_opts = {
        "outtmpl": f"{DOWNLOAD_PATH}/%(title)s.%(ext)s",
        "format": quality,
        "quiet": True,
        "noplaylist": True,
        "retries": 3,
    }
    with YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        return ydl.prepare_filename(info)

# ----------- Telegram Bot Logic -----------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = (
        "🎉 *Welcome to Telegram Downloader Bot!*\n\n"
        "🌐 Powered by [EMon-BHai](https://emonbhai.xyz)\n\n"
        "🎥 Send me any video link (YouTube / Facebook / Instagram / TikTok)\n\n"
        "👇 I’ll give you options to download as:\n"
        "🎬 *Video*  or  🎵 *Audio*"
    )
    await update.message.reply_text(msg, parse_mode="Markdown", disable_web_page_preview=True)

async def ask_format(update: Update, context: ContextTypes.DEFAULT_TYPE):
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
        filepath = download_video(url, quality)
        if filepath and os.path.exists(filepath):
            if choice == "audio":
                await query.message.reply_audio(
                    audio=open(filepath, "rb"),
                    caption="✅ Audio Download Complete\nBy [EMon-BHai](https://emonbhai.xyz)",
                    parse_mode="Markdown"
                )
            else:
                await query.message.reply_video(
                    video=open(filepath, "rb"),
                    caption="✅ Video Download Complete\nBy [EMon-BHai](https://emonbhai.xyz)",
                    parse_mode="Markdown"
                )
        else:
            await query.message.reply_text("❌ Download failed. Try again.")
    except Exception as e:
        await query.message.reply_text(f"⚠️ Download error: {e}")

# ----------- Web Interface -----------
async def handle_root(request):
    return web.Response(text=HTML_PAGE, content_type="text/html")

async def handle_start(request):
    data = await request.post()
    token = data.get("token")
    if not token:
        return web.Response(text="❌ Token missing!", content_type="text/plain")
    loop.create_task(run_bot(token))
    return web.Response(text="✅ Bot started successfully!\n\nOpen Telegram and type /start\n\nBy EMon-BHai", content_type="text/plain")

# ----------- Bot Runner -----------
async def run_bot(token):
    global bot_app
    if bot_app:
        await bot_app.shutdown()
    try:
        bot_app = ApplicationBuilder().token(token).build()
        bot_app.add_handler(CommandHandler("start", start))
        bot_app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, ask_format))
        bot_app.add_handler(CallbackQueryHandler(button_click))
        print(f"🤖 Bot connected successfully with token: {token[:10]}********")
        await bot_app.initialize()
        await bot_app.start()
        await bot_app.updater.start_polling()
    except Exception as e:
        print(f"⚠️ Bot error: {e}")

# ----------- Main -----------
async def main():
    app = web.Application()
    app.router.add_get("/", handle_root)
    app.router.add_post("/start", handle_start)
    print("🌐 Web Dashboard running at http://localhost:8080")
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", 8080)
    await site.start()
    while True:
        await asyncio.sleep(3600)

if __name__ == "__main__":
    try:
        loop.run_until_complete(main())
    except KeyboardInterrupt:
        print("\n🛑 Server stopped by user.")
                  
