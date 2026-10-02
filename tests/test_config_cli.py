import contextlib
import io
import unittest
from unittest.mock import patch

from btc_trader.cli import main
from btc_trader.config import Settings


class ConfigCliTests(unittest.TestCase):
    def test_environment_is_loaded_explicitly(self):
        with patch.dict("os.environ", {"TRADE_AMOUNT": "250"}):
            self.assertEqual(Settings.from_env().trade_amount, 250)
        self.assertEqual(Settings.from_env({}).trade_amount, 100)

    def test_default_testnet_and_separate_state(self):
        self.assertTrue(Settings.from_env({}).testnet)
        self.assertEqual(str(Settings.from_env({}).data_dir).replace("\\", "/"), "data/testnet")
        self.assertEqual(str(Settings.from_env({"BINANCE_TESTNET": "false"}).data_dir), "data")

    def test_invalid_values_rejected(self):
        for env in ({"TRADE_AMOUNT": "nan"}, {"STOP_LOSS_PERCENT": "-1"},
                    {"BINANCE_TESTNET": "yes"}, {"COOLDOWN_MINUTES": "-1"},
                    {"SYMBOL": "ETHBTC"}):
            with self.subTest(env=env), self.assertRaises(ValueError):
                Settings.from_env(env)

    def test_keys_hidden_in_settings_repr(self):
        self.assertNotIn("secret", repr(Settings(api_key="secret", api_secret="secret")))

    def test_missing_keys_fails_before_exchange_creation(self):
        with patch.dict("os.environ", {}, clear=True), patch("dotenv.load_dotenv"), \
             patch("btc_trader.exchanges.binance.BinanceExchange") as exchange:
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(main(["check"]), 1)
            exchange.assert_not_called()
