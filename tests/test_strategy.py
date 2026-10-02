import time
import unittest

from btc_trader.strategy.indicators import TechnicalIndicators
from btc_trader.strategy.trend import TrendStrategy


class StrategyTests(unittest.TestCase):
    def setUp(self):
        self.strategy = TrendStrategy(2, 5, 10)
        self.falling = list(range(120, 100, -1))

    def test_oversold_buy_requires_history_and_non_down_4h(self):
        self.assertTrue(self.strategy.should_buy(100, 101, self.falling, "up")[0])
        self.assertFalse(self.strategy.should_buy(100, 101, self.falling, "down")[0])
        self.assertFalse(self.strategy.should_buy(100, 101, self.falling[:10], "up")[0])

    def test_cooldown_blocks_reentry(self):
        self.strategy.last_sell_time = time.time()
        self.assertFalse(self.strategy.should_buy(100, 101, self.falling, "up")[0])

    def test_fixed_stop_and_trailing_stop(self):
        self.strategy.position_open = True
        self.strategy.entry_price = 100
        self.assertTrue(self.strategy.should_sell(98)[0])
        self.assertTrue(self.strategy.should_sell(105)[0])
        self.strategy.update_highest_price(104)
        should_sell, reason = self.strategy.should_sell(101)
        self.assertTrue(should_sell)
        self.assertIn("追踪止损", reason)

    def test_indicator_baselines(self):
        self.assertEqual(TechnicalIndicators.calculate_rsi(self.falling), 0)
        self.assertEqual(TechnicalIndicators.calculate_ma([1, 2, 3], 3), 2)
        self.assertEqual(TechnicalIndicators.detect_4h_trend(list(range(50))), "up")
