"""Configuration is loaded at the application boundary, never at import time."""

import math
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping


def _boolean(value: str) -> bool:
    value = value.strip().lower()
    if value not in {"true", "false"}:
        raise ValueError("布尔配置只能使用 true 或 false")
    return value == "true"


@dataclass(frozen=True)
class Settings:
    api_key: str = field(default="", repr=False)
    api_secret: str = field(default="", repr=False)
    symbol: str = "BTCUSDT"
    trade_amount: float = 100.0
    stop_loss_percent: float = 2.0
    take_profit_percent: float = 5.0
    cooldown_minutes: int = 10
    testnet: bool = True
    enable_notification: bool = False
    tg_bot_token: str = field(default="", repr=False)
    tg_chat_id: str = field(default="", repr=False)
    data_dir: Path = Path("data/testnet")
    log_dir: Path = Path("logs")
    poll_seconds: float = 10.0

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "Settings":
        source = os.environ if env is None else env
        testnet = _boolean(source.get("BINANCE_TESTNET", "true"))
        settings = cls(
            api_key=source.get("BINANCE_API_KEY", ""),
            api_secret=source.get("BINANCE_API_SECRET", ""),
            symbol=source.get("SYMBOL", "BTCUSDT").upper(),
            trade_amount=float(source.get("TRADE_AMOUNT", "100")),
            stop_loss_percent=float(source.get("STOP_LOSS_PERCENT", "2")),
            take_profit_percent=float(source.get("TAKE_PROFIT_PERCENT", "5")),
            cooldown_minutes=int(source.get("COOLDOWN_MINUTES", "10")),
            testnet=testnet,
            enable_notification=_boolean(source.get("ENABLE_NOTIFICATION", "false")),
            tg_bot_token=source.get("TG_BOT_TOKEN", ""),
            tg_chat_id=source.get("TG_CHAT_ID", ""),
            data_dir=Path(source.get("DATA_DIR", "data/testnet" if testnet else "data")),
            log_dir=Path(source.get("LOG_DIR", "logs")),
            poll_seconds=float(source.get("POLL_SECONDS", "10")),
        )
        settings.validate()
        return settings

    def validate(self, *, require_credentials: bool = False) -> None:
        for name in ("trade_amount", "stop_loss_percent", "take_profit_percent", "poll_seconds"):
            value = getattr(self, name)
            if not math.isfinite(value) or value <= 0:
                raise ValueError(f"{name} 必须是有限正数")
        if self.stop_loss_percent >= 100 or self.cooldown_minutes < 0:
            raise ValueError("止损必须小于 100%，冷却时间不得为负数")
        if not self.symbol.endswith("USDT") or len(self.symbol) <= 4:
            raise ValueError("当前版本只支持 USDT 现货交易对")
        if require_credentials and (not self.api_key or not self.api_secret):
            raise ValueError("请配置 BINANCE_API_KEY 和 BINANCE_API_SECRET")
        if self.enable_notification and (not self.tg_bot_token or not self.tg_chat_id):
            raise ValueError("启用通知时必须配置 TG_BOT_TOKEN 和 TG_CHAT_ID")
