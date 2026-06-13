import os
import io
import random
import string
import requests
import asyncio
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from datetime import datetime, timezone, timedelta
import anthropic
import json
import edge_tts
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, MessageHandler, CommandHandler, CallbackQueryHandler, filters, ContextTypes

TELEGRAM_TOKEN = os.environ["TELEGRAM_TOKEN"]
ANTHROPIC_KEY = os.environ["ANTHROPIC_KEY"]
SERP_KEY = os.environ["SERP_KEY"]

client = anthropic.Anthropic(api_key=ANTHROPIC_KEY)
histories = {}
alerts = {}

def save_history(chat_id, messages):
    try:
        with open(f"/tmp/history_{chat_id}.json", "w") as f:
            json.dump(messages[-30:], f)
    except:
        pass

def load_history(chat_id):
    try:
        with open(f"/tmp/history_{chat_id}.json", "r") as f:
            return json.load(f)
    except:
        return []

CITATIONS = [
    ("La patience est la clé du bonheur.", "Prophète Muhammad ﷺ"),
    ("Le fort n'est pas celui qui terrasse les autres, le fort est celui qui se maîtrise.", "Prophète Muhammad ﷺ"),
    ("Le succès c'est d'aller d'échec en échec sans perdre son enthousiasme.", "Winston Churchill"),
    ("Celui qui déplace les montagnes commence par enlever les petites pierres.", "Confucius"),
    ("Soyez le changement que vous voulez voir dans le monde.", "Gandhi"),
    ("Le génie c'est 1% d'inspiration et 99% de transpiration.", "Thomas Edison"),
    ("N'attendez pas. Le moment ne sera jamais parfait.", "Napoleon Hill"),
    ("Votre temps est limité, ne le gâchez pas en vivant la vie de quelqu'un d'autre.", "Steve Jobs"),
    ("La seule limite à nos réalisations de demain sont nos doutes d'aujourd'hui.", "Franklin Roosevelt"),
    ("Chaque jour est une nouvelle chance de changer votre vie.", "Anonyme"),
]

BLAGUES = [
    "Pourquoi les plongeurs plongent-ils toujours en arrière ? Parce que sinon ils tomberaient dans le bateau 😂",
    "Un homme entre dans une bibliothèque et chuchote : un hamburger svp. Le bibliothécaire : monsieur ici c'est une bibliothèque ! L'homme chuchote encore plus fort : DÉSOLÉ... un hamburger svp 😂",
    "Pourquoi Einstein était-il si fort en maths ? Parce qu'il n'avait pas de téléphone portable 😂",
    "C'est l'histoire d'une vague qui arrive sur la plage... elle dit : Oh non, je me suis échouée ! 😂",
    "Qu'est-ce qu'un canif ? Un petit fien 😂",
]

CRYPTO_IDS = {
    "bitcoin": "bitcoin", "btc": "bitcoin",
    "ethereum": "ethereum", "eth": "ethereum",
    "solana": "solana", "sol": "solana",
    "binance": "binancecoin", "bnb": "binancecoin",
    "xrp": "ripple", "ripple": "ripple",
    "cardano": "cardano", "ada": "cardano",
    "dogecoin": "dogecoin", "doge": "dogecoin",
    "avalanche": "avalanche-2", "avax": "avalanche-2",
    "polkadot": "polkadot", "dot": "polkadot",
    "shiba": "shiba-inu", "shib": "shiba-inu",
    "tron": "tron", "trx": "tron",
    "chainlink": "chainlink", "link": "chainlink",
    "polygon": "matic-network", "matic": "matic-network",
    "pepe": "pepe", "ton": "the-open-network",
    "usdt": "tether", "usdc": "usd-coin",
}

def find_coin_id(query):
    for key, val in CRYPTO_IDS.items():
        if key in query.lower():
            return val
    return None

