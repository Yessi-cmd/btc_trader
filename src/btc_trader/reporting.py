"""Daily gross trade statistics, separate from file storage and scheduling."""

from btc_trader.storage.trades import TradeRecorder


class DailyReporter:
    def __init__(self, recorder: TradeRecorder):
        self.recorder = recorder

    def generate(self, balance: float, date: str) -> str:
        trades = self.recorder.load_trades()
        day_trades = [trade for trade in trades if trade["time"].startswith(date)]
        profits = []
        entry = None
        for trade in trades:
            if trade["type"] == "buy":
                entry = trade
            elif trade["type"] == "sell":
                if entry and trade["time"].startswith(date):
                    profits.append((trade["price"] / entry["price"] - 1) * 100)
                entry = None
        wins = sum(value > 0 for value in profits)
        win_rate = wins / len(profits) * 100 if profits else 0
        buys = sum(trade["type"] == "buy" for trade in day_trades)
        sells = sum(trade["type"] == "sell" for trade in day_trades)
        return (
            f"========== 交易日报 {date} ==========\n"
            f"买入 {buys} 次，卖出 {sells} 次，已配对平仓 {len(profits)} 次\n"
            f"毛收益盈利次数 {wins}，毛收益胜率 {win_rate:.1f}%\n"
            f"当前可用余额 {balance:.2f} USDT\n"
            "统计未扣手续费；不代表账户净收益。\n"
        )
