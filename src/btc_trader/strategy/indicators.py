"""
技术指标计算模块
"""


class TechnicalIndicators:
    """技术指标计算器"""

    @staticmethod
    def calculate_rsi(prices: list, period: int = 14) -> float:
        """
        计算RSI指标
        :param prices: 价格列表（最新的在最后）
        :param period: 周期，默认14
        :return: RSI值（0-100）
        """
        if len(prices) < period + 1:
            return 50.0  # 数据不足，返回中性值

        # 计算价格变化
        deltas = [prices[i] - prices[i-1] for i in range(1, len(prices))]

        # 分离涨跌
        gains = [d if d > 0 else 0 for d in deltas]
        losses = [-d if d < 0 else 0 for d in deltas]

        # 计算平均涨跌
        avg_gain = sum(gains[-period:]) / period
        avg_loss = sum(losses[-period:]) / period

        if avg_loss == 0:
            return 100.0

        rs = avg_gain / avg_loss
        rsi = 100 - (100 / (1 + rs))

        return rsi

    @staticmethod
    def calculate_ma(prices: list, period: int = 20) -> float:
        """
        计算移动平均线
        :param prices: 价格列表
        :param period: 周期，默认20
        :return: MA值
        """
        if len(prices) < period:
            return prices[-1] if prices else 0.0

        return sum(prices[-period:]) / period

    @staticmethod
    def is_uptrend(current_price: float, ma: float) -> bool:
        """
        判断是否处于上升趋势
        :param current_price: 当前价格
        :param ma: 移动平均线值
        :return: True表示上升趋势
        """
        return current_price > ma

    @staticmethod
    def detect_4h_trend(prices_4h: list) -> str:
        """
        通过4小时K线判断大趋势方向
        使用 MA20 斜率 + 价格相对位置综合判断

        :param prices_4h: 4小时K线收盘价列表（最新在最后）
        :return: 'up' | 'down' | 'neutral'
        """
        if len(prices_4h) < 20:
            return 'neutral'  # 数据不足，不做判断

        ma20 = sum(prices_4h[-20:]) / 20
        ma10 = sum(prices_4h[-10:]) / 10
        current = prices_4h[-1]

        # MA10 > MA20 且价格在 MA20 上方 → 上升
        # MA10 < MA20 且价格在 MA20 下方 → 下降
        # 其他 → 震荡
        if ma10 > ma20 and current > ma20:
            return 'up'
        elif ma10 < ma20 and current < ma20:
            return 'down'
        else:
            return 'neutral'

    @staticmethod
    def calculate_volume_ratio(volumes: list, period: int = 20) -> float:
        """
        计算当前成交量相对于均量的倍数
        :param volumes: 成交量列表（最新在最后）
        :param period: 均量周期
        :return: 倍数（> 1 表示放量，< 1 表示缩量）
        """
        if len(volumes) < period + 1:
            return 1.0  # 数据不足，返回中性

        avg_volume = sum(volumes[-(period + 1):-1]) / period  # 不含最新一根
        current_volume = volumes[-1]

        if avg_volume == 0:
            return 1.0

        return current_volume / avg_volume
