import re
from telethon import TelegramClient

# ==== ДАННЫЕ ====
API_ID = 26789524
API_HASH = "2fb749c613c14d49170dcd1667ea0428"
CHANNEL = -1001251772017
# ================

PROMO_WORDS = ["պրոմոկոդ", "փրոմոքոդ", "պրոմոքոդ", "промокод"]

# код: ЛАТИНИЦА капсом, 4-20 символов, допускаем цифры и _ -
# БЕЗ требования цифры внутри!
CANDIDATE_RE = re.compile(r"\b[A-Z][A-Z0-9_\-]{3,19}\b")

# слова-исключения, которые НЕ являются кодами
STOPWORDS = {
    "TRICK", "TREAT", "ID", "VBET", "IPHONE", "PRO", "BONUS",
    "SPORT", "CASINO", "LIVE", "FREE", "WIN", "APP", "SMS",
}

client = TelegramClient("vbet_session", API_ID, API_HASH)

def find_candidates(text):
    result = []
    for m in CANDIDATE_RE.findall(text):
        if m in STOPWORDS:
            continue
        # отсекаем чисто цифры
        if m.isdigit():
            continue
        # отсекаем слишком короткие (меньше 4)
        if len(m) < 4:
            continue
        result.append(m)
    return result

async def main():
    await client.start()
    messages = await client.get_messages(CHANNEL, limit=50)

    for msg in messages:
        if not msg.text:
            continue

        text_lower = msg.text.lower()

        # ГЛАВНОЕ УСЛОВИЕ: слово "промокод" ОБЯЗАТЕЛЬНО
        if not any(w in text_lower for w in PROMO_WORDS):
            continue

        candidates = find_candidates(msg.text)

        print("=" * 60)
        print(f"ID: {msg.id} | Дата: {msg.date}")
        print(f"Кандидаты: {candidates if candidates else 'НЕ НАЙДЕНО'}")
        print("-" * 60)
        print(msg.text)
        print()

with client:
    client.loop.run_until_complete(main())