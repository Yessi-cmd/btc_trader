import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from btc_trader.reporting import DailyReporter
from btc_trader.runtime.lock import instance_lock
from btc_trader.storage.json_store import write_json
from btc_trader.storage.trades import TradeRecorder


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.path = Path(self.temporary.name)
        self.recorder = TradeRecorder(self.path)

    def test_corrupt_position_fails_loudly(self):
        self.recorder.position_file.write_text("{", encoding="utf-8")
        with self.assertRaises(json.JSONDecodeError):
            self.recorder.load_position()

    def test_atomic_replace_failure_preserves_previous_file(self):
        self.recorder.save_position(100, 1)
        with patch("btc_trader.storage.json_store.os.replace", side_effect=OSError()):
            with self.assertRaises(OSError):
                self.recorder.save_position(200, 2)
        self.assertEqual(self.recorder.load_position()["entry_price"], 100)
        self.assertFalse(list(self.path.glob("*.tmp")))

    def test_legacy_migration_is_repeatable(self):
        trade = {"time": "2026-09-30 23:59:00", "type": "buy", "price": 100, "amount": 100}
        write_json(self.path / "trades.json", [trade])
        self.recorder.migrate_old_trades()
        write_json(self.path / "trades.json", [trade])
        self.recorder.migrate_old_trades()
        self.assertEqual(self.recorder.load_trades(), [trade])

    def test_cross_month_trade_is_paired_on_sell_date(self):
        write_json(self.path / "trades_202609.json", [
            {"time": "2026-09-30 23:59:00", "type": "buy", "price": 100, "amount": 100},
        ])
        write_json(self.path / "trades_202610.json", [
            {"time": "2026-10-01 00:01:00", "type": "sell", "price": 110, "amount": 110},
        ])
        report = DailyReporter(self.recorder).generate(110, "2026-10-01")
        self.assertIn("盈利次数 1", report)
        self.assertIn("未扣手续费", report)

    def test_process_lock_prevents_second_instance_and_releases(self):
        with instance_lock(self.path):
            with self.assertRaises(RuntimeError):
                with instance_lock(self.path):
                    pass
        with instance_lock(self.path):
            pass
