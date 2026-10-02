"""All Binance SDK calls and exchange-specific quantity rules live here."""

import time
from decimal import Decimal, ROUND_DOWN
from math import lcm

from btc_trader.config import Settings


class BinanceExchange:
    def __init__(self, settings: Settings, *, client=None):
        if client is None:
            from binance.client import Client

            client = Client(settings.api_key, settings.api_secret, testnet=settings.testnet)
        self.client = client
        self.symbol = settings.symbol
        info = self.client.get_symbol_info(self.symbol)
        if not info or info.get("status") != "TRADING":
            raise ValueError(f"交易对不可交易: {self.symbol}")
        self.filters = {item["filterType"]: item for item in info["filters"]}
        lot = self.filters["LOT_SIZE"]
        market_lot = self.filters.get("MARKET_LOT_SIZE", lot)
        self.step = Decimal(lot["stepSize"])
        self.market_step = Decimal(market_lot["stepSize"])
        self.min_quantity = max(Decimal(lot["minQty"]), Decimal(market_lot["minQty"]))
        self.max_quantity = min(Decimal(lot["maxQty"]), Decimal(market_lot["maxQty"]))
        if self.step <= 0:
            raise ValueError("交易对数量步长无效")

    def price(self) -> float:
        value = float(self.client.get_symbol_ticker(symbol=self.symbol)["price"])
        if value <= 0:
            raise ValueError("交易所返回无效价格")
        return value

    def balance(self, asset: str) -> float:
        # Unknown balance must propagate as an error, never become a zero balance.
        return float(self.client.get_asset_balance(asset=asset)["free"])

    def candles(self, interval: str, limit: int) -> tuple[list[float], list[float]]:
        rows = self.client.get_klines(symbol=self.symbol, interval=interval, limit=limit + 1)
        now_ms = int(time.time() * 1000)
        closed = [row for row in rows if int(row[6]) < now_ms][-limit:]
        return [float(row[4]) for row in closed], [float(row[5]) for row in closed]

    def normalize_quantity(self, quantity: Decimal) -> Decimal:
        steps = [self.step]
        if self.market_step > 0:
            steps.append(self.market_step)
        scale = 10 ** max(-step.as_tuple().exponent for step in steps)
        common_step = Decimal(lcm(*(int(step * scale) for step in steps))) / scale
        result = (quantity / common_step).to_integral_value(rounding=ROUND_DOWN) * common_step
        if result < self.min_quantity or result > self.max_quantity or result <= 0:
            raise ValueError("卖出数量不满足交易所数量限制")
        return result

    def buy(self, quote_amount: float, client_order_id: str) -> dict:
        return self.client.order_market_buy(
            symbol=self.symbol, quoteOrderQty=quote_amount,
            newClientOrderId=client_order_id, newOrderRespType="FULL",
        )

    def sell(self, quantity: Decimal, client_order_id: str) -> dict:
        return self.client.order_market_sell(
            symbol=self.symbol, quantity=format(quantity, "f"),
            newClientOrderId=client_order_id, newOrderRespType="FULL",
        )

    def close(self) -> None:
        self.client.close_connection()
