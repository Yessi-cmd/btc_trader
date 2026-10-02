"""Scheduling and strategy evaluation; no Binance SDK or filesystem calls."""

import logging
import time
from datetime import datetime, timedelta
from threading import Event

from btc_trader.config import Settings
from btc_trader.exchanges.base import Exchange
from btc_trader.reporting import DailyReporter
from btc_trader.runtime.execution import TradeExecutor, TradingHalted
from btc_trader.strategy.indicators import TechnicalIndicators


class TradingEngine:
    def __init__(self, settings: Settings, exchange: Exchange,
                 executor: TradeExecutor, reporter: DailyReporter):
        self.settings = settings
        self.exchange = exchange
        self.executor = executor
        self.strategy = executor.strategy
        self.reporter = reporter
        self.stop_event = Event()
        self.logger = logging.getLogger("btc_trader.engine")
        self.prices = []
        self.volumes = []
        self.prices_4h = []
        self.last_refresh = None
        self.last_refresh_4h = None
        self.last_price = None
        self.last_report_date = datetime.now().date()
        self.check_count = 0

    def tick(self) -> None:
        now = time.monotonic()
        # Refresh failures propagate; a stale snapshot cannot generate a new buy.
        # Exit checks run before optional history/report work for existing positions.
        price = self.exchange.price()
        if self.strategy.position_open:
            self.strategy.update_highest_price(price)
            should_sell, reason = self.strategy.should_sell(price)
            if should_sell:
                self.executor.sell(reason)
        else:
            if self.last_refresh is None or now - self.last_refresh >= 900:
                self.prices, self.volumes = self.exchange.candles("15m", 100)
                if len(self.prices) < 20:
                    raise ValueError("已收盘 15m K线不足")
                self.last_refresh = now
            if self.last_refresh_4h is None or now - self.last_refresh_4h >= 14400:
                self.prices_4h, _ = self.exchange.candles("4h", 50)
                if len(self.prices_4h) < 20:
                    raise ValueError("已收盘 4h K线不足")
                self.last_refresh_4h = now
            signal, reason = self.strategy.should_buy(
                price, self.last_price, self.prices,
                TechnicalIndicators.detect_4h_trend(self.prices_4h),
                TechnicalIndicators.calculate_volume_ratio(self.volumes),
            )
            if signal and self.exchange.balance("USDT") >= self.settings.trade_amount:
                self.logger.info("买入信号: %s", reason)
                self.executor.buy()
        self.last_price = price
        self.check_count += 1
        if self.check_count % 60 == 0:
            self.logger.info("监控: 价格 %.2f，持仓 %s", price, self.strategy.position_open)
        today = datetime.now().date()
        if today != self.last_report_date:
            date = (today - timedelta(days=1)).isoformat()
            report = self.reporter.generate(self.exchange.balance("USDT"), date)
            self.logger.info(report)
            self.executor.notifier.notify_daily_report(report)
            self.last_report_date = today

    def run(self) -> None:
        errors = 0
        self.logger.info("开始运行: %s，环境 %s", self.settings.symbol,
                         "testnet" if self.settings.testnet else "live")
        while not self.stop_event.is_set():
            try:
                self.tick()
                errors = 0
                delay = self.settings.poll_seconds
            except TradingHalted:
                self.logger.exception("交易停止，请核对订单与持仓")
                self.executor.notifier.notify_error("交易停止，请检查日志及 pending_order.json")
                raise
            except Exception:
                errors += 1
                delay = min(5 * 2 ** min(errors, 6), 300)
                self.logger.exception("运行失败，%s 秒后重试", delay)
                if errors == 10:
                    self.executor.notifier.notify_error("连续运行失败10次，请检查日志")
            self.stop_event.wait(delay)

    def stop(self) -> None:
        self.stop_event.set()
