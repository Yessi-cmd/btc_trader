import os
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()

class Config:
    """交易配置类"""

    # API配置
    API_KEY = os.getenv('BINANCE_API_KEY', '')
    API_SECRET = os.getenv('BINANCE_API_SECRET', '')

    # 交易配置
    SYMBOL = os.getenv('SYMBOL', 'BTCUSDT')
    TRADE_AMOUNT = float(os.getenv('TRADE_AMOUNT', '100'))
    STOP_LOSS_PERCENT = float(os.getenv('STOP_LOSS_PERCENT', '2.0'))
    TAKE_PROFIT_PERCENT = float(os.getenv('TAKE_PROFIT_PERCENT', '5.0'))  # 从3%提高到5%，改善风险回报比
    COOLDOWN_MINUTES = int(os.getenv('COOLDOWN_MINUTES', '10'))  # 卖出后冷却时间（分钟）

    # 通知配置
    ENABLE_NOTIFICATION = os.getenv('ENABLE_NOTIFICATION', 'false').lower() == 'true'
    TG_BOT_TOKEN = os.getenv('TG_BOT_TOKEN', '')
    TG_CHAT_ID = os.getenv('TG_CHAT_ID', '')

    @classmethod
    def validate(cls):
        """验证配置是否完整"""
        if not cls.API_KEY or not cls.API_SECRET:
            raise ValueError("请在.env文件中配置API_KEY和API_SECRET")
        return True
