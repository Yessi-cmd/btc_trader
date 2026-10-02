"""Persistence of bot-owned positions, order intents and legacy trade records."""

from datetime import datetime
from pathlib import Path

from .json_store import read_json, write_json


class TradeRecorder:
    def __init__(self, data_dir: Path | str = "data"):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.position_file = self.data_dir / "position.json"
        self.pending_file = self.data_dir / "pending_order.json"

    def load_position(self) -> dict:
        return read_json(self.position_file, {})

    def save_position(self, entry_price: float, quantity: float) -> None:
        write_json(self.position_file, {
            "entry_price": entry_price, "quantity": quantity,
            "entry_time": datetime.now().isoformat(timespec="seconds"),
        })

    def clear_position(self) -> None:
        self.position_file.unlink(missing_ok=True)

    def load_pending(self) -> dict:
        return read_json(self.pending_file, {})

    def save_pending(self, order: dict) -> None:
        write_json(self.pending_file, order)

    def clear_pending(self) -> None:
        self.pending_file.unlink(missing_ok=True)

    def load_trades(self) -> list[dict]:
        trades = []
        for path in sorted(self.data_dir.glob("trades_*.json")):
            if path.stem.removeprefix("trades_").isdigit():
                trades.extend(read_json(path, []))
        return sorted(trades, key=lambda trade: trade["time"])

    def record_trade(self, trade_type: str, price: float, amount: float,
                     reason: str = "", **details) -> None:
        now = datetime.now()
        path = self.data_dir / f"trades_{now:%Y%m}.json"
        trades = read_json(path, [])
        trades.append({
            "time": now.strftime("%Y-%m-%d %H:%M:%S"),
            "type": trade_type, "price": price, "amount": amount,
            "reason": reason, **details,
        })
        write_json(path, trades)

    def migrate_old_trades(self) -> None:
        old_path = self.data_dir / "trades.json"
        if not old_path.exists():
            return
        monthly = {}
        for trade in read_json(old_path, []):
            month = trade["time"][:7].replace("-", "")
            if len(month) != 6 or not month.isdigit():
                raise ValueError("旧交易记录日期无效")
            monthly.setdefault(month, []).append(trade)
        for month, trades in monthly.items():
            path = self.data_dir / f"trades_{month}.json"
            existing = read_json(path, [])
            for trade in trades:
                if trade not in existing:
                    existing.append(trade)
            write_json(path, existing)
        old_path.replace(self.data_dir / "trades_old_backup.json")
