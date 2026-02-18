"""
交易记录和报告模块
"""
import json
import os
from datetime import datetime, timedelta
from typing import List, Dict


class TradeRecorder:
    """交易记录器（按月存储交易记录）"""

    def __init__(self, data_dir='data'):
        self.data_dir = data_dir
        if not os.path.exists(data_dir):
            os.makedirs(data_dir)

        self.position_file = os.path.join(data_dir, 'position.json')  # 持仓状态文件

    def _get_trades_file(self, date: datetime = None) -> str:
        """获取指定月份的交易记录文件路径"""
        if date is None:
            date = datetime.now()
        filename = f"trades_{date.strftime('%Y%m')}.json"
        return os.path.join(self.data_dir, filename)

    def _load_trades(self, date: datetime = None) -> List[Dict]:
        """加载指定月份的交易记录"""
        trades_file = self._get_trades_file(date)
        if os.path.exists(trades_file):
            try:
                with open(trades_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError) as e:
                return []
        return []

    def _save_trades(self, trades: List[Dict], date: datetime = None):
        """保存交易记录到指定月份的文件"""
        trades_file = self._get_trades_file(date)
        with open(trades_file, 'w', encoding='utf-8') as f:
            json.dump(trades, f, ensure_ascii=False, indent=2)

    def save_position(self, entry_price: float, quantity: float):
        """保存持仓信息"""
        position = {
            'entry_price': entry_price,
            'quantity': quantity,
            'entry_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        }
        with open(self.position_file, 'w', encoding='utf-8') as f:
            json.dump(position, f, ensure_ascii=False, indent=2)

    def load_position(self) -> dict:
        """加载持仓信息"""
        if os.path.exists(self.position_file):
            try:
                with open(self.position_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError):
                return {}
        return {}

    def clear_position(self):
        """清除持仓信息"""
        if os.path.exists(self.position_file):
            os.remove(self.position_file)

    def record_trade(self, trade_type: str, price: float, amount: float, reason: str = ""):
        """
        记录交易
        :param trade_type: 'buy' 或 'sell'
        :param price: 交易价格
        :param amount: 交易金额
        :param reason: 交易原因
        """
        trade = {
            'time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'type': trade_type,
            'price': price,
            'amount': amount,
            'reason': reason
        }
        trades = self._load_trades()
        trades.append(trade)
        self._save_trades(trades)

    def generate_daily_report(self, current_balance: float, report_date: str = None) -> str:
        """
        生成每日报告
        :param current_balance: 当前余额
        :param report_date: 报告日期，格式 'YYYY-MM-DD'，默认为昨天
        :return: 报告文本
        """
        if report_date is None:
            # 默认生成昨天的报告
            yesterday = datetime.now() - timedelta(days=1)
            report_date = yesterday.strftime('%Y-%m-%d')

        # 加载对应月份的交易记录
        report_dt = datetime.strptime(report_date, '%Y-%m-%d')
        trades = self._load_trades(report_dt)
        day_trades = [t for t in trades if t['time'].startswith(report_date)]

        if not day_trades:
            return f"========== 交易日报 {report_date} ==========\n今日无交易\n" + "=" * 40

        # 统计买卖次数
        buy_count = len([t for t in day_trades if t['type'] == 'buy'])
        sell_count = len([t for t in day_trades if t['type'] == 'sell'])

        # 计算盈亏（配对买卖）
        profit_count = 0
        loss_count = 0
        total_profit = 0.0

        for i in range(len(day_trades) - 1):
            if day_trades[i]['type'] == 'buy' and day_trades[i+1]['type'] == 'sell':
                buy_price = day_trades[i]['price']
                sell_price = day_trades[i+1]['price']
                profit = (sell_price - buy_price) / buy_price * 100

                if profit > 0:
                    profit_count += 1
                else:
                    loss_count += 1

                total_profit += profit

        win_rate = (profit_count / (profit_count + loss_count) * 100) if (profit_count + loss_count) > 0 else 0

        report = f"""
========== 交易日报 {report_date} ==========
总交易次数：{buy_count + sell_count}次 (买入{buy_count}次, 卖出{sell_count}次)
盈利次数：{profit_count}次
亏损次数：{loss_count}次
胜率：{win_rate:.1f}%
总盈亏：{total_profit:+.2f}%
当前余额：{current_balance:.2f} USDT
========================================
"""
        return report

    def migrate_old_trades(self):
        """迁移旧的 trades.json 到按月文件（一次性操作）"""
        old_file = os.path.join(self.data_dir, 'trades.json')
        if not os.path.exists(old_file):
            return

        try:
            with open(old_file, 'r', encoding='utf-8') as f:
                old_trades = json.load(f)
        except (json.JSONDecodeError, IOError):
            return

        if not old_trades:
            return

        # 按月份分组
        monthly: Dict[str, List[Dict]] = {}
        for trade in old_trades:
            month_key = trade['time'][:7].replace('-', '')  # '2026-02' -> '202602'
            if month_key not in monthly:
                monthly[month_key] = []
            monthly[month_key].append(trade)

        # 写入各月文件
        for month_key, trades in monthly.items():
            filepath = os.path.join(self.data_dir, f'trades_{month_key}.json')
            # 如果目标文件已存在，合并
            existing = []
            if os.path.exists(filepath):
                try:
                    with open(filepath, 'r', encoding='utf-8') as f:
                        existing = json.load(f)
                except (json.JSONDecodeError, IOError):
                    pass
            existing.extend(trades)
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(existing, f, ensure_ascii=False, indent=2)

        # 重命名旧文件（保留备份）
        backup_file = os.path.join(self.data_dir, 'trades_old_backup.json')
        os.rename(old_file, backup_file)
