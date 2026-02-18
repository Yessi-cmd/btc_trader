#!/usr/bin/env python3
"""
币安短线交易机器人
"""

from trader import BinanceTrader

def main():
    # 启动交易机器人
    trader = BinanceTrader()
    trader.run()

if __name__ == '__main__':
    main()
