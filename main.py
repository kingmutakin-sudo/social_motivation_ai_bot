import os
import random
import threading
from datetime import time, timezone
from flask import Flask
import google.generativeai as genai
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

BOT_TOKEN = os.environ.get("BOT_TOKEN")
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")

genai.configure(api_key=GEMINI_API_KEY)
model = genai.GenerativeModel("gemini-2.5-flash-lite")

# ৩. মেমোরি: কার সাথে কি কথা হইছে মনে রাখবে
user_memory = {}
# ১. যারা বট ব্যবহার করছে, তাদের সকাল ৮টায় মেসেজ যাবে
subscribers = set()

quotes = [
    "তুমি পারবা না ভাবলেই হেরে গেলা, চেষ্টা করলেই অর্ধেক জিত।",
    "আজকের ছোট চেষ্টাটাই কালকের বড় সাফল্য।",
    "হাল ছেড়ো না, সবচেয়ে অন্ধকার রাতের পরেই ভোর আসে।",
    "নিজেকে অন্যের সাথে তুলনা করো না, গতকালের নিজের সাথে করো।",
    "সফলতা মানে পড়ে গিয়ে আবার উঠে দাঁড়ানো।",
]

app = Flask(__name__)
@app.route('/')
def home():
    return "Bot is alive!"

def run_flask():
    app.run(host='0.0.0.0', port=10000)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    subscribers.add(update.effective_chat.id)
    await update.message.reply_text("আসসালামু আলাইকুম! আমি তোমার Motivation Bot।\n\n/motivation - মন ভালো করার কথা\n/quote - বিখ্যাত উক্তি\n\nআর এমনি মনের কথা লিখলেও আমি উত্তর দিবো, আগের কথাও মনে রাখবো। প্রতিদিন সকাল ৮টায় নিজে নিজে একটা মেসেজও পাঠাবো।")

async def motivation(update: Update, context: ContextTypes.DEFAULT_TYPE):
    subscribers.add(update.effective_chat.id)
    await update.message.reply_text(random.choice(quotes))

# ২. /quote কমান্ড
async def quote(update: Update, context: ContextTypes.DEFAULT_TYPE):
    subscribers.add(update.effective_chat.id)
    try:
        response = model.generate_content("বাংলায় একটা বিখ্যাত মোটিভেশনাল উক্তি দাও, কার উক্তি সেটাও লিখো। শুধু উক্তিটাই দাও।")
        await update.message.reply_text(response.text)
    except Exception as e:
        print("GEMINI ERROR:", e, flush=True)
       await update.message.reply_text(random.choice(quotes))

async def chat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    subscribers.add(update.effective_chat.id)
    user_id = update.effective_user.id
    text = update.message.text

    history = user_memory.get(user_id, [])
    history_text = "\n".join(history[-10:])

    prompt = f"""তুমি একজন বন্ধুসুলভ মোটিভেশনাল বন্ধু। বাংলায় ছোট করে উত্তর দাও।
আগের কথা:
{history_text}
ব্যবহারকারী এখন বললো: {text}"""

    try:
        response = model.generate_content(prompt)
        reply = response.text
        history.append(f"ব্যবহারকারী: {text}")
        history.append(f"বট: {reply}")
        user_memory[user_id] = history[-20:]
        await update.message.reply_text(reply)
    except Exception as e:
        print("GEMINI ERROR:", e, flush=True)
        await update.message.reply_text("একটু সমস্যা হইছে, আবার চেষ্টা করো।")

# ১. প্রতিদিন সকাল ৮টা (বাংলাদেশ সময় = UTC রাত ২টা)
async def morning_message(context: ContextTypes.DEFAULT_TYPE):
    text = "সুপ্রভাত! ☀️\n\n" + random.choice(quotes)
    for chat_id in subscribers:
        try:
            await context.bot.send_message(chat_id=chat_id, text=text)
        except Exception as e:
            print("SEND ERROR:", e)

def main():
    threading.Thread(target=run_flask, daemon=True).start()
    application = Application.builder().token(BOT_TOKEN).connect_timeout(30).read_timeout(30).write_timeout(30).pool_timeout(30).get_updates_connect_timeout(30).get_updates_read_timeout(30).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("motivation", motivation))
    application.add_handler(CommandHandler("quote", quote))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, chat))
    application.job_queue.run_daily(morning_message, time=time(hour=2, minute=0, tzinfo=timezone.utc))
    application.run_polling()

if __name__ == "__main__":
    main()
