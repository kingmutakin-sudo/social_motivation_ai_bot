import os
import random
import threading
import json
import asyncio
import urllib.request
from datetime import time, timezone
from flask import Flask
import google.generativeai as genai
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, filters, ContextTypes

BOT_TOKEN = os.environ.get("BOT_TOKEN")
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")

genai.configure(api_key=GEMINI_API_KEY)
model = genai.GenerativeModel("gemini-3.5-flash-lite")

user_memory = {}
subscribers = set()
user_tasks = {}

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

# ৬. বাটন মেনু
def menu():
    buttons = [
        [InlineKeyboardButton("💪 Motivation", callback_data="motivation"),
         InlineKeyboardButton("📜 Quote", callback_data="quote")],
        [InlineKeyboardButton("🕌 Hadis", callback_data="hadis"),
         InlineKeyboardButton("😂 Joke", callback_data="joke")],
        [InlineKeyboardButton("🔤 English Word", callback_data="word"),
         InlineKeyboardButton("🌤️ Weather", callback_data="weather")],
        [InlineKeyboardButton("📝 আমার Task", callback_data="tasks")],
        [InlineKeyboardButton("📖 কুরআনের আয়াত", callback_data="ayat")],
        [InlineKeyboardButton("🕌 নামাজের সময়", callback_data="namaz")],
    ]
    return InlineKeyboardMarkup(buttons)

async def ask_gemini(prompt, fallback):
    try:
        response = model.generate_content(prompt)
        return response.text
    except Exception as e:
        print("GEMINI ERROR:", e)
        return fallback

async def get_motivation():
    return random.choice(quotes)

async def get_quote():
    return await ask_gemini(
        "বাংলায় একটা বিখ্যাত মোটিভেশনাল উক্তি দাও, কার উক্তি সেটাও লিখো। শুধু উক্তিটাই দাও।",
        random.choice(quotes))

# ১. হাদিস
async def get_hadis():
    return await ask_gemini(
        "বাংলায় একটা ছোট সহিহ হাদিস দাও, কোন গ্রন্থে আছে সেটাও লিখো। শুধু হাদিসটাই দাও, বাড়তি কথা না।",
        "রাসূলুল্লাহ (সা.) বলেছেন: 'সর্বোত্তম মানুষ সে, যে অন্যের উপকার করে।'")

# কুরআনের আয়াত
async def get_ayat():
    return await ask_gemini(
        "বাংলায় কুরআনের একটা ছোট আয়াতের অর্থ দাও, কোন সূরার কত নম্বর আয়াত সেটাও লিখো। শুধু আয়াতটাই দাও, বাড়তি কথা না",
        "নিশ্চয়ই কষ্টের সাথে স্বস্তি রয়েছে। (সূরা আশ-শারহ, আয়াত ৬)")

# ২. জোকস
async def get_joke():
    return await ask_gemini(
        "বাংলায় একটা ছোট মজার জোকস বলো। শুধু জোকসটাই, বাড়তি কথা না।",
        "শিক্ষক: বলো তো, পানি কেন তরল?\nছাত্র: স্যার, জমাট বাঁধলে তো বরফ হইয়া যাইতো!")

# ৩. English শব্দ
async def get_word():
    return await ask_gemini(
        "একটা কাজের English শব্দ দাও। এইভাবে সাজাও:\nশব্দ: ...\nঅর্থ: ...\nউদাহরণ: English বাক্য (বাংলা অর্থ)",
        "শব্দ: Brave\nঅর্থ: সাহসী\nউদাহরণ: Be brave. (সাহসী হও।)")
# নামাজের সময়
def fetch_namaz():
    url = "https://api.aladhan.com/v1/timingsByCity?city=Rajshahi&country=Bangladesh&method=1"
    with urllib.request.urlopen(url, timeout=10) as r:
        t = json.loads(r.read())["data"]["timings"]
    return (f"🕌 আজকের নামাজের সময় (রাজশাহী)\n\n"
            f"ফজর: {t['Fajr']}\n"
            f"যোহর: {t['Dhuhr']}\n"
            f"আসর: {t['Asr']}\n"
            f"মাগরিব: {t['Maghrib']}\n"
            f"এশা: {t['Isha']}")

async def get_namaz():
    try:
        return await asyncio.to_thread(fetch_namaz)
    except Exception as e:
        print("NAMAZ ERROR:", e)
        return "নামাজের সময় এখন আনা যাচ্ছে না, একটু পরে চেষ্টা করো।"

