import time
from typing import Optional
from .indicators import TechnicalIndicators


class TrendStrategy:
    """趋势跟踪策略（多时间周期 + RSI + 追踪止损）"""

    def __init__(self, stop_loss_percent: float, take_profit_percent: float,
                 cooldown_minutes: int = 10):
        self.stop_loss_percent = stop_loss_percent
        self.take_profit_percent = take_profit_percent
        self.cooldown_seconds = cooldown_minutes * 60

        self.entry_price: Optional[float] = None
        self.position_open = False
        self.highest_since_entry: Optional[float] = None  # 持仓期间最高价（追踪止损用）
        self.last_sell_time: Optional[float] = None  # 上次卖出时间（冷却用）

    def _is_in_cooldown(self) -> bool:
        """检查是否在冷却期内"""
        if self.last_sell_time is None:
            return False
        elapsed = time.time() - self.last_sell_time
        return elapsed < self.cooldown_seconds

    def should_buy(self, current_price: float, last_price: float,
                   price_history_15m: list, trend_4h: str = 'neutral',
                   volume_ratio: float = 1.0) -> tuple[bool, str]:
        """
        分层判断是否应该买入

        第一层：4H 趋势过滤（否决权）
          - down → 禁止买入
          - up / neutral → 放行

        第二层：15 分钟 RSI + MA 核心信号
          - RSI < 30（极度超卖）→ 买入
          - RSI < 40 + 15min上升趋势 → 买入

        第三层：成交量（仅作日志参考，不阻止）

        :return: (是否买入, 原因描述)
        """
        if self.position_open:
            return False, ""

        # 冷却期内不买入
        if self._is_in_cooldown():
            return False, ""

        # 如果价格历史数据不足，暂不买入
        if len(price_history_15m) < 20:
            return False, ""

        # ===== 第一层：4H 大趋势过滤 =====
        if trend_4h == 'down':
            return False, ""

        # ===== 第二层：15 分钟技术指标核心逻辑 =====
        rsi = TechnicalIndicators.calculate_rsi(price_history_15m)
        ma20 = TechnicalIndicators.calculate_ma(price_history_15m, 20)
        is_uptrend = TechnicalIndicators.is_uptrend(current_price, ma20)

        is_extreme_oversold = rsi < 30
        is_oversold_with_trend = rsi < 40 and is_uptrend

        if not (is_extreme_oversold or is_oversold_with_trend):
            return False, ""

        # ===== 第三层：成交量标记（不阻止买入）=====
        vol_tag = "📈放量" if volume_ratio >= 1.5 else "📉缩量" if volume_ratio < 0.7 else "➡️正常量"
        trend_tag = "4H↑" if trend_4h == 'up' else "4H→"

        if is_extreme_oversold:
            reason = f"RSI极度超卖({rsi:.1f}) | {trend_tag} | {vol_tag}({volume_ratio:.1f}x)"
        else:
            reason = f"RSI超卖({rsi:.1f})+上升趋势 | {trend_tag} | {vol_tag}({volume_ratio:.1f}x)"

        return True, reason

    def update_highest_price(self, current_price: float):
        """更新持仓期间最高价（用于追踪止损）"""
        if self.position_open:
            if self.highest_since_entry is None or current_price > self.highest_since_entry:
                self.highest_since_entry = current_price

    def should_sell(self, current_price: float) -> tuple[bool, str]:
        """
        判断是否应该卖出，返回(是否卖出, 原因)

        卖出逻辑:
        1. 止盈: 收益 >= take_profit_percent
        2. 固定止损: 亏损 >= stop_loss_percent
        3. 追踪止损: 从最高点回落超过 50% 的止盈目标
        """
        if not self.position_open or self.entry_price is None:
            return False, ""

        profit_percent = ((current_price - self.entry_price) / self.entry_price) * 100

        # 止盈
        if profit_percent >= self.take_profit_percent:
            return True, f"止盈 (盈利{profit_percent:.2f}%)"

        # 固定止损
        if profit_percent <= -self.stop_loss_percent:
            return True, f"止损 (亏损{profit_percent:.2f}%)"

        # 追踪止损：已经盈利超过1%后，从最高点回落超过止盈目标的50%则卖出
        if self.highest_since_entry is not None and self.entry_price > 0:
            max_profit = ((self.highest_since_entry - self.entry_price) / self.entry_price) * 100
            trailing_threshold = self.take_profit_percent * 0.5  # 回落阈值 = 止盈目标的50%

            if max_profit >= 1.0:  # 至少盈利1%才启动追踪止损
                drawdown_from_high = ((self.highest_since_entry - current_price) / self.highest_since_entry) * 100
                if drawdown_from_high >= trailing_threshold:
                    return True, f"追踪止损 (最高盈利{max_profit:.2f}%, 当前{profit_percent:.2f}%, 回落{drawdown_from_high:.2f}%)"

        return False, ""
