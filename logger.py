import logging
import os
from datetime import datetime, timedelta

class TradeLogger:
    """交易日志记录器"""

    def __init__(self, log_dir='logs', keep_days=30):
        self.log_dir = log_dir
        self.keep_days = keep_days

        if not os.path.exists(log_dir):
            os.makedirs(log_dir)

        # 清理旧日志
        self._cleanup_old_logs()

        # 创建日志文件名
        log_file = os.path.join(log_dir, f'trade_{datetime.now().strftime("%Y%m%d")}.log')

        # 配置日志
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(log_file, encoding='utf-8'),
                logging.StreamHandler()
            ]
        )
        self.logger = logging.getLogger(__name__)

    def _cleanup_old_logs(self):
        """清理超过keep_days天的旧日志"""
        try:
            cutoff_date = datetime.now() - timedelta(days=self.keep_days)

            for filename in os.listdir(self.log_dir):
                if filename.startswith('trade_') and filename.endswith('.log'):
                    filepath = os.path.join(self.log_dir, filename)

                    # 获取文件修改时间
                    file_mtime = datetime.fromtimestamp(os.path.getmtime(filepath))

                    # 如果文件超过保留天数，删除
                    if file_mtime < cutoff_date:
                        os.remove(filepath)
                        print(f"已删除旧日志: {filename}")
        except Exception as e:
            print(f"清理日志失败: {e}")

    def info(self, message):
        """记录信息"""
        self.logger.info(message)

    def error(self, message):
        """记录错误"""
        self.logger.error(message)

    def warning(self, message):
        """记录警告"""
        self.logger.warning(message)
