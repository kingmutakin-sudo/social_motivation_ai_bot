import os
import random
import threading
import json
import asyncio
import urllib.request
import urllib.parse
from datetime import time, timezone, datetime, timedelta
from flask import Flask
import google.generativeai as genai
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, filters, ContextTypes

BOT_TOKEN = os.environ.get("BOT_TOKEN")
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")
OWNER_USERNAME = "mostakin2740"
genai.configure(api_key=GEMINI_API_KEY)
model = genai.GenerativeModel("gemini-3.5-flash-lite")
user_memory = {}
subscribers = set()
user_tasks = {}
awaiting_namaz = set()
awaiting_weather = set()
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

def menu():
    buttons = [
        [InlineKeyboardButton("💪 Motivation", callback_data="motivation"), InlineKeyboardButton("📜 Quote", callback_data="quote")],
        [InlineKeyboardButton("🕌 Hadis", callback_data="hadis"), InlineKeyboardButton("😂 Joke", callback_data="joke")],
        [InlineKeyboardButton("🔤 English Word", callback_data="word"), InlineKeyboardButton("🌤️ Weather", callback_data="weather")],
        [InlineKeyboardButton("📝 আমার Task", callback_data="tasks")],
        [InlineKeyboardButton("📖 কুরআনের আয়াত", callback_data="ayat")],
        [InlineKeyboardButton("🕌 নামাজের সময়", callback_data="namaz")],
        [InlineKeyboardButton("👤 বটের মালিক", url=f"https://t.me/{OWNER_USERNAME}")],
    ]
    return InlineKeyboardMarkup(buttons)

async def ask_gemini(prompt, fallback):
    try:
        response = model.generate_content(prompt)
        return response.text
    except Exception as e:
        print("GEMINI ERROR:", e, flush=True)
        return fallback

async def get_motivation():
    return random.choice(quotes)

async def get_quote():
    return await ask_gemini("বাংলায় একটা বিখ্যাত মোটিভেশনাল উক্তি দাও, কার উক্তি সেটাও লিখো। শুধু উক্তিটাই দাও।", random.choice(quotes))

async def get_hadis():
    return await ask_gemini("বাংলায় একটা ছোট সহিহ হাদিস দাও, কোন গ্রন্থে আছে সেটাও লিখো। শুধু হাদিসটাই দাও, বাড়তি কথা না।", "রাসূলুল্লাহ (সা.) বলেছেন: 'সর্বোত্তম মানুষ সে, যে অন্যের উপকার করে।'")

async def get_ayat():
    return await ask_gemini("বাংলায় কুরআনের একটা ছোট আয়াতের অর্থ দাও, কোন সূরার কত নম্বর আয়াত সেটাও লিখো। শুধু আয়াতটাই দাও, বাড়তি কথা না", "নিশ্চয়ই কষ্টের সাথে স্বস্তি রয়েছে। (সূরা আশ-শারহ, আয়াত ৬)")

async def get_joke():
    return await ask_gemini("বাংলায় একটা ছোট মজার জোকস বলো। শুধু জোকসটাই, বাড়তি কথা না।", "শিক্ষক: বলো তো, পানি কেন তরল?\nছাত্র: স্যার, জমাট বাঁধলে তো বরফ হইয়া যাইতো!")

async def get_word():
    return await ask_gemini("একটা কাজের English শব্দ দাও। এইভাবে সাজাও:\nশব্দ: ...\nঅর্থ: ...\nউদাহরণ: English বাক্য (বাংলা অর্থ)", "শব্দ: Brave\nঅর্থ: সাহসী\nউদাহরণ: Be brave. (সাহসী হও।)")

def find_place(place):
    q = urllib.parse.quote(place + ", বাংলাদেশ")
    geo_url = f"https://nominatim.openstreetmap.org/search?q={q}&format=json&limit=1&countrycodes=bd"
    req = urllib.request.Request(geo_url, headers={"User-Agent": "MotivationBot/1.0"})
    with urllib.request.urlopen(req, timeout=15) as r:
        places = json.loads(r.read())
    if not places:
        raise Exception("জায়গা পাওয়া যায় নাই")
    return places[0]["lat"], places[0]["lon"]

