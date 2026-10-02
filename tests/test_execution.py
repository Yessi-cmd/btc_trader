import tempfile
import unittest
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock

from btc_trader.config import Settings
from btc_trader.runtime.execution import TradeExecutor, TradingHalted
from btc_trader.storage.trades import TradeRecorder
from btc_trader.strategy.trend import TrendStrategy


def fill(quantity="1", amount="100", status="FILLED"):
    return {"status": status, "executedQty": quantity,
            "cummulativeQuoteQty": amount, "orderId": 42, "fills": []}


class ExecutionTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.settings = Settings(data_dir=Path(self.temporary.name))
        self.exchange = Mock()
        self.exchange.balance.return_value = 10
        self.exchange.normalize_quantity.side_effect = lambda quantity: quantity
        self.recorder = TradeRecorder(self.settings.data_dir)
        self.strategy = TrendStrategy(2, 5)
        self.executor = TradeExecutor(self.settings, self.exchange, self.strategy,
                                      self.recorder, Mock())

    def test_buy_uses_actual_fill_price_and_net_quantity(self):
        order = fill("1", "102")
        order["fills"] = [{"commissionAsset": "BTC", "commission": "0.001"}]
        self.exchange.buy.return_value = order
        self.executor.buy()
        position = self.recorder.load_position()
        self.assertEqual(position["entry_price"], 102)
        self.assertEqual(position["quantity"], 0.999)
        self.assertFalse(self.recorder.load_pending())
        self.assertEqual(self.exchange.buy.call_args.args[0], 100)

    def test_sell_only_bot_owned_quantity(self):
        self.recorder.save_position(100, 0.001)
        self.exchange.balance.return_value = 0.101
        self.executor.restore()
        self.exchange.sell.return_value = fill("0.001", "0.103")
        self.executor.sell("test")
        self.assertEqual(self.exchange.sell.call_args.args[0], Decimal("0.001"))
        self.assertFalse(self.strategy.position_open)

    def test_balance_failure_does_not_delete_position(self):
        self.recorder.save_position(100, 1)
        self.exchange.balance.side_effect = TimeoutError()
        with self.assertRaises(TimeoutError):
            self.executor.restore()
        self.assertEqual(self.recorder.load_position()["quantity"], 1)

    def test_account_assets_without_record_are_not_adopted(self):
        self.executor.restore()
        self.assertFalse(self.strategy.position_open)
        self.exchange.balance.assert_not_called()

    def test_insufficient_balance_preserves_record_and_halts(self):
        self.recorder.save_position(100, 1)
        self.exchange.balance.return_value = 0.5
        with self.assertRaises(TradingHalted):
            self.executor.restore()
        self.assertTrue(self.recorder.load_position())

    def test_timeout_blocks_retry_and_restart(self):
        self.exchange.buy.side_effect = TimeoutError()
        with self.assertRaises(TradingHalted):
            self.executor.buy()
        self.assertTrue(self.recorder.load_pending())
        with self.assertRaises(TradingHalted):
            self.executor.buy()
        with self.assertRaises(TradingHalted):
            self.executor.restore()
        self.assertEqual(self.exchange.buy.call_count, 1)

    def test_partial_fill_is_not_treated_as_success(self):
        self.exchange.buy.return_value = fill(status="PARTIALLY_FILLED")
        with self.assertRaises(TradingHalted):
            self.executor.buy()
        self.assertTrue(self.recorder.load_pending())
        self.assertFalse(self.strategy.position_open)

    def test_post_fill_storage_failure_keeps_pending_order(self):
        self.exchange.buy.return_value = fill()
        self.recorder.record_trade = Mock(side_effect=OSError("disk full"))
        with self.assertRaises(TradingHalted):
            self.executor.buy()
        self.assertTrue(self.recorder.load_pending())
        with self.assertRaises(TradingHalted):
            self.executor.restore()

    def test_sell_timeout_preserves_position(self):
        self.recorder.save_position(100, 1)
        self.executor.restore()
        self.exchange.sell.side_effect = TimeoutError()
        with self.assertRaises(TradingHalted):
            self.executor.sell("test")
        self.assertTrue(self.recorder.load_position())
        self.assertTrue(self.recorder.load_pending())
