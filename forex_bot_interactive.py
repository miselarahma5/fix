"""
Forex AI Trading Bot - INTERACTIVE VERSION
ULTRA FINAL STABLE VERSION
"""

import MetaTrader5 as mt5
import os
from dotenv import load_dotenv
import time

load_dotenv()


class InteractiveTradingBot:

    def __init__(self):
        self.mt5_login = int(os.getenv("MT5_LOGIN", "0"))
        self.mt5_password = os.getenv("MT5_PASSWORD", "")
        self.mt5_server = os.getenv("MT5_SERVER", "")

        self.default_lot_size = float(os.getenv("DEFAULT_LOT_SIZE", "0.01"))
        self.stop_loss_percent = float(os.getenv("STOP_LOSS_PERCENT", "1.0"))
        self.take_profit_percent = float(os.getenv("TAKE_PROFIT_PERCENT", "10.0"))

    # ================= CONNECT =================

    def connect_mt5(self):

        if not mt5.initialize():
            print("❌ MT5 initialization failed")
            return False

        print("✅ MT5 initialized")

        if self.mt5_login and self.mt5_password and self.mt5_server:
            if not mt5.login(self.mt5_login, self.mt5_password, self.mt5_server):
                print("❌ Login failed")
                return False

        acc = mt5.account_info()
        if acc:
            print(f"✅ Login OK | Balance: ${acc.balance}")

        return True

    # ================= SYMBOL AUTO FIX =================

    def fix_symbol(self, symbol):

        symbol = symbol.upper().replace("SYMBOL:", "").strip()

        info = mt5.symbol_info(symbol)
        if info:
            return symbol

        print("🔍 Auto-detecting broker symbol...")
        all_symbols = mt5.symbols_get()

        # Priority GOLD → XAUUSD
        if "XAU" in symbol:
            for s in all_symbols:
                if "XAUUSD" in s.name:
                    print(f"✅ Using: {s.name}")
                    return s.name

        # startswith
        for s in all_symbols:
            if s.name.startswith(symbol[:6]):
                print(f"✅ Using: {s.name}")
                return s.name

        # contains
        for s in all_symbols:
            if symbol[:3] in s.name:
                print(f"✅ Using: {s.name}")
                return s.name

        return None

    # ================= ORDER =================

    def test_market_order(self, symbol, direction, lot_size=None):

        if lot_size is None:
            lot_size = self.default_lot_size

        print("\n" + "=" * 60)
        print("🧪 TESTING MARKET ORDER")
        print("=" * 60)

        symbol = self.fix_symbol(symbol)
        if not symbol:
            print("❌ Symbol not found")
            return False

        mt5.symbol_select(symbol, True)
        time.sleep(1)

        info = mt5.symbol_info(symbol)
        if not info:
            print("❌ Symbol info error")
            return False

        tick = mt5.symbol_info_tick(symbol)
        if not tick:
            print("❌ No price data")
            return False

        price = tick.ask if direction == "BUY" else tick.bid

        # SL TP
        if direction == "BUY":
            sl = price * (1 - self.stop_loss_percent / 100)
            tp = price * (1 + self.take_profit_percent / 100)
        else:
            sl = price * (1 + self.stop_loss_percent / 100)
            tp = price * (1 - self.take_profit_percent / 100)

        sl = round(sl, info.digits)
        tp = round(tp, info.digits)

        print(f"Symbol: {symbol}")
        print(f"Price: {price}")
        print(f"SL: {sl}")
        print(f"TP: {tp}")

        confirm = input("Open trade? (y/n): ")
        if confirm.lower() != "y":
            return False

        order_type = mt5.ORDER_TYPE_BUY if direction == "BUY" else mt5.ORDER_TYPE_SELL

        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": symbol,
            "volume": lot_size,
            "type": order_type,
            "price": price,
            "sl": sl,
            "tp": tp,
            "deviation": 20,
            "magic": 123456,
            "comment": "TEST",
            "type_time": mt5.ORDER_TIME_GTC,
        }

        # ===== SMART FILLING MODE RETRY =====

        filling_modes = [
            mt5.ORDER_FILLING_RETURN,
            mt5.ORDER_FILLING_IOC,
            mt5.ORDER_FILLING_FOK,
        ]

        result = None

        for fill in filling_modes:

            request["type_filling"] = fill
            print(f"🔄 Trying filling mode: {fill}")

            result = mt5.order_send(request)

            if result.retcode == mt5.TRADE_RETCODE_DONE:
                break

        if result.retcode != mt5.TRADE_RETCODE_DONE:
            print("❌ ORDER FAILED")
            print(result)
            return False

        print("✅ ORDER SUCCESS")
        print(f"Ticket: {result.order}")
        return True


# ================= MENU =================

def show_menu():
    print("""
1. Test Gold
2. Test EURUSD
3. Test GBPUSD
4. Custom Symbol
0. Exit
""")


def main():

    bot = InteractiveTradingBot()

    if not bot.connect_mt5():
        return

    while True:
        show_menu()
        c = input("Choice: ")

        if c == "1":
            d = input("BUY/SELL: ").upper()
            bot.test_market_order("XAUUSD", d)

        elif c == "2":
            d = input("BUY/SELL: ").upper()
            bot.test_market_order("EURUSD", d)

        elif c == "3":
            d = input("BUY/SELL: ").upper()
            bot.test_market_order("GBPUSD", d)

        elif c == "4":
            s = input("Symbol: ")
            d = input("BUY/SELL: ").upper()
            bot.test_market_order(s, d)

        elif c == "0":
            mt5.shutdown()
            break


if __name__ == "__main__":
    main()
