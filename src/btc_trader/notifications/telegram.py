"""
Telegram 通知模块
"""
import logging
import requests


class TelegramNotifier:
    """Telegram 消息推送"""

    API_URL = "https://api.telegram.org/bot{token}/sendMessage"

    def __init__(self, bot_token: str, chat_id: str, *, enabled: bool = False):
        self.bot_token = bot_token
        self.chat_id = chat_id
        self.enabled = enabled and bool(bot_token and chat_id)
        self.logger = logging.getLogger("btc_trader.notifications")

        if self.enabled:
            self.logger.info("Telegram 通知已启用")
        else:
            self.logger.info("Telegram 通知未配置，跳过")

    def send(self, message: str):
        """发送消息到 Telegram"""
        if not self.enabled:
            return

        try:
            url = self.API_URL.format(token=self.bot_token)
            payload = {
                'chat_id': self.chat_id,
                'text': message,
                'parse_mode': 'Markdown'
            }
            resp = requests.post(url, json=payload, timeout=10)
            if resp.status_code != 200:
                self.logger.warning(f"Telegram 发送失败: HTTP {resp.status_code}")
        except Exception as e:
            # 通知失败不应影响交易逻辑
            self.logger.warning(f"Telegram 发送异常: {e}")

    def notify_buy(self, symbol: str, price: float, amount: float):
        """买入通知"""
        msg = (
            f"🟢 *买入信号*\n"
            f"交易对: `{symbol}`\n"
            f"价格: `${price:,.2f}`\n"
            f"金额: `{amount:.2f} USDT`"
        )
        self.send(msg)

    def notify_sell(self, symbol: str, price: float, reason: str, profit: float):
        """卖出通知"""
        emoji = "🔴" if profit < 0 else "🟢"
        msg = (
            f"{emoji} *卖出信号*\n"
            f"交易对: `{symbol}`\n"
            f"价格: `${price:,.2f}`\n"
            f"原因: {reason}\n"
            f"收益: `{profit:+.2f}%`"
        )
        self.send(msg)

    def notify_error(self, message: str):
        """错误通知（连续失败时发送）"""
        msg = f"⚠️ *交易机器人告警*\n{message}"
        self.send(msg)

    def notify_daily_report(self, report: str):
        """推送每日报告"""
        self.send(f"📊 *每日报告*\n```\n{report}\n```")
