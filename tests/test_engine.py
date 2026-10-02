import unittest
from unittest.mock import Mock

from btc_trader.config import Settings
from btc_trader.runtime.engine import TradingEngine
from btc_trader.runtime.execution import TradingHalted
from btc_trader.strategy.trend import TrendStrategy


class EngineTests(unittest.TestCase):
    def setUp(self):
        self.exchange = Mock()
        self.exchange.price.return_value = 100
        self.exchange.balance.return_value = 1000
        self.executor = Mock()
        self.executor.strategy = TrendStrategy(2, 5)
        self.engine = TradingEngine(Settings(), self.exchange, self.executor, Mock())

    def test_stale_history_failure_blocks_buy(self):
        self.exchange.candles.side_effect = TimeoutError()
        with self.assertRaises(TimeoutError):
            self.engine.tick()
        self.executor.buy.assert_not_called()

    def test_stop_loss_does_not_depend_on_history_endpoint(self):
        self.executor.strategy.position_open = True
        self.executor.strategy.entry_price = 110
        self.exchange.candles.side_effect = TimeoutError()
        self.engine.tick()
        self.executor.sell.assert_called_once()
        self.exchange.candles.assert_not_called()

    def test_critical_failure_exits_loop_without_retry(self):
        self.engine.tick = Mock(side_effect=TradingHalted("unresolved"))
        with self.assertLogs("btc_trader.engine", level="ERROR"):
            with self.assertRaises(TradingHalted):
                self.engine.run()
        self.assertEqual(self.engine.tick.call_count, 1)

    def test_stop_event_exits_without_network(self):
        self.engine.stop()
        self.engine.run()
        self.exchange.price.assert_not_called()