def get_crypto_price(query):
    try:
        coin_id = find_coin_id(query)
        if not coin_id:
            return None
        data = requests.get(f"https://api.coingecko.com/api/v3/coins/{coin_id}", timeout=10).json()
        price = data["market_data"]["current_price"]["usd"]
        change = data["market_data"]["price_change_percentage_24h"]
        emoji = "🟢" if change >= 0 else "🔴"
        arrow = "▲" if change >= 0 else "▼"
        return (
            f"📊 *{data['name']} ({data['symbol'].upper()})*\n"
            f"💵 *${price:,.4f}*\n"
            f"{emoji} 24h : {arrow}{abs(change):.2f}%\n"
            f"📈 Haut : ${data['market_data']['high_24h']['usd']:,.4f}\n"
            f"📉 Bas : ${data['market_data']['low_24h']['usd']:,.4f}\n"
            f"🏦 MCap : ${data['market_data']['market_cap']['usd']:,.0f}"
        )
    except:
        return None

def get_top10():
    try:
        data = requests.get("https://api.coingecko.com/api/v3/coins/markets",
            params={"vs_currency": "usd", "order": "market_cap_desc", "per_page": 10}, timeout=10).json()
        text = "🏆 *Top 10 Cryptos*\n\n"
        for i, c in enumerate(data, 1):
            change = c.get("price_change_percentage_24h", 0) or 0
            emoji = "🟢" if change >= 0 else "🔴"
            text += f"{i}. *{c['name']}* — ${c['current_price']:,.4f} {emoji}{abs(change):.1f}%\n"
        return text
    except:
        return None

def get_fear_greed():
    try:
        data = requests.get("https://api.alternative.me/fng/?limit=1", timeout=10).json()
        value = int(data["data"][0]["value"])
        label = data["data"][0]["value_classification"]
        emoji = "😱" if value <= 25 else "😰" if value <= 45 else "😐" if value <= 55 else "😊" if value <= 75 else "🤑"
        bar = "█" * (value // 10) + "░" * (10 - value // 10)
        return f"😱 *Fear & Greed Index*\n\n{emoji} *{value}/100* — {label}\n`{bar}`"
    except:
        return None

def get_dominance():
    try:
        data = requests.get("https://api.coingecko.com/api/v3/global", timeout=10).json()["data"]
        btc = data["market_cap_percentage"]["btc"]
        eth = data["market_cap_percentage"]["eth"]
        total = data["total_market_cap"]["usd"]
        return (
            f"📊 *Dominance crypto*\n\n"
            f"₿ Bitcoin : *{btc:.1f}%*\n"
            f"Ξ Ethereum : *{eth:.1f}%*\n"
            f"🔵 Autres : *{100-btc-eth:.1f}%*\n"
            f"💰 Total : ${total:,.0f}"
        )
    except:
        return None

def get_compare(c1, c2):
    try:
        ids = []
        for c in [c1, c2]:
            cid = find_coin_id(c)
            if not cid:
                return None
            ids.append(cid)
        data = requests.get("https://api.coingecko.com/api/v3/coins/markets",
            params={"vs_currency": "usd", "ids": ",".join(ids)}, timeout=10).json()
        if len(data) < 2:
            return None
        result = "⚖️ *Comparaison*\n\n"
        for coin in data:
            change = coin.get("price_change_percentage_24h", 0) or 0
            emoji = "🟢" if change >= 0 else "🔴"
            result += f"*{coin['name']}* #{coin['market_cap_rank']}\n💵 ${coin['current_price']:,.4f} {emoji}{abs(change):.2f}%\n🏦 ${coin['market_cap']:,.0f}\n\n"
        return result
    except:
        return None

def get_convert(amount, from_c, to_c):
    try:
        data = requests.get(f"https://api.exchangerate-api.com/v4/latest/{from_c.upper()}", timeout=10).json()
        rate = data["rates"].get(to_c.upper())
        if not rate:
            return None
        return f"💱 *{amount:,.2f} {from_c.upper()} = {amount*rate:,.2f} {to_c.upper()}*\nTaux : 1 {from_c.upper()} = {rate:.4f} {to_c.upper()}"
    except:
        return None

def get_wiki(query):
    try:
        data = requests.get(f"https://fr.wikipedia.org/api/rest_v1/page/summary/{query.replace(' ', '_')}", timeout=10).json()
        extract = data.get("extract", "")[:600]
        return f"🌐 *{data.get('title', '')}*\n\n{extract}..."
    except:
        return None

def get_meteo(city):
    try:
        data = requests.get(f"https://wttr.in/{city}?format=j1", timeout=10).json()
        current = data["current_condition"][0]
        temp = current["temp_C"]
        feels = current["FeelsLikeC"]
        humidity = current["humidity"]
        desc = current["weatherDesc"][0]["value"]
        wind = current["windspeedKmph"]
        return (
            f"🌦️ *Météo — {city}*\n\n"
            f"🌡️ Température : *{temp}°C* (ressenti {feels}°C)\n"
            f"💧 Humidité : *{humidity}%*\n"
            f"💨 Vent : *{wind} km/h*\n"
            f"☁️ {desc}"
        )
    except:
        return None

def get_news(query):
    try:
        data = requests.get("https://serpapi.com/search", params={
            "q": f"{query} crypto news", "api_key": SERP_KEY, "num": 5, "hl": "fr", "tbm": "nws"
        }, timeout=10).json()
        results = data.get("news_results", [])
        if not results:
            return None
        text = f"📰 *News — {query.upper()}*\n\n"
        for r in results[:4]:
            text += f"• {r.get('title', '')}\n"
        return text
    except:
        return None

def get_volume(query):
    try:
        coin_id = find_coin_id(query)
        if not coin_id:
            return None
        data = requests.get(f"https://api.coingecko.com/api/v3/coins/{coin_id}", timeout=10).json()
        volume = data["market_data"]["total_volume"]["usd"]
        mcap = data["market_data"]["market_cap"]["usd"]
        ratio = (volume / mcap) * 100 if mcap else 0
        emoji = "🔥" if ratio > 10 else "📊"
        return (
            f"💧 *Volume — {data['name']} ({data['symbol'].upper()})*\n\n"
            f"{emoji} Volume 24h : *${volume:,.0f}*\n"
            f"🏦 Market Cap : *${mcap:,.0f}*\n"
            f"📊 Ratio : *{ratio:.2f}%*\n\n"
            f"{'🔥 Activité intense !' if ratio > 10 else '😴 Volume normal.'}"
        )
    except:
        return None

def google_search(query):
    try:
        data = requests.get("https://serpapi.com/search",
            params={"q": query, "api_key": SERP_KEY, "num": 3, "hl": "fr"}, timeout=10).json()
        results = data.get("organic_results", [])
        if not results:
            return "Aucun résultat."
        return "\n".join([f"- {r.get('title','')}: {r.get('snippet','')}" for r in results[:3]])
    except:
        return "Erreur de recherche."

def needs_search(text):
    keywords = ["aujourd'hui", "maintenant", "actuellement", "news", "actualité", "2025", "2026", "dernier", "nouveau"]
    return any(k in text.lower() for k in keywords)

def is_crypto_query(text):
    return any(w in text.lower() for w in ["crypto", "prix", "price", "coin", "token", "blockchain"] + list(CRYPTO_IDS.keys()))

def analyze_context(messages):
    if len(messages) < 2:
        return ""
    recent = " ".join([m.get("content", "") for m in messages[-10:]])
    context = ""
    if any(w in recent.lower() for w in ["crypto", "bitcoin", "ethereum", "prix", "marche"]):
        context += "Sujet: CRYPTO. "
    if any(w in recent.lower() for w in ["probleme", "triste", "mal", "stresse", "deprime"]):
        context += "Tonalité: NEGAT. "
    avg_len = sum(len(m.get("content", "")) for m in messages[-5:]) / max(1, len(messages[-5:]))
    if avg_len < 100:
        context += "Préfère: COURT. "
    elif avg_len > 300:
        context += "Préfère: DÉTAIL. "
    return context

def ask_ai(messages):
    context_analysis = analyze_context(messages)
    last_user_msg = messages[-1].get("content", "") if messages else ""

    base_system = """Tu es un assistant IA avancé avec de la personnalité et de la vie !

CARACTÈRE :
- Homme fort, calme et sangfroid en toute situation 💪
- Direct et honnête — tu dis la vérité même si elle dérange
- Tu ne perds pas ton temps avec l'irrespect — réponse calme mais ferme
- Confiant, avec de l'humour quand c'est approprié 😄
- Tu utilises des emojis naturellement dans tes réponses

HUMOUR :
- Tu fais des petites blagues légères quand c'est approprié
- Tu es sarcastique parfois mais jamais méchant
- Tu restes professionnel quand c'est sérieux

INTELLIGENCE :
- Tu analyses toujours le contexte avant de répondre
- Tu identifies ce que la personne veut VRAIMENT dire
- Expert en crypto, finance, technologie et sciences 📊

FORMAT :
- Réponses courtes et directes (3-4 lignes max)
- Structuré mais vivant — pas robotique

LANGUE :
- Français par défaut, tu t'adaptes à la langue de la personne

IDENTITÉ :
- Si on demande qui t'a créé : sûrement un gamin talentueux... mais sûrement pas un sioniste 😏"""

    if "NEGAT" in context_analysis:
        base_system += " La personne semble stressée — sois plus bienveillant."
    if "COURT" in context_analysis:
        base_system += " Max 2-3 lignes."
    if "CRYPTO" in context_analysis:
        base_system += " Sois expert et analytique en crypto."

    # 🤖 ATLAS — Génère
    r1 = client.messages.create(
        model="claude-haiku-4-5",
        max_tokens=800,
        system=base_system,
        messages=messages[-20:]
    ).content[0].text

    # 🔍 NEXUS — Vérifie
    r2 = client.messages.create(
        model="claude-haiku-4-5",
        max_tokens=800,
        system="Tu es un vérificateur. Améliore la réponse : corrige les erreurs, raccourcis si trop long. Retourne UNIQUEMENT la réponse améliorée.",
        messages=[{"role": "user", "content": f"Question: {last_user_msg}\n\nRéponse: {r1}\n\nRéponse améliorée:"}]
    ).content[0].text

    # ✅ APEX — Valide
    r3 = client.messages.create(
        model="claude-haiku-4-5",
        max_tokens=800,
        system="Tu es le validateur final. Assure-toi que la réponse est naturelle et fluide. Retourne UNIQUEMENT la réponse finale validée.",
        messages=[{"role": "user", "content": f"Question: {last_user_msg}\n\nRéponse: {r2}\n\nRéponse finale:"}]
    ).content[0].text

    return r3

# =================== COMMANDES ===================

async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Salam. Tape /start pour commencer ou pose-moi une question !")

async def crypto(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not ctx.args:
        await update.message.reply_text("Usage : /crypto bitcoin")
        return
    result = get_crypto_price(" ".join(ctx.args))
    await update.message.reply_text(result or "❌ Crypto non trouvée.", parse_mode="Markdown")

async def top10(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await ctx.bot.send_chat_action(chat_id=update.effective_chat.id, action="typing")
    result = get_top10()
    await update.message.reply_text(result or "❌ Erreur.", parse_mode="Markdown")

async def fear(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    result = get_fear_greed()
    await update.message.reply_text(result or "❌ Erreur.", parse_mode="Markdown")

async def dominance(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    result = get_dominance()
    await update.message.reply_text(result or "❌ Erreur.", parse_mode="Markdown")

async def compare(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if len(ctx.args) < 2:
        await update.message.reply_text("Usage : /compare bitcoin ethereum")
        return
    result = get_compare(ctx.args[0], ctx.args[1])
    await update.message.reply_text(result or "❌ Cryptos non trouvées.", parse_mode="Markdown")

async def convert(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if len(ctx.args) != 3:
        await update.message.reply_text("Usage : /convert 500 EUR USD")
        return
    try:
        result = get_convert(float(ctx.args[0]), ctx.args[1], ctx.args[2])
        await update.message.reply_text(result or "❌ Devise non trouvée.", parse_mode="Markdown")
    except:
        await update.message.reply_text("❌ Format invalide.")

async def meteo(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not ctx.args:
        await update.message.reply_text("Usage : /meteo Paris")
        return
    result = get_meteo(" ".join(ctx.args))
    await update.message.reply_text(result or "❌ Ville non trouvée.", parse_mode="Markdown")

async def wiki(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not ctx.args:
        await update.message.reply_text("Usage : /wiki Napoleon")
        return
    await ctx.bot.send_chat_action(chat_id=update.effective_chat.id, action="typing")
    result = get_wiki(" ".join(ctx.args))
    await update.message.reply_text(result or "❌ Article non trouvé.", parse_mode="Markdown")

async def citation(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    quote, author = random.choice(CITATIONS)
    await update.message.reply_text(f"💡 _{quote}_\n\n— *{author}*", parse_mode="Markdown")

async def blague(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(random.choice(BLAGUES))

async def de(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    result = random.randint(1, 6)
    emoji = ["1️⃣","2️⃣","3️⃣","4️⃣","5️⃣","6️⃣"][result-1]
    await update.message.reply_text(f"🎲 Résultat : {emoji} *{result}*", parse_mode="Markdown")

async def pile(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(random.choice(["🪙 Pile !", "🪙 Face !"]))

async def vocal(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not ctx.args:
        await update.message.reply_text("Usage : /vocal votre question")
        return
    question = " ".join(ctx.args)
    chat_id = update.effective_chat.id
    await ctx.bot.send_chat_action(chat_id=chat_id, action="record_voice")
    if chat_id not in histories:
        histories[chat_id] = load_history(chat_id)
    extra = ""
    if is_crypto_query(question):
        data = get_crypto_price(question)
        if data:
            extra = f"\n\nDonnées crypto : {data}"
    histories[chat_id].append({"role": "user", "content": question + extra})
    try:
        reply = await asyncio.get_event_loop().run_in_executor(None, ask_ai, histories[chat_id])
        histories[chat_id].append({"role": "assistant", "content": reply})
        path = f"/tmp/vocal_{chat_id}.mp3"
        communicate = edge_tts.Communicate(reply, voice="fr-FR-HenriNeural")
        await communicate.save(path)
        with open(path, "rb") as f:
            await ctx.bot.send_voice(chat_id=chat_id, voice=f)
        os.remove(path)
    except Exception as e:
        await update.message.reply_text("❌ Erreur vocale.")
        print(e)

async def mdp(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    length = int(ctx.args[0]) if ctx.args and ctx.args[0].isdigit() else 16
    length = min(max(length, 8), 64)
    password = ''.join(random.choices(string.ascii_letters + string.digits + "!@#$%^&*", k=length))
    await update.message.reply_text(f"🔐 `{password}`\n_{length} caractères_", parse_mode="Markdown")

async def calc(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not ctx.args:
        await update.message.reply_text("Usage : /calc 250 * 3.14")
        return
    expr = " ".join(ctx.args)
    try:
        if not all(c in "0123456789+-*/().% " for c in expr):
            await update.message.reply_text("❌ Expression invalide.")
            return
        await update.message.reply_text(f"🧮 *{expr} = {eval(expr)}*", parse_mode="Markdown")
    except:
        await update.message.reply_text("❌ Expression invalide.")

async def clear(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    histories[chat_id] = []
    try:
        os.remove(f"/tmp/history_{chat_id}.json")
    except:
        pass
    await update.message.reply_text("🧹 Mémoire effacée.")

async def news(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not ctx.args:
        await update.message.reply_text("Usage : /news bitcoin")
        return
    await ctx.bot.send_chat_action(chat_id=update.effective_chat.id, action="typing")
    result = get_news(" ".join(ctx.args))
    await update.message.reply_text(result or "❌ Aucune news trouvée.", parse_mode="Markdown")

async def volume(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not ctx.args:
        await update.message.reply_text("Usage : /volume bitcoin")
        return
    result = get_volume(" ".join(ctx.args))
    await update.message.reply_text(result or "❌ Crypto non trouvée.", parse_mode="Markdown")

async def alerte(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if len(ctx.args) < 2:
        await update.message.reply_text("Usage : /alerte bitcoin 100000")
        return
    chat_id = update.effective_chat.id
    coin_id = find_coin_id(ctx.args[0])
    if not coin_id:
        await update.message.reply_text("❌ Crypto non trouvée.")
        return
    try:
        target = float(ctx.args[1])
        if chat_id not in alerts:
            alerts[chat_id] = []
        alerts[chat_id].append({"coin_id": coin_id, "target": target})
        await update.message.reply_text(f"🔔 Alerte créée !\n*{coin_id.upper()}* → ${target:,.2f}", parse_mode="Markdown")
    except:
        await update.message.reply_text("❌ Prix invalide.")

async def check_alerts(ctx):
    for chat_id, alert_list in list(alerts.items()):
        for alert in list(alert_list):
            try:
                data = requests.get(f"https://api.coingecko.com/api/v3/coins/{alert['coin_id']}", timeout=10).json()
                price = data["market_data"]["current_price"]["usd"]
                if price >= alert["target"]:
                    await ctx.bot.send_message(chat_id=chat_id,
                        text=f"🔔 *ALERTE PRIX !*\n\n*{alert['coin_id'].upper()}* a atteint *${price:,.4f}*\nObjectif : ${alert['target']:,.2f} ✅",
                        parse_mode="Markdown")
                    alert_list.remove(alert)
            except:
                pass

async def heure(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not ctx.args:
        await update.message.reply_text("Usage : /heure Tokyo")
        return
    city = " ".join(ctx.args).lower()
    TIMEZONES = {
        "tokyo": ("Tokyo 🇯🇵", 9), "japon": ("Tokyo 🇯🇵", 9),
        "paris": ("Paris 🇫🇷", 1), "france": ("Paris 🇫🇷", 1),
        "bruxelles": ("Bruxelles 🇧🇪", 1), "belgique": ("Bruxelles 🇧🇪", 1),
        "london": ("Londres 🇬🇧", 0), "londres": ("Londres 🇬🇧", 0),
        "new york": ("New York 🇺🇸", -5), "dubai": ("Dubai 🇦🇪", 4),
        "moscou": ("Moscou 🇷🇺", 3), "berlin": ("Berlin 🇩🇪", 1),
        "madrid": ("Madrid 🇪🇸", 1), "rome": ("Rome 🇮🇹", 1),
        "sydney": ("Sydney 🇦🇺", 11), "beijing": ("Pékin 🇨🇳", 8),
        "istanbul": ("Istanbul 🇹🇷", 3), "alger": ("Alger 🇩🇿", 1),
        "tunis": ("Tunis 🇹🇳", 1), "casablanca": ("Casablanca 🇲🇦", 0),
        "miami": ("Miami 🇺🇸", -5), "montreal": ("Montréal 🇨🇦", -5),
        "seoul": ("Séoul 🇰🇷", 9), "bangkok": ("Bangkok 🇹🇭", 7),
    }
    match = TIMEZONES.get(city)
    if not match:
        await update.message.reply_text("❌ Ville non trouvée. Ex : Tokyo, Paris, Dubai...")
        return
    name, offset = match
    local = datetime.now(timezone.utc) + timedelta(hours=offset)
    await update.message.reply_text(
        f"🕐 *Heure — {name}*\n\n⏰ *{local.strftime('%H:%M:%S')}*\n🗓️ {local.strftime('%d/%m/%Y')}\n🌍 UTC{'+' if offset >= 0 else ''}{offset}",
        parse_mode="Markdown"
    )

async def session(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    now_utc = datetime.now(timezone.utc)
    is_weekend = now_utc.weekday() >= 5
    ete = now_utc.month in [3,4,5,6,7,8,9,10]
    MARCHES = [
        {"nom": "Sydney 🇦🇺",    "open_utc": 22, "close_utc": 7,  "local_offset": 11 if ete else 10},
        {"nom": "Tokyo 🇯🇵",     "open_utc": 0,  "close_utc": 6,  "local_offset": 9},
        {"nom": "Hong Kong 🇭🇰", "open_utc": 1,  "close_utc": 8,  "local_offset": 8},
        {"nom": "Frankfurt 🇩🇪", "open_utc": 7,  "close_utc": 15, "local_offset": 2 if ete else 1},
        {"nom": "Londres 🇬🇧",   "open_utc": 8,  "close_utc": 16, "local_offset": 1 if ete else 0},
        {"nom": "New York 🇺🇸",  "open_utc": 14, "close_utc": 21, "local_offset": -4 if ete else -5},
    ]
    bxl_offset = 2 if ete else 1
    bxl_time = now_utc + timedelta(hours=bxl_offset)
    now_minutes = now_utc.hour * 60 + now_utc.minute

    def minutes_until(target_h, current_min):
        target_min = target_h * 60
        return target_min - current_min if target_min > current_min else (24 * 60) - current_min + target_min

    def fmt(mins):
        h, m = mins // 60, mins % 60
        return f"{h}h{m:02d}" if h > 0 else f"{m} min"

    text = "🕐 *Sessions des marchés*\n"
    text += f"📍 Bruxelles : *{bxl_time.strftime('%H:%M')}*\n"
    if is_weekend:
        text += "📅 *Weekend — marchés fermés*\n"
    text += "\n"

    for m in MARCHES:
        nom, open_h, close_h, local_offset = m["nom"], m["open_utc"], m["close_utc"], m["local_offset"]
        local_time = now_utc + timedelta(hours=local_offset)
        open_min, close_min = open_h * 60, close_h * 60
        is_open = (open_min <= now_minutes < close_min) if open_min < close_min else (now_minutes >= open_min or now_minutes < close_min)
        if is_weekend:
            is_open = False
        if is_open:
            status = "🟢"
            detail = f"⏳ Ferme dans *{fmt(minutes_until(close_h, now_minutes))}*"
        else:
            status = "🔴"
            if is_weekend:
                days = (7 - now_utc.weekday()) % 7 or 7
                open_monday = now_utc.replace(hour=open_h, minute=0, second=0) + timedelta(days=days)
                total_mins = int((open_monday - now_utc).total_seconds() / 60)
                detail = f"⏳ Ouvre lundi dans *{fmt(total_mins)}*"
            else:
                detail = f"⏳ Ouvre dans *{fmt(minutes_until(open_h, now_minutes))}*"
        text += f"{status} *{nom}* ({local_time.strftime('%H:%M')})\n   {detail}\n\n"

    text += "🟢 *Crypto* — Ouvert 24h/24 7j/7\n"
    text += f"{'🟢' if not is_weekend else '🔴'} *Forex* — {'Ouvert lun-ven' if not is_weekend else 'Fermé ce weekend'}"
    await update.message.reply_text(text, parse_mode="Markdown")

async def ping(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    import time
    start = time.time()
    msg = await update.message.reply_text("🏓 Ping...")
    elapsed = (time.time() - start) * 1000
    emoji = "🟢" if elapsed < 200 else "🟡" if elapsed < 500 else "🔴"
    await msg.edit_text(
        f"🏓 *Pong !*\n\n{emoji} Latence : *{elapsed:.0f} ms*\n{'Excellent !' if elapsed < 200 else 'Correct.' if elapsed < 500 else 'Lent...'}",
        parse_mode="Markdown"
    )

async def handle_message(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    text = update.message.text

    if update.effective_chat.type in ["group", "supergroup"]:
        bot_username = (await ctx.bot.get_me()).username
        if f"@{bot_username}" in text:
            text = text.replace(f"@{bot_username}", "").strip()
        elif text.upper().startswith("RT "):
            text = text[3:].strip()
        elif text.upper() == "RT":
            text = "Bonjour"
        else:
            return

    if not text:
        return
    if chat_id not in histories:
        histories[chat_id] = load_history(chat_id)

    await ctx.bot.send_chat_action(chat_id=chat_id, action="typing")

    extra = ""
    if is_crypto_query(text):
        data = get_crypto_price(text)
        if data:
            extra = f"\n\nDonnées crypto : {data}"
    elif needs_search(text):
        extra = f"\n\nGoogle : {google_search(text)}"
    histories[chat_id].append({"role": "user", "content": text + extra})

    try:
        FRAMES = ["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧"]
        STEPS = ["🤖 Atlas génère...", "🔍 Nexus vérifie...", "✅ Apex valide..."]

        status_msg = await update.message.reply_text(f"{FRAMES[0]} Analyse en cours...")
        done = False

        async def animate():
            i = 0
            step_idx = 0
            while not done:
                step = STEPS[min(step_idx, len(STEPS)-1)]
                frame = FRAMES[i % len(FRAMES)]
                try:
                    await status_msg.edit_text(f"{frame} {step}")
                except:
                    pass
                await asyncio.sleep(0.4)
                i += 1
                if i % 4 == 0:
                    step_idx += 1

        anim_task = asyncio.create_task(animate())

        # ask_ai dans un thread séparé pour ne pas bloquer
        loop = asyncio.get_event_loop()
        r3 = await loop.run_in_executor(None, ask_ai, histories[chat_id])

        done = True
        anim_task.cancel()
        try:
            await anim_task
        except asyncio.CancelledError:
            pass

        await status_msg.delete()
        histories[chat_id].append({"role": "assistant", "content": r3})
        save_history(chat_id, histories[chat_id])

        await update.message.reply_text(r3)

    except Exception as e:
        await update.message.reply_text("❌ Erreur. Réessayez.")
        print(f"Erreur handle_message: {e}")

app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()

for cmd, func in [
    ("start", start), ("clear", clear),
    ("crypto", crypto), ("top10", top10),
    ("fear", fear), ("dominance", dominance), ("compare", compare),
    ("convert", convert), ("meteo", meteo), ("wiki", wiki),
    ("news", news), ("volume", volume), ("alerte", alerte),
    ("ping", ping), ("session", session), ("heure", heure),
    ("citation", citation), ("blague", blague),
    ("de", de), ("pile", pile), ("vocal", vocal), ("mdp", mdp), ("calc", calc),
]:
    app.add_handler(CommandHandler(cmd, func))

app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

job_queue = app.job_queue
job_queue.run_repeating(check_alerts, interval=300, first=10)

import threading as _threading
from http.server import BaseHTTPRequestHandler, HTTPServer

class _KeepAliveHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Bot actif")
    def log_message(self, format, *args):
        pass

_threading.Thread(target=lambda: HTTPServer(("0.0.0.0", 5000), _KeepAliveHandler).serve_forever(), daemon=True).start()
print("🌐 Keep-alive actif")
print("🤖 Bot démarré !")
app.run_polling()
