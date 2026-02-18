from binance.client import Client
from binance.exceptions import BinanceAPIException
import time
import math
from datetime import datetime, timedelta
from config import Config
from logger import TradeLogger
from strategy import TrendStrategy
from indicators import TechnicalIndicators
from report import TradeRecorder
from notifier import TelegramNotifier

class BinanceTrader:
    """币安交易机器人"""

    def __init__(self):
        # 验证配置
        Config.validate()

        # 初始化客户端
        self.client = Client(Config.API_KEY, Config.API_SECRET)
        self.logger = TradeLogger()
        self.recorder = TradeRecorder()  # 交易记录器
        self.strategy = TrendStrategy(
            Config.STOP_LOSS_PERCENT,
            Config.TAKE_PROFIT_PERCENT,
            Config.COOLDOWN_MINUTES
        )

        self.symbol = Config.SYMBOL
        self.trade_amount = Config.TRADE_AMOUNT
        self.last_price = None
        self.price_history = []    # 15分钟K线收盘价
        self.price_history_4h = [] # 4小时K线收盘价(4H趋势判断用）
        self.volume_history = []   # 15分钟K线成交量
        self.qty_precision = 5     # 默认精度，启动时从交易所获取

        # 初始化 Telegram 通知
        self.notifier = TelegramNotifier(Config.TG_BOT_TOKEN, Config.TG_CHAT_ID)

        # 获取交易对精度
        self._load_symbol_precision()

        # 启动时获取历史K线数据
        self._load_historical_prices()
        self._load_4h_prices()

        # 迁移旧的 trades.json（仅首次执行）
        self.recorder.migrate_old_trades()

        # 启动时检测持仓状态
        self._check_existing_position()

        self.logger.info(f"交易机器人初始化完成 - 交易对: {self.symbol}, 数量精度: {self.qty_precision}位")

    def _check_existing_position(self):
        """启动时检测是否有持仓"""
        try:
            asset = self.symbol.replace('USDT', '')
            btc_balance = self.get_balance(asset)

            # 先尝试从文件加载持仓信息
            position = self.recorder.load_position()

            if position:
                # 验证文件中的持仓信息与实际余额是否一致
                if btc_balance > 0.00001:
                    # 文件和实际余额都有持仓，恢复状态
                    self.logger.info(f"从文件恢复持仓信息 - 买入价格: ${position['entry_price']:.2f}, 余额: {btc_balance:.5f} BTC")
                    self.strategy.position_open = True
                    self.strategy.entry_price = position['entry_price']
                else:
                    # 文件说有持仓，但实际余额为0，清除文件
                    self.logger.warning("持仓文件存在但账户无BTC余额，清除持仓文件")
                    self.recorder.clear_position()
                    self.strategy.position_open = False
                    self.strategy.entry_price = None
                return

            # 如果文件没有，检测账户余额
            if btc_balance > 0.00001:
                # 有BTC但没有持仓记录
                self.logger.warning(f"检测到账户有{btc_balance:.5f} BTC持仓，但无买入价格记录")
                self.logger.warning("将标记为持仓状态，但无法计算收益")
                self.strategy.position_open = True
                self.strategy.entry_price = None

        except Exception as e:
            self.logger.error(f"检测持仓状态失败: {e}")

    def _load_historical_prices(self):
        """启动时获取历史价格数据（15分钟K线）"""
        try:
            # 获取最近100根15分钟K线，降低RSI噪声
            klines = self.client.get_klines(
                symbol=self.symbol,
                interval=self.client.KLINE_INTERVAL_15MINUTE,
                limit=100
            )

            # 提取收盘价和成交量
            for kline in klines:
                close_price = float(kline[4])  # 收盘价在索引4
                volume = float(kline[5])       # 成交量在索引5
                self.price_history.append(close_price)
                self.volume_history.append(volume)

            self.logger.info(f"已加载{len(self.price_history)}个历史价格数据点（15分钟K线），含成交量数据")

        except Exception as e:
            self.logger.error(f"获取历史数据失败: {e}")
            self.logger.info("将在运行中逐步积累价格数据")

    def _load_4h_prices(self):
        """加载4小时K线数据（用于大趋势判断）"""
        try:
            klines = self.client.get_klines(
                symbol=self.symbol,
                interval=self.client.KLINE_INTERVAL_4HOUR,
                limit=50
            )
            self.price_history_4h = [float(k[4]) for k in klines]
            self.logger.info(f"已加载{len(self.price_history_4h)}个4H K线数据点")
        except Exception as e:
            self.logger.error(f"获取4H K线失败: {e}")

    def _load_symbol_precision(self):
        """从交易所获取交易对的数量精度（Fix #3: 替代硬编码）"""
        try:
            info = self.client.get_symbol_info(self.symbol)
            if info:
                for f in info['filters']:
                    if f['filterType'] == 'LOT_SIZE':
                        step_size = float(f['stepSize'])
                        if step_size > 0:
                            self.qty_precision = max(0, int(round(-math.log10(step_size))))
                        break
            self.logger.info(f"交易对 {self.symbol} 数量精度: {self.qty_precision} 位小数")
        except Exception as e:
            self.logger.warning(f"获取交易对精度失败，使用默认值 {self.qty_precision}: {e}")

    def get_current_price(self) -> float:
        """获取当前价格"""
        try:
            ticker = self.client.get_symbol_ticker(symbol=self.symbol)
            return float(ticker['price'])
        except Exception as e:
            self.logger.error(f"获取价格失败: {e}")
            return 0.0

    def get_balance(self, asset: str) -> float:
        """获取账户余额"""
        try:
            balance = self.client.get_asset_balance(asset=asset)
            return float(balance['free'])
        except Exception as e:
            self.logger.error(f"获取余额失败: {e}")
            return 0.0

    def buy(self, price: float) -> bool:
        """执行买入操作"""
        try:
            # 使用金额买入，而不是数量买入
            # 这样币安会自动计算数量，避免精度问题
            order = self.client.order_market_buy(
                symbol=self.symbol,
                quoteOrderQty=self.trade_amount  # 按USDT金额买入
            )

            # 从订单中获取实际成交数量
            executed_qty = float(order['executedQty'])

            self.strategy.entry_price = price
            self.strategy.position_open = True

            # 保存持仓信息到文件
            self.recorder.save_position(price, executed_qty)

            self.logger.info(f"买入成功 - 价格: {price:.2f}, 数量: {executed_qty:.8f}")
            self.recorder.record_trade('buy', price, self.trade_amount)  # 记录交易
            self.notifier.notify_buy(self.symbol, price, self.trade_amount)  # Telegram 通知
            return True

        except BinanceAPIException as e:
            self.logger.error(f"买入失败: {e}")
            return False

    def sell(self, price: float, reason: str) -> bool:
        """执行卖出操作"""
        try:
            # 获取持仓数量
            asset = self.symbol.replace('USDT', '')
            quantity = self.get_balance(asset)

            if quantity <= 0:
                self.logger.warning("没有持仓，无法卖出")
                return False

            # 向下取整（Fix: 避免四舍五入后超过实际余额）
            factor = 10 ** self.qty_precision
            quantity = math.floor(quantity * factor) / factor

            # 执行市价卖出
            order = self.client.order_market_sell(
                symbol=self.symbol,
                quantity=quantity
            )

            # 安全计算收益率（Fix #1: entry_price 可能为 None）
            if self.strategy.entry_price is not None and self.strategy.entry_price > 0:
                profit = (price - self.strategy.entry_price) / self.strategy.entry_price * 100
            else:
                profit = 0.0  # 无买入价格记录，无法计算收益

            self.strategy.position_open = False
            self.strategy.entry_price = None
            self.strategy.highest_since_entry = None  # 重置追踪止损
            self.strategy.last_sell_time = time.time()  # 记录卖出时间，用于冷却

            # 清除持仓信息文件
            self.recorder.clear_position()

            self.logger.info(f"卖出成功 - 价格: {price:.2f}, 原因: {reason}, 收益率: {profit:.2f}%")
            self.recorder.record_trade('sell', price, quantity * price, reason)  # 记录交易
            self.notifier.notify_sell(self.symbol, price, reason, profit)  # Telegram 通知
            return True

        except Exception as e:
            self.logger.error(f"卖出失败: {e}")
            return False

    def _refresh_kline_prices(self):
        """定期刷新15分钟K线价格和成交量历史"""
        try:
            klines = self.client.get_klines(
                symbol=self.symbol,
                interval=self.client.KLINE_INTERVAL_15MINUTE,
                limit=100
            )
            self.price_history = [float(k[4]) for k in klines]
            self.volume_history = [float(k[5]) for k in klines]  # 索引5是成交量
        except Exception as e:
            self.logger.error(f"刷新K线数据失败: {e}")

    def _refresh_4h_prices(self):
        """定期刷新4H K线数据"""
        try:
            klines = self.client.get_klines(
                symbol=self.symbol,
                interval=self.client.KLINE_INTERVAL_4HOUR,
                limit=50
            )
            self.price_history_4h = [float(k[4]) for k in klines]
        except Exception as e:
            self.logger.error(f"刷新4H K线失败: {e}")

    def run(self):
        """运行交易机器人"""
        self.logger.info("交易机器人开始运行...")
        check_count = 0  # 检查次数计数器
        last_report_date = None  # 上次报告日期
        consecutive_errors = 0  # 连续错误计数（用于指数退避）
        last_kline_refresh = time.time()   # 上次K线刷新时间
        last_4h_refresh = time.time()       # 上次4H刷新时间
        KLINE_REFRESH_INTERVAL = 900        # 每15分钟刷新15分钟K线
        FOUR_H_REFRESH_INTERVAL = 14400     # 每4小时刷新4H K线
        MAX_BACKOFF = 300                   # 最大退避时间5分钟

        while True:
            try:
                # 定期刷新15分钟K线数据
                if time.time() - last_kline_refresh >= KLINE_REFRESH_INTERVAL:
                    self._refresh_kline_prices()
                    last_kline_refresh = time.time()

                # 定期刷新4H K线数据
                if time.time() - last_4h_refresh >= FOUR_H_REFRESH_INTERVAL:
                    self._refresh_4h_prices()
                    last_4h_refresh = time.time()

                # 获取当前价格
                current_price = self.get_current_price()
                if current_price == 0:
                    consecutive_errors += 1
                    backoff = min(5 * (2 ** consecutive_errors), MAX_BACKOFF)
                    self.logger.warning(f"获取价格失败，{backoff}秒后重试（连续失败{consecutive_errors}次）")
                    time.sleep(backoff)
                    continue

                # 成功获取价格，重置错误计数
                consecutive_errors = 0
                check_count += 1

                # 检查是否需要生成每日报告
                today = datetime.now().strftime('%Y-%m-%d')
                if last_report_date != today and last_report_date is not None:
                    # 新的一天，生成昨日报告（Fix #4: 传入昨天日期）
                    usdt_balance = self.get_balance('USDT')
                    yesterday = (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d')
                    report = self.recorder.generate_daily_report(usdt_balance, yesterday)
                    self.logger.info(report)
                    self.notifier.notify_daily_report(report)
                last_report_date = today

                # 初始化上次价格
                if self.last_price is None:
                    self.last_price = current_price
                    self.logger.info(f"当前价格: {current_price:.2f} USDT")

                # 每10分钟（60次检查）输出一次状态
                if check_count % 60 == 0:
                    status = "持仓中" if self.strategy.position_open else "空仓"

                    # 计算技术指标
                    rsi = TechnicalIndicators.calculate_rsi(self.price_history) if len(self.price_history) >= 15 else 0
                    ma20 = TechnicalIndicators.calculate_ma(self.price_history, 20) if len(self.price_history) >= 20 else 0
                    trend = "上升" if current_price > ma20 and ma20 > 0 else "下跌"
                    trend_4h = TechnicalIndicators.detect_4h_trend(self.price_history_4h)
                    vol_ratio = TechnicalIndicators.calculate_volume_ratio(self.volume_history)

                    if self.strategy.position_open and self.strategy.entry_price:
                        profit = ((current_price - self.strategy.entry_price) / self.strategy.entry_price) * 100
                        self.logger.info(f"[监控] 价格: ${current_price:.2f} | 状态: {status} | 收益: {profit:+.2f}% | RSI: {rsi:.1f} | MA20: ${ma20:.0f} | 15m: {trend} | 4H: {trend_4h} | 量比: {vol_ratio:.1f}x")
                    else:
                        self.logger.info(f"[监控] 价格: ${current_price:.2f} | 状态: {status} | RSI: {rsi:.1f} | MA20: ${ma20:.0f} | 15m: {trend} | 4H: {trend_4h} | 量比: {vol_ratio:.1f}x")

                # 检查是否应该卖出
                if self.strategy.position_open:
                    # 更新追踪止损的最高价
                    self.strategy.update_highest_price(current_price)
                    should_sell, reason = self.strategy.should_sell(current_price)
                    if should_sell:
                        self.sell(current_price, reason)

                # 检查是否应该买入
                else:
                    # 获取4H趋势和成交量比
                    trend_4h = TechnicalIndicators.detect_4h_trend(self.price_history_4h)
                    vol_ratio = TechnicalIndicators.calculate_volume_ratio(self.volume_history)

                    should_buy, buy_reason = self.strategy.should_buy(
                        current_price, self.last_price, self.price_history,
                        trend_4h, vol_ratio
                    )
                    if should_buy:
                        usdt_balance = self.get_balance('USDT')
                        if usdt_balance >= self.trade_amount:
                            self.logger.info(f"买入信号: {buy_reason}")
                            self.buy(current_price)
                        else:
                            self.logger.warning(f"USDT余额不足: {usdt_balance:.2f}")

                self.last_price = current_price
                time.sleep(10)  # 每10秒检查一次

            except KeyboardInterrupt:
                self.logger.info("交易机器人已停止")
                break
            except Exception as e:
                consecutive_errors += 1
                backoff = min(5 * (2 ** consecutive_errors), MAX_BACKOFF)
                self.logger.error(f"运行错误: {e}，{backoff}秒后重试（连续失败{consecutive_errors}次）")
                if consecutive_errors == 10:
                    self.logger.error("连续失败10次，可能存在严重问题，请检查网络和API状态")
                    self.notifier.notify_error(f"连续失败{consecutive_errors}次，最后错误: {e}")
                time.sleep(backoff)