def fetch_namaz(place):
    lat, lon = find_place(place)
    today = (datetime.now(timezone.utc) + timedelta(hours=6)).strftime("%d-%m-%Y")
    url = f"https://api.aladhan.com/v1/timings/{today}?latitude={lat}&longitude={lon}&method=1"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=15) as r:
        data = json.loads(r.read())["data"]
    t = data["timings"]
    date = data["date"]["readable"]
    return (f"🕌 আজকের নামাজের সময় ({place})\n"
            f"📅 {date}\n\n"
            f"🌅 ফজর: {t['Fajr']}\n"
            f"☀️ সূর্যোদয়: {t['Sunrise']}\n"
            f"🕛 যোহর: {t['Dhuhr']}\n"
            f"🕓 আসর: {t['Asr']}\n"
            f"🌇 মাগরিব: {t['Maghrib']}\n"
            f"🌙 এশা: {t['Isha']}")

async def get_namaz(place):
    try:
        return await asyncio.to_thread(fetch_namaz, place)
    except Exception as e:
        print("NAMAZ ERROR:", e, flush=True)
        return f"এই জায়গাটা খুঁজে পাইলাম না। উপজেলার সাথে জেলার নামও লিখো, যেমন: মহাদেবপুর, নওগাঁ\n({e})"

def fetch_weather2(name, lat, lon):
    url = f"https://api.met.no/weatherapi/locationforecast/2.0/compact?lat={lat}&lon={lon}"
    req = urllib.request.Request(url, headers={"User-Agent": "MotivationBot/1.0 github.com"})
    with urllib.request.urlopen(req, timeout=15) as r:
        data = json.loads(r.read())
    series = data["properties"]["timeseries"]
    now = series[0]["data"]
    details = now["instant"]["details"]
    symbol = now.get("next_1_hours", {}).get("summary", {}).get("symbol_code", "")
    if "thunder" in symbol:
        obostha = "⛈️ বজ্রসহ বৃষ্টি"
    elif "rain" in symbol or "sleet" in symbol:
        obostha = "🌧️ বৃষ্টি"
    elif "fog" in symbol:
        obostha = "🌫️ কুয়াশা"
    elif "cloudy" in symbol:
        obostha = "⛅ মেঘলা"
    elif "clearsky" in symbol or "fair" in symbol:
        obostha = "☀️ পরিষ্কার আকাশ"
    else:
        obostha = "🌤️ স্বাভাবিক"
    temps = [s["data"]["instant"]["details"]["air_temperature"] for s in series[:24]]
    rain = now.get("next_1_hours", {}).get("details", {}).get("precipitation_amount", 0)
    return (f"{name} এর আবহাওয়া {obostha}\n\n"
            f"🌡️ এখন: {details['air_temperature']}°C\n"
            f"🔺 আগামী ২৪ ঘণ্টায় সর্বোচ্চ: {max(temps)}°C\n"
            f"🔻 আগামী ২৪ ঘণ্টায় সর্বনিম্ন: {min(temps)}°C\n"
            f"💧 আর্দ্রতা: {details['relative_humidity']}%\n"
            f"☔ আগামী ১ ঘণ্টায় বৃষ্টি: {rain} মিমি")

def fetch_weather_place(place):
    lat, lon = find_place(place)
    return fetch_weather2(place, lat, lon)

async def get_weather(place):
    try:
        return await asyncio.to_thread(fetch_weather_place, place)
    except Exception as e:
        print("WEATHER ERROR:", e, flush=True)
        return f"এই জায়গাটা খুঁজে পাইলাম না। উপজেলার সাথে জেলার নামও লিখো, যেমন: মহাদেবপুর, নওগাঁ\n({e})"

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
    await update.message.reply_text("আসসালামু আলাইকুম! আমি তোমার Motivation Bot।\n\nনিচের বাটন চাপলেই হবে, কমান্ড লেখা লাগবে না।\nআর এমনি মনের কথা লিখলেও আমি উত্তর দিবো।", reply_markup=menu())

