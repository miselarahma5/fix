import os
import asyncio
from dotenv import load_dotenv

asyncio.set_event_loop(asyncio.new_event_loop())

import MetaTrader5 as mt5
from telethon import TelegramClient, events
from openai import OpenAI

load_dotenv()

client = OpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=os.getenv("OPENROUTER_API_KEY"),
)

# ================= CONFIG =================
class Config:
    MT5_PATH=os.getenv("MT5_PATH")
    MT5_LOGIN=int(os.getenv("MT5_LOGIN"))
    MT5_PASSWORD=os.getenv("MT5_PASSWORD")
    MT5_SERVER=os.getenv("MT5_SERVER")

    TG_API_ID=int(os.getenv("TG_API_ID"))
    TG_API_HASH=os.getenv("TG_API_HASH")
    TG_CHANNEL=os.getenv("TG_CHANNEL")

    LOT=float(os.getenv("DEFAULT_LOT_SIZE","0.01"))
    MIN_CONF=float(os.getenv("MIN_SENTIMENT_SCORE","0.3"))

# ================= AI =================
class SentimentAnalyzer:

    def analyze(self,text):
        try:
            prompt=f"""
Forex news sentiment.

{text}

Return JSON:
{{"direction":"BUY or SELL","confidence":0-100}}
"""

            r=client.chat.completions.create(
                model="openai/gpt-4o-mini",
                messages=[{"role":"user","content":prompt}],
                temperature=0,
                max_tokens=60
            )

            import json,re
            txt=re.sub(r"```|json","",r.choices[0].message.content)
            d=json.loads(txt)

            conf=d["confidence"]/100
            if conf<Config.MIN_CONF:
                return None

            return d

        except:
            return None

# ================= MT5 =================
class Trader:

    def connect(self):
        if not mt5.initialize(path=Config.MT5_PATH): return False
        if not mt5.login(Config.MT5_LOGIN,password=Config.MT5_PASSWORD,server=Config.MT5_SERVER): return False
        print("✅ MT5 Connected")
        return True

    def trade_gold(self,side):

        symbol="XAUUSDc"

        info=mt5.symbol_info(symbol)
        if not info:
            print("Symbol not found")
            return

        mt5.symbol_select(symbol,True)

        lot=max(Config.LOT,info.volume_min)
        lot=round(lot/info.volume_step)*info.volume_step

        tick=mt5.symbol_info_tick(symbol)
        price=tick.ask if side=="BUY" else tick.bid
        order=mt5.ORDER_TYPE_BUY if side=="BUY" else mt5.ORDER_TYPE_SELL

        filling_modes=[
            mt5.ORDER_FILLING_FOK,
            mt5.ORDER_FILLING_IOC,
            mt5.ORDER_FILLING_RETURN
        ]

        for mode in filling_modes:

            req={
                "action":mt5.TRADE_ACTION_DEAL,
                "symbol":symbol,
                "volume":lot,
                "type":order,
                "price":price,
                "deviation":20,
                "type_time":mt5.ORDER_TIME_GTC,
                "type_filling":mode,
            }

            r=mt5.order_send(req)

            if r.retcode==mt5.TRADE_RETCODE_DONE:
                print(f"✅ GOLD TRADE OPENED {side}")
                return
            else:
                print(f"❌ Mode {mode} failed")

        print("🚫 All filling modes rejected by broker")

# ================= TELEGRAM =================
class TG:

    def __init__(self,cb):
        self.client=TelegramClient("session",Config.TG_API_ID,Config.TG_API_HASH)
        self.cb=cb

        @self.client.on(events.NewMessage(chats=Config.TG_CHANNEL))
        async def handler(e):
            if e.message.text:
                self.cb(e.message.text)

    def run(self):
        self.client.start()
        self.client.run_until_disconnected()

# ================= BOT =================
class Bot:

    def __init__(self):
        self.ai=SentimentAnalyzer()
        self.trader=Trader()

    def on_news(self,text):
        print("\nNEWS:",text[:120])

        r=self.ai.analyze(text)
        if not r:
            print("No signal")
            return

        print("AI:",r)

        self.trader.trade_gold(r["direction"])

    def start(self):
        if not self.trader.connect(): return
        TG(self.on_news).run()

# ================= RUN =================
if __name__=="__main__":
    Bot().start()
