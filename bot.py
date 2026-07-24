import asyncio
import aiohttp
from aiogram import Bot, types
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

# ==========================================
# ✅ ТВОЙ ТОКЕН:
ACCESS_TOKEN = "636b0ed4-0e0f-4395-8fe0-b25505fffa73"
# ==========================================

BOT_TOKEN = "8962739932:AAF2aMs2z5Ca_nQ37nx8LV4HUj2SfBbPcsQ"
YOUR_ID = -5328766642
API_URL = "https://api.mrkt.land/api/v1/gifts/saling"

bot = Bot(token=BOT_TOKEN)
sent_ids = set()
first_run = True

async def check_gifts():
    """Проверяет новые подарки каждые 5 секунд"""
    global first_run
    
    headers = {
        "accept": "*/*",
        "accept-language": "ru,en;q=0.9",
        "content-type": "application/json",
        "cookie": f"_ym_uid=178316522198248413; _ym_d=1783165221; _ga=GA1.1.712218290.1783165221; _tt_enable_cookie=1; _ttp=01KWPEVZGFKM4N9XGHCXFGYNGK_.tt.1; __ddg1_=UxPKL0IgGUXGwO7y7nJx; _gcl_au=1.1.1185489807.1784641150; _ym_isad=1; access_token={ACCESS_TOKEN}; _ym_visorc=w; _ga_DCG4VXF4VF=GS2.1.s1784834604$o18$g1$t1784837060$j46$l0$h0; ttcsid_D8SJJD3C77U1674M5IKG=1784835090787::EZFWNTJx-p00_yBOAnKI.16.1784837067263.1; ttcsid=1784835090787::xCekJhYDdcf-e5V7GQJE.16.1784837067263.0::1.2072194.2073170::1093581.96.564.110::1094888.185.1086",
        "origin": "https://www.mrkt.land",
        "referer": "https://www.mrkt.land/",
        "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/148.0.0.0 YaBrowser/26.6.0.0 Safari/537.36",
        "x-fingerprint": "e4d5637c40712cb876339c3849d22d28"
    }
    
    payload = {
        "collectionNames": [],
        "ordering": "None",
        "count": 10,
        "cursor": "",
        "modelNames": [],
        "symbolNames": [],
        "backdropNames": [],
        "minPrice": None,
        "maxPrice": None,
        "lowToHigh": False,
        "giftType": None,
        "isNew": None,
        "isPremarket": None,
        "isCrafted": None,
        "isTransferable": None,
        "luckyBuy": None,
        "number": None,
        "tgCanBeCraftedFrom": None
    }
    
    # При первом запуске - запоминаем все подарки
    print("📥 Загрузка существующих подарков...")
    async with aiohttp.ClientSession() as session:
        async with session.post(API_URL, json=payload, headers=headers) as resp:
            if resp.status == 200:
                data = await resp.json()
                gifts = data.get("gifts", [])
                for gift in gifts:
                    sent_ids.add(gift.get("id"))
                first_run = False
                print(f"✅ Запомнено {len(sent_ids)} подарков")
                await bot.send_message(
                    chat_id=YOUR_ID,
                    text=f"🚀 **БОТ ЗАПУЩЕН!**\n\n📦 Запомнено {len(sent_ids)} подарков\n⏱️ Проверка каждые 5 сек.\n\n🟢 Жду новые подарки..."
                )
    
    while True:
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(API_URL, json=payload, headers=headers) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        gifts = data.get("gifts", [])
                        
                        for gift in gifts:
                            gift_id = gift.get("id")
                            if gift_id and gift_id not in sent_ids:
                                sent_ids.add(gift_id)
                                
                                # Получаем данные
                                price = gift.get("salePrice", 0) / 1_000_000_000
                                title = gift.get("title", "Unknown")
                                number = gift.get("number", "???")
                                collection = gift.get("collectionName", "Unknown")
                                
                                # ⚡ УБИРАЕМ ПРОБЕЛЫ!
                                title_no_space = title.replace(" ", "")
                                tg_link = f"https://t.me/nft/{title_no_space}-{number}"
                                
                                msg = (
                                    f"🎁 **НОВЫЙ ПОДАРОК!**\n"
                                    f"📦 {tg_link}\n"
                                    f"📂 {collection}\n"
                                    f"💰 {price:.3f} TON"
                                )
                                
                                # Кнопка со ссылкой на MRKT
                                gift_string = gift.get("giftIdString", "")
                                mrkt_url = f"https://www.mrkt.land/ru/telegram/gift/{gift_string}"
                                
                                keyboard = InlineKeyboardMarkup(
                                    inline_keyboard=[
                                        [InlineKeyboardButton(text="🔗 Открыть в MRKT", url=mrkt_url)]
                                    ]
                                )
                                
                                await bot.send_message(
                                    chat_id=YOUR_ID,
                                    text=msg,
                                    reply_markup=keyboard,
                                    parse_mode="Markdown"
                                )
                                
                                print(f"✅ {title} #{number} | {collection} | {price:.3f} TON")
                                await asyncio.sleep(0.5)
                    else:
                        print(f"❌ Ошибка {resp.status}")
                        
        except Exception as e:
            print(f"❌ Ошибка: {e}")
        
        await asyncio.sleep(5)

async def main():
    print("🚀 БОТ ЗАПУЩЕН!")
    print("📡 Жду новые подарки...")
    await check_gifts()

if __name__ == "__main__":
    asyncio.run(main())