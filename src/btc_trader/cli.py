"""Explicit run / check / report commands; importing the package never trades."""

import argparse
import signal
import sys
from datetime import datetime, timedelta
from pathlib import Path

from btc_trader.config import Settings
from btc_trader.reporting import DailyReporter
from btc_trader.storage.trades import TradeRecorder


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(prog="btc-trader", description="BTC 现货交易机器人")
    result.add_argument("--env-file", type=Path, default=Path(".env"), help="配置文件路径")
    commands = result.add_subparsers(dest="command", required=True)
    commands.add_parser("run", help="启动交易循环（默认测试网）")
    commands.add_parser("check", help="只读检查 API 和账户连接")
    report = commands.add_parser("report", help="读取本地记录生成日报，不连接交易所")
    report.add_argument("--date", default=(datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d"))
    report.add_argument("--balance", type=float, default=0, help="手动提供当前可用 USDT 余额")
    return result


def main(argv: list[str] | None = None) -> int:
    arguments = parser().parse_args(argv)
    exchange = None
    try:
        from dotenv import load_dotenv

        load_dotenv(arguments.env_file)
        settings = Settings.from_env()
        if arguments.command == "report":
            datetime.strptime(arguments.date, "%Y-%m-%d")
            print(DailyReporter(TradeRecorder(settings.data_dir)).generate(arguments.balance, arguments.date))
            return 0
        settings.validate(require_credentials=True)
        from btc_trader.exchanges.binance import BinanceExchange

        if arguments.command == "check":
            exchange = BinanceExchange(settings)
            print(f"环境: {'testnet' if settings.testnet else 'live'} | 交易对: {settings.symbol}")
            print(f"价格: {exchange.price():.2f} USDT")
            print(f"可用 USDT: {exchange.balance('USDT'):.2f}")
            print(f"可用 {settings.symbol[:-4]}: {exchange.balance(settings.symbol[:-4]):.8f}")
            return 0
        from btc_trader.app import build_engine
        from btc_trader.runtime.lock import instance_lock
        from btc_trader.runtime.logging import configure_logging

        with instance_lock(settings.data_dir):
            logger = configure_logging(settings.log_dir)
            exchange = BinanceExchange(settings)
            engine = build_engine(settings, exchange)
            previous = {}
            for name in (signal.SIGINT, signal.SIGTERM):
                previous[name] = signal.signal(name, lambda signum, frame: engine.stop())
            try:
                engine.run()
            finally:
                for name, handler in previous.items():
                    signal.signal(name, handler)
            logger.info("交易机器人已停止")
        return 0
    except KeyboardInterrupt:
        return 130
    except Exception as error:
        print(f"错误: {error}", file=sys.stderr)
        return 1
    finally:
        if exchange is not None:
            exchange.close()