async def users(update, context):
    if update.effective_user.username == OWNER_USERNAME:
        await update.message.reply_text(f"👥 এখন পর্যন্ত {len(subscribers)} জন বটটা চালাইছে।\n(বট নতুন কইরা চালু হইলে হিসাব আবার ০ থেকে শুরু হয়)")
    else:
        await update.message.reply_text("এইটা শুধু বটের মালিক দেখতে পারবে।")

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
    subscribers.add(update.effective_chat.id)
    if context.args:
        place = " ".join(context.args)
        await update.message.reply_text(await get_weather(place), reply_markup=menu())
    else:
        awaiting_weather.add(update.effective_user.id)
        await update.message.reply_text("কোন জায়গার আবহাওয়া জানতে চাও? উপজেলা/থানার নাম লিখো 👇\nযেমন: মহাদেবপুর, নওগাঁ")

async def namaz(update, context):
    subscribers.add(update.effective_chat.id)
    if context.args:
        place = " ".join(context.args)
        await update.message.reply_text(await get_namaz(place), reply_markup=menu())
    else:
        awaiting_namaz.add(update.effective_user.id)
        await update.message.reply_text("তোমার উপজেলা/থানার নাম লিখো 👇\nযেমন: মহাদেবপুর, নওগাঁ\nঅথবা: মান্দা, নওগাঁ")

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
    }
    if query.data == "weather":
        awaiting_weather.add(query.from_user.id)
        await query.message.reply_text("কোন জায়গার আবহাওয়া জানতে চাও? উপজেলা/থানার নাম লিখো 👇\nযেমন: মহাদেবপুর, নওগাঁ")
    elif query.data == "namaz":
        awaiting_namaz.add(query.from_user.id)
        await query.message.reply_text("তোমার উপজেলা/থানার নাম লিখো 👇\nযেমন: মহাদেবপুর, নওগাঁ\nঅথবা: মান্দা, নওগাঁ")
    elif query.data == "tasks":
        text = task_list_text(query.from_user.id)
        await query.message.reply_text(text, reply_markup=menu())
    else:
        text = await actions[query.data]()
        await query.message.reply_text(text, reply_markup=menu())

async def chat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    subscribers.add(update.effective_chat.id)
    user_id = update.effective_user.id
    text = update.message.text
    if user_id in awaiting_namaz:
        awaiting_namaz.discard(user_id)
        await update.message.reply_text(await get_namaz(text), reply_markup=menu())
        return
    if user_id in awaiting_weather:
        awaiting_weather.discard(user_id)
        await update.message.reply_text(await get_weather(text), reply_markup=menu())
        return
    history = user_memory.get(user_id, [])
    history_text = "\n".join(history[-10:])
    prompt = f"তুমি একজন বন্ধুসুলভ মোটিভেশনাল বন্ধু। বাংলায় ছোট করে উত্তর দাও।\nআগের কথা:\n{history_text}\nব্যবহারকারী এখন বললো: {text}"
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

async def morning_message(context: ContextTypes.DEFAULT_TYPE):
    text = "সুপ্রভাত! ☀️\n\n" + random.choice(quotes)
    for chat_id in subscribers:
        try:
            await context.bot.send_message(chat_id=chat_id, text=text, reply_markup=menu())
        except Exception as e:
            print("SEND ERROR:", e, flush=True)

def main():
    threading.Thread(target=run_flask, daemon=True).start()
    application = Application.builder().token(BOT_TOKEN).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("users", users))
    application.add_handler(CommandHandler("motivation", motivation))
    application.add_handler(CommandHandler("quote", quote))
    application.add_handler(CommandHandler("hadis", hadis))
    application.add_handler(CommandHandler("joke", joke))
    application.add_handler(CommandHandler("word", word))
    application.add_handler(CommandHandler("weather", weather))
    application.add_handler(CommandHandler("namaz", namaz))
    application.add_handler(CommandHandler("task", task))
    application.add_handler(CommandHandler("done", done))
    application.add_handler(CallbackQueryHandler(button))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, chat))
    application.job_queue.run_daily(morning_message, time=time(hour=2, minute=0, tzinfo=timezone.utc))
    application.run_polling()

if __name__ == "__main__":
    main()