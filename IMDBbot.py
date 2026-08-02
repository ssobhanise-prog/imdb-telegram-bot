import time
import requests
import urllib.parse

# --- تنظیمات اختصاصی ربات ---
BOT_TOKEN = "8851513820:AAE03Ys4WyrsKZ0tWX2Z9Dt1ztHleWUS7KQ"
CHANNEL_ID = "@FilmBoxOne"
OMDB_API_KEY = "7040df29"

CHECK_INTERVAL = 3600
active_channel_posts = {}

def translate_to_persian(text):
    """ترجمه ایمن متن به فارسی بدون برهم زدن ساختار تلگرام"""
    if not text or text == "N/A":
        return "نامشخص"
    try:
        encoded_text = urllib.parse.quote(text)
        url = f"https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&tl=fa&dt=t&q={encoded_text}"
        res = requests.get(url, timeout=5).json()
        translated_chunks = [chunk[0] for chunk in res[0] if chunk[0]]
        translated = "".join(translated_chunks)
        return translated.replace('"', "'").replace('`', '').replace('*', '')
    except Exception:
        return text

def get_imdb_data_by_id(imdb_id):
    """دریافت اطلاعات فیلم یا سریال از OMDb"""
    url = f"http://www.omdbapi.com/?i={imdb_id}&plot=full&apikey={OMDB_API_KEY}"
    try:
        res = requests.get(url, timeout=10).json()
        if res.get("Response") == "True":
            media_type = "🎬 فیلم" if res.get("Type") == "movie" else "📺 سریال"
            poster_url = res.get("Poster") if res.get("Poster") != "N/A" else None

            return {
                "id": imdb_id,
                "title": res.get("Title", "نامشخص"),
                "year": res.get("Year", "نامشخص"),
                "rating": res.get("imdbRating", "N/A"),
                "votes": res.get("imdbVotes", "N/A"),
                "poster": poster_url,
                "type": media_type,
                "genre": translate_to_persian(res.get("Genre")),
                "actors": translate_to_persian(res.get("Actors")),
                "plot": translate_to_persian(res.get("Plot"))
            }
    except Exception as e:
        print(f"خطا در دریافت اطلاعات: {e}")
    return None

def search_omdb_media(query):
    """جستجو در OMDb"""
    url = f"http://www.omdbapi.com/?s={query}&apikey={OMDB_API_KEY}"
    try:
        res = requests.get(url, timeout=10).json()
        if res.get("Response") == "True":
            return res.get("Search", [])
        elif not query.lower().startswith("the "):
            url_with_the = f"http://www.omdbapi.com/?s=The {query}&apikey={OMDB_API_KEY}"
            res_the = requests.get(url_with_the, timeout=10).json()
            if res_the.get("Response") == "True":
                return res_the.get("Search", [])
    except Exception:
        pass
    return []

def build_caption(data):
    """ساخت متن کپشن پست"""
    return (
        f"{data['type']} {data['title']} ({data['year']})\n\n"
        f"⭐ امتیاز زنده IMDb: {data['rating']}/10 (آراء: {data['votes']})\n"
        f"🎭 ژانر: {data['genre']}\n"
        f"👥 بازیگران: {data['actors']}\n\n"
        f"📝 خلاصه داستان:\n{data['plot']}\n\n"
        f"🔄 آخرین بروزرسانی امتیاز: لحظاتی پیش\n\n"
        f"@FilmBoxOne"
    )

def send_search_results(chat_id, results):
    """ارسال دکمه‌های شیشه‌ای برای نتایج جستجو"""
    buttons = []
    for item in results[:10]:
        title = item.get("Title")
        year = item.get("Year")
        imdb_id = item.get("imdbID")
        item_type = "🎬" if item.get("Type") == "movie" else "📺"
        buttons.append([{"text": f"{item_type} {title} ({year})", "callback_data": f"sel_{imdb_id}"}])

    reply_markup = {"inline_keyboard": buttons}
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    requests.post(url, data={"chat_id": chat_id, "text": "🔍 نتایج پیدا شده (یکی را انتخاب کنید):", "reply_markup": requests.compat.json.dumps(reply_markup)}, timeout=10)

def send_preview_to_admin(chat_id, data):
    """ارسال پیش‌نمایش همراه با پوستر"""
    caption = build_caption(data) + "\n\n⚠️ آیا این پست به کانال ارسال شود؟"
    reply_markup = {"inline_keyboard": [[{"text": "✅ تأیید و ارسال به کانال", "callback_data": f"snd_{data['id']}"}, {"text": "❌ انصراف", "callback_data": "cnl"}]]}

    if data["poster"]:
        url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendPhoto"
        payload = {"chat_id": chat_id, "photo": data["poster"], "caption": caption, "reply_markup": requests.compat.json.dumps(reply_markup)}
        res = requests.post(url, data=payload, timeout=15).json()
        if not res.get("ok"):
            requests.post(url, data={"chat_id": chat_id, "photo": data["poster"], "caption": caption}, timeout=15)
    else:
        url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
        requests.post(url, data={"chat_id": chat_id, "text": caption, "reply_markup": requests.compat.json.dumps(reply_markup)}, timeout=10)

def publish_to_channel(imdb_id):
    """ارسال پست به کانال"""
    data = get_imdb_data_by_id(imdb_id)
    if not data:
        return None

    caption = build_caption(data)

    if data["poster"]:
        url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendPhoto"
        payload = {"chat_id": CHANNEL_ID, "photo": data["poster"], "caption": caption}
        res = requests.post(url, data=payload, timeout=15).json()
        if not res.get("ok"):
            url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
            res = requests.post(url, data={"chat_id": CHANNEL_ID, "text": caption}, timeout=10).json()
    else:
        url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
        res = requests.post(url, data={"chat_id": CHANNEL_ID, "text": caption}, timeout=10).json()

    if res.get("ok"):
        msg_id = res["result"]["message_id"]
        active_channel_posts[msg_id] = {"imdb_id": imdb_id, "last_rating": data["rating"]}
        return msg_id
    return None

def update_channel_ratings():
    """به‌روزرسانی خودکار امتیازهای قدیمی"""
    for msg_id, info in list(active_channel_posts.items()):
        data = get_imdb_data_by_id(info["imdb_id"])
        if data and data["rating"] != info["last_rating"]:
            try:
                url = f"https://api.telegram.org/bot{BOT_TOKEN}/editMessageCaption"
                res = requests.post(url, data={"chat_id": CHANNEL_ID, "message_id": msg_id, "caption": build_caption(data)}, timeout=10).json()
                if res.get("ok"):
                    active_channel_posts[msg_id]["last_rating"] = data["rating"]
            except Exception:
                pass

def handle_updates(offset=None):
    """مدیریت هوشمند دریافت‌ها با حداقل مصرف منابع"""
    try:
        res = requests.get(f"https://api.telegram.org/bot{BOT_TOKEN}/getUpdates", params={"timeout": 20, "offset": offset}, timeout=25).json()
        if not res.get("ok"):
            return offset

        for update in res.get("result", []):
            offset = update["update_id"] + 1

            if "message" in update and "text" in update["message"]:
                chat_id = update["message"]["chat"]["id"]
                text = update["message"]["text"].strip()

                if text == "/start":
                    requests.post(f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage", data={"chat_id": chat_id, "text": "سلام! نام فیلم یا سریال مورد نظر را تایپ کنید:"}, timeout=10)
                else:
                    results = search_omdb_media(text)
                    if results:
                        send_search_results(chat_id, results)
                    else:
                        requests.post(f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage", data={"chat_id": chat_id, "text": "❌ هیچ فیلم یا سریالی پیدا نشد."}, timeout=10)

            elif "callback_query" in update:
                query = update["callback_query"]
                cq_id, chat_id, cq_data = query["id"], query["message"]["chat"]["id"], query["data"]

                try:
                    requests.post(f"https://api.telegram.org/bot{BOT_TOKEN}/answerCallbackQuery", data={"callback_query_id": cq_id}, timeout=10)
                except Exception:
                    pass

                if cq_data.startswith("sel_"):
                    data = get_imdb_data_by_id(cq_data.replace("sel_", ""))
                    if data:
                        send_preview_to_admin(chat_id, data)

                elif cq_data.startswith("snd_"):
                    if publish_to_channel(cq_data.replace("snd_", "")):
                        requests.post(f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage", data={"chat_id": chat_id, "text": "✅ با موفقیت در کانال منتشر شد."}, timeout=10)
                    else:
                        requests.post(f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage", data={"chat_id": chat_id, "text": "❌ خطا در ارسال به کانال."}, timeout=10)

                elif cq_data == "cnl":
                    requests.post(f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage", data={"chat_id": chat_id, "text": "❌ ارسال لغو شد."}, timeout=10)
    except requests.exceptions.ProxyError:
        time.sleep(5)
    except Exception:
        time.sleep(2)
    return offset

def main():
    try:
        requests.get(f"https://api.telegram.org/bot{BOT_TOKEN}/getUpdates", params={"offset": -1}, timeout=5)
    except Exception:
        pass
    offset = None
    last_check_time = time.time()
    print("ربات در حال اجرا است...")
    while True:
        offset = handle_updates(offset)
        if time.time() - last_check_time > CHECK_INTERVAL:
            update_channel_ratings()
            last_check_time = time.time()
        time.sleep(1)

if __name__ == "__main__":
    main()
