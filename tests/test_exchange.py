import unittest
from decimal import Decimal
from unittest.mock import Mock, patch

from btc_trader.config import Settings
from btc_trader.exchanges.binance import BinanceExchange


class ExchangeTests(unittest.TestCase):
    def setUp(self):
        self.client = Mock()
        self.client.get_symbol_info.return_value = {
            "status": "TRADING", "filters": [
                {"filterType": "LOT_SIZE", "stepSize": "0.005", "minQty": "0.005", "maxQty": "100"},
                {"filterType": "MARKET_LOT_SIZE", "stepSize": "0.010", "minQty": "0.010", "maxQty": "50"},
            ],
        }
        self.exchange = BinanceExchange(Settings(), client=self.client)

    def test_non_power_of_ten_and_market_quantity_steps(self):
        self.assertEqual(self.exchange.normalize_quantity(Decimal("0.019")), Decimal("0.010"))
        with self.assertRaises(ValueError):
            self.exchange.normalize_quantity(Decimal("0.001"))

    def test_only_closed_candles_are_used(self):
        self.client.get_klines.return_value = [
            [0, 0, 0, 0, "100", "10", 999],
            [0, 0, 0, 0, "200", "20", 2000],
        ]
        with patch("btc_trader.exchanges.binance.time.time", return_value=1):
            self.assertEqual(self.exchange.candles("15m", 100), ([100.0], [10.0]))

    def test_balance_error_propagates(self):
        self.client.get_asset_balance.side_effect = TimeoutError()
        with self.assertRaises(TimeoutError):
            self.exchange.balance("BTC")

    def test_real_sdk_constructor_receives_explicit_testnet(self):
        with patch("binance.client.Client", return_value=self.client) as constructor:
            BinanceExchange(Settings(api_key="key", api_secret="token"))
            constructor.assert_called_once_with("key", "token", testnet=True)