# ৫. রাজশাহীর আবহাওয়া
def fetch_weather():
    url = "https://api.open-meteo.com/v1/forecast?latitude=24.3745&longitude=88.6042&current=temperature_2m,relative_humidity_2m,weather_code&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max&timezone=Asia%2FDhaka"
    with urllib.request.urlopen(url, timeout=10) as r:
        data = json.loads(r.read())
    cur = data["current"]
    day = data["daily"]
    code = cur["weather_code"]
    if code == 0:
        obostha = "☀️ পরিষ্কার আকাশ"
    elif code in (1, 2, 3):
        obostha = "⛅ মেঘলা"
    elif code in (45, 48):
        obostha = "🌫️ কুয়াশা"
    elif code >= 51:
        obostha = "🌧️ বৃষ্টি"
    else:
        obostha = "🌤️ স্বাভাবিক"
    return (f"রাজশাহীর আবহাওয়া {obostha}\n\n"
            f"🌡️ এখন: {cur['temperature_2m']}°C\n"
            f"🔺 আজ সর্বোচ্চ: {day['temperature_2m_max'][0]}°C\n"
            f"🔻 আজ সর্বনিম্ন: {day['temperature_2m_min'][0]}°C\n"
            f"💧 আর্দ্রতা: {cur['relative_humidity_2m']}%\n"
            f"☔ বৃষ্টির সম্ভাবনা: {day['precipitation_probability_max'][0]}%")

async def get_weather():
    try:
        return await asyncio.to_thread(fetch_weather)
    except Exception as e:
        print("WEATHER ERROR:", e)
        return "আবহাওয়া আনতে সমস্যা হইছে, একটু পরে আবার চেষ্টা করো।"

# ৪. Task
def task_list_text(user_id):
    tasks = user_tasks.get(user_id, [])
    if not tasks:
        return "কোনো Task নাই।\n\nযোগ করতে লিখো:\n/task বই পড়া"
    lines = ["📝 তোমার Task:\n"]
    for i, t in enumerate(tasks, 1):
        lines.append(f"{i}. {t}")
    lines.append("\nশেষ হইলে লিখো: /done 1")
    return "\n".join(lines)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    subscribers.add(update.effective_chat.id)
    await update.message.reply_text(
        "আসসালামু আলাইকুম! আমি তোমার Motivation Bot।\n\nনিচের বাটন চাপলেই হবে, কমান্ড লেখা লাগবে না।\nআর এমনি মনের কথা লিখলেও আমি উত্তর দিবো।",
        reply_markup=menu())

async def simple_command(update, context, func):
    subscribers.add(update.effective_chat.id)
    await update.message.reply_text(await func(), reply_markup=menu())

async def motivation(update, context):
    await simple_command(update, context, get_motivation)

async def quote(update, context):
    await simple_command(update, context, get_quote)

async def hadis(update, context):
    await simple_command(update, context, get_hadis)

async def joke(update, context):
    await simple_command(update, context, get_joke)

async def word(update, context):
    await simple_command(update, context, get_word)

async def weather(update, context):
    await simple_command(update, context, get_weather)

async def task(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if not context.args:
        await update.message.reply_text(task_list_text(user_id), reply_markup=menu())
        return
    text = " ".join(context.args)
    user_tasks.setdefault(user_id, []).append(text)
    await update.message.reply_text(f"✅ যোগ হইলো: {text}\n\n" + task_list_text(user_id), reply_markup=menu())

async def done(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    tasks = user_tasks.get(user_id, [])
    try:
        n = int(context.args[0])
        removed = tasks.pop(n - 1)
        await update.message.reply_text(f"🎉 শেষ: {removed}\n\n" + task_list_text(user_id), reply_markup=menu())
    except Exception:
        await update.message.reply_text("এইভাবে লিখো: /done 1", reply_markup=menu())

# বাটন চাপলে
async def button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    subscribers.add(query.message.chat.id)
    actions = {
        "motivation": get_motivation,
        "quote": get_quote,
        "hadis": get_hadis,
        "ayat": get_ayat,
        "joke": get_joke,
        "word": get_word,
        "weather": get_weather,
        "namaz": get_namaz,
    }
    if query.data == "tasks":
        text = task_list_text(query.from_user.id)
    else:
        text = await actions[query.data]()
    await query.message.reply_text(text, reply_markup=menu())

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
        await update.message.reply_text(reply, reply_markup=menu())
    except Exception as e:
        print("GEMINI ERROR:", e)
        await update.message.reply_text("একটু সমস্যা হইছে, আবার চেষ্টা করো।", reply_markup=menu())

async def morning_message(context: ContextTypes.DEFAULT_TYPE):
    text = "সুপ্রভাত! ☀️\n\n" + random.choice(quotes)
    for chat_id in subscribers:
        try:
            await context.bot.send_message(chat_id=chat_id, text=text, reply_markup=menu())
        except Exception as e:
            print("SEND ERROR:", e)

def main():
    threading.Thread(target=run_flask, daemon=True).start()
    application = Application.builder().token(BOT_TOKEN).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("motivation", motivation))
    application.add_handler(CommandHandler("quote", quote))
    application.add_handler(CommandHandler("hadis", hadis))
    application.add_handler(CommandHandler("joke", joke))
    application.add_handler(CommandHandler("word", word))
    application.add_handler(CommandHandler("weather", weather))
    application.add_handler(CommandHandler("task", task))
    application.add_handler(CommandHandler("done", done))
    application.add_handler(CallbackQueryHandler(button))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, chat))
    application.job_queue.run_daily(morning_message, time=time(hour=2, minute=0, tzinfo=timezone.utc))
    application.run_polling()

if __name__ == "__main__":
    main()