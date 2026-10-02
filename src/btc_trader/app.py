"""Composition root: this is the only place that assembles concrete services."""

from btc_trader.config import Settings
from btc_trader.exchanges.base import Exchange
from btc_trader.notifications.telegram import TelegramNotifier
from btc_trader.reporting import DailyReporter
from btc_trader.runtime.engine import TradingEngine
from btc_trader.runtime.execution import TradeExecutor
from btc_trader.storage.trades import TradeRecorder
from btc_trader.strategy.trend import TrendStrategy


def build_engine(settings: Settings, exchange: Exchange) -> TradingEngine:
    recorder = TradeRecorder(settings.data_dir)
    recorder.migrate_old_trades()
    strategy = TrendStrategy(settings.stop_loss_percent, settings.take_profit_percent,
                             settings.cooldown_minutes)
    notifier = TelegramNotifier(settings.tg_bot_token, settings.tg_chat_id,
                                enabled=settings.enable_notification)
    executor = TradeExecutor(settings, exchange, strategy, recorder, notifier)
    executor.restore()
    return TradingEngine(settings, exchange, executor, DailyReporter(recorder))
