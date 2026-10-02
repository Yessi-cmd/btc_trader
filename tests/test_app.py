import contextlib
import io
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock, patch

from btc_trader.app import build_engine
from btc_trader.cli import main
from btc_trader.config import Settings
from btc_trader.notifications.telegram import TelegramNotifier
from btc_trader.storage.trades import TradeRecorder


class ApplicationTests(unittest.TestCase):
    def test_composed_engine_buy_restore_and_sell(self):
        with tempfile.TemporaryDirectory() as directory:
            settings = Settings(data_dir=Path(directory))
            exchange = Mock()
            exchange.price.return_value = 100
            exchange.balance.return_value = 1000
            exchange.candles.side_effect = [(list(range(120, 100, -1)), [1] * 20),
                                           (list(range(50, 100)), [1] * 50)]
            exchange.buy.return_value = {
                "status": "FILLED", "executedQty": "1", "cummulativeQuoteQty": "100",
                "orderId": 1, "fills": [],
            }
            engine = build_engine(settings, exchange)
            engine.tick()
            self.assertTrue(engine.strategy.position_open)
            exchange.buy.assert_called_once()
            # New composition reads the same position from disk.
            restarted = build_engine(settings, exchange)
            self.assertTrue(restarted.strategy.position_open)
            exchange.price.return_value = 106
            exchange.normalize_quantity.return_value = Decimal("1")
            exchange.sell.return_value = {
                "status": "FILLED", "executedQty": "1", "cummulativeQuoteQty": "106",
                "orderId": 2, "fills": [],
            }
            restarted.tick()
            self.assertFalse(restarted.strategy.position_open)
            self.assertEqual(len(TradeRecorder(directory).load_trades()), 2)

    def test_report_command_runs_offline_without_keys(self):
        with tempfile.TemporaryDirectory() as directory:
            output = io.StringIO()
            with patch.dict("os.environ", {"DATA_DIR": directory}, clear=True), \
                 patch("dotenv.load_dotenv"), \
                 patch("btc_trader.exchanges.binance.BinanceExchange") as exchange, \
                 contextlib.redirect_stdout(output):
                self.assertEqual(main(["report", "--date", "2026-10-01"]), 0)
                exchange.assert_not_called()
                self.assertIn("2026-10-01", output.getvalue())

    def test_disabled_notifications_do_not_make_requests(self):
        notifier = TelegramNotifier("token", "chat", enabled=False)
        with patch("btc_trader.notifications.telegram.requests.post") as post:
            notifier.notify_buy("BTCUSDT", 100, 100)
            post.assert_not_called()
