import os
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
import random
import google.generativeai as genai
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

BOT_TOKEN = os.environ.get("BOT_TOKEN")
GEMINI_KEY = os.environ.get("GEMINI_API_KEY")

genai.configure(api_key=GEMINI_KEY)
model = genai.GenerativeModel("gemini-3.8-flash")

MOTIVATIONS = [
    "হার মানা যাবে না, আজকের কষ্টই কালকের সফলতা। 💪",
    "ছোট ছোট চেষ্টাই একদিন বড় সফলতা নিয়ে আসে।",
    "তুমি পারবা, শুধু শুরুটা করো।",
    "আল্লাহ কখনো পরিশ্রমীকে নিরাশ করেন না।",
    "আজকে ১% ভালো করো, ১ বছর পর ৩৬৫% এগিয়ে যাবা।"
]

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "আসসালামু আলাইকুম! 🤖\nআমি Social Motivation AI Bot\n\n২টা কাজ করতে পারি:\n1. /motivation - মোটিভেশন দিবো\n2. যেকোনো প্রশ্ন লিখো, আমি AI দিয়ে উত্তর দিবো"
    )

async def motivation(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(random.choice(MOTIVATIONS))

async def ai_reply(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_text = update.message.text
    try:
        response = model.generate_content(f"তুমি একজন বাংলা মোটিভেশনাল AI। বাংলায় সহজ করে উত্তর দাও: {user_text}")
        await update.message.reply_text(response.text)
    except Exception as e:
        print("GEMINI ERROR:", e)
        await update.message.reply_text("একটু সমস্যা হয়েছে, আবার চেষ্টা করো।")

def keep_alive():
    port = int(os.environ.get("PORT", 10000))
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"Bot is alive!")
        def log_message(self, *args):
            pass
    threading.Thread(target=HTTPServer(("0.0.0.0", port), Handler).serve_forever, daemon=True).start()

def main():
    keep_alive()
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("motivation", motivation))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, ai_reply))
    print("Bot Running...")
    app.run_polling()

if __name__ == "__main__":
    main()
