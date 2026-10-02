"""Position ownership and order lifecycle, independent of the polling loop."""

import logging
import time
from decimal import Decimal
from uuid import uuid4

from btc_trader.config import Settings
from btc_trader.exchanges.base import Exchange
from btc_trader.storage.trades import TradeRecorder
from btc_trader.strategy.trend import TrendStrategy


class TradingHalted(RuntimeError):
    """An unresolved order or inconsistent position needs manual reconciliation."""


class TradeExecutor:
    def __init__(self, settings: Settings, exchange: Exchange,
                 strategy: TrendStrategy, recorder: TradeRecorder, notifier):
        self.settings = settings
        self.exchange = exchange
        self.strategy = strategy
        self.recorder = recorder
        self.notifier = notifier
        self.quantity = Decimal("0")
        self.logger = logging.getLogger("btc_trader.execution")

    def restore(self) -> None:
        pending = self.recorder.load_pending()
        if pending:
            raise TradingHalted(f"存在未核对订单 {pending['client_order_id']}，请先核对交易所与本地记录")
        position = self.recorder.load_position()
        if not position:
            # Existing account assets are not this bot's position.
            return
        quantity = Decimal(str(position["quantity"]))
        entry = float(position["entry_price"])
        if quantity <= 0 or entry <= 0:
            raise TradingHalted("持仓记录无效，请先核对")
        balance = Decimal(str(self.exchange.balance(self.settings.symbol[:-4])))
        if balance < quantity:
            raise TradingHalted("账户可用余额不足以覆盖记录持仓，请先核对；记录已保留")
        self.quantity = quantity
        self.strategy.entry_price = entry
        self.strategy.position_open = True

    def _begin(self, side: str, **details) -> str:
        if self.recorder.load_pending():
            raise TradingHalted("存在未核对订单，禁止再次下单")
        client_id = "btc_" + uuid4().hex[:28]
        self.recorder.save_pending({
            "client_order_id": client_id, "symbol": self.settings.symbol,
            "side": side, "created_at": time.time(), **details,
        })
        return client_id

    @staticmethod
    def _fill(order: dict) -> tuple[Decimal, float, float]:
        quantity = Decimal(order["executedQty"])
        amount = float(order["cummulativeQuoteQty"])
        if order.get("status") != "FILLED" or quantity <= 0 or amount <= 0:
            raise TradingHalted("订单未完全成交，需要核对")
        return quantity, amount / float(quantity), amount

    def buy(self) -> None:
        if self.strategy.position_open:
            raise TradingHalted("已有持仓，禁止重复买入")
        client_id = self._begin("BUY", quote_amount=self.settings.trade_amount)
        try:
            order = self.exchange.buy(self.settings.trade_amount, client_id)
            quantity, price, amount = self._fill(order)
            base = self.settings.symbol[:-4]
            base_fee = sum((Decimal(fill["commission"]) for fill in order.get("fills", [])
                            if fill["commissionAsset"] == base), Decimal("0"))
            quantity -= base_fee
            if quantity <= 0:
                raise TradingHalted("成交净数量无效")
            self.recorder.save_position(price, float(quantity))
            self.recorder.record_trade("buy", price, amount, quantity=float(quantity),
                                       order_id=order["orderId"], client_order_id=client_id,
                                       fills=order.get("fills", []))
            self.quantity = quantity
            self.strategy.entry_price = price
            self.strategy.position_open = True
            self.strategy.highest_since_entry = price
            self.recorder.clear_pending()
        except Exception as error:
            raise TradingHalted(f"买入结果或持久化状态待核对，订单 {client_id}；停止自动交易") from error
        self.logger.info("买入成交: %.2f USDT，数量 %s", price, quantity)
        self.notifier.notify_buy(self.settings.symbol, price, amount)

    def sell(self, reason: str) -> None:
        if not self.strategy.position_open or self.quantity <= 0:
            raise TradingHalted("无机器人持仓，禁止卖出")
        balance = Decimal(str(self.exchange.balance(self.settings.symbol[:-4])))
        if balance < self.quantity:
            raise TradingHalted("账户余额与机器人持仓不一致，请先核对")
        quantity = self.exchange.normalize_quantity(self.quantity)
        client_id = self._begin("SELL", quantity=str(quantity))
        try:
            order = self.exchange.sell(quantity, client_id)
            executed, price, amount = self._fill(order)
            if executed != quantity:
                raise TradingHalted("成交数量与提交数量不一致")
            profit = (price / self.strategy.entry_price - 1) * 100
            self.recorder.record_trade("sell", price, amount, reason,
                                       quantity=float(executed), order_id=order["orderId"],
                                       client_order_id=client_id, fills=order.get("fills", []))
            self.recorder.clear_position()
            self.quantity = Decimal("0")
            self.strategy.position_open = False
            self.strategy.entry_price = None
            self.strategy.highest_since_entry = None
            self.strategy.last_sell_time = time.time()
            self.recorder.clear_pending()
        except Exception as error:
            raise TradingHalted(f"卖出结果或持久化状态待核对，订单 {client_id}；停止自动交易") from error
        self.logger.info("卖出成交: %.2f USDT，原因 %s，毛收益 %.2f%%", price, reason, profit)
        self.notifier.notify_sell(self.settings.symbol, price, reason, profit)
