#!/usr/bin/env python3
"""测试币安API连接"""

from binance.client import Client
from config import Config

def test_connection():
    """测试API连接"""
    try:
        print("正在测试API连接...")
        Config.validate()

        client = Client(Config.API_KEY, Config.API_SECRET)

        # 测试连接
        status = client.get_system_status()
        print(f"✅ API连接成功！系统状态: {status}")

        # 获取账户信息
        account = client.get_account()
        print(f"\n账户信息:")
        print(f"- 可以交易: {account['canTrade']}")

        # 获取USDT余额
        usdt_balance = 0
        btc_balance = 0
        for balance in account['balances']:
            if balance['asset'] == 'USDT':
                usdt_balance = float(balance['free'])
            if balance['asset'] == 'BTC':
                btc_balance = float(balance['free'])

        print(f"\n💰 账户余额:")
        print(f"- USDT: {usdt_balance:.2f}")
        print(f"- BTC: {btc_balance:.8f}")

        # 获取BTC当前价格
        ticker = client.get_symbol_ticker(symbol='BTCUSDT')
        btc_price = float(ticker['price'])
        print(f"\n📊 当前BTC价格: ${btc_price:,.2f}")

        # 检查余额是否足够
        if usdt_balance >= Config.TRADE_AMOUNT:
            print(f"\n✅ USDT余额充足，可以开始交易！")
        else:
            print(f"\n⚠️  USDT余额不足！需要至少 {Config.TRADE_AMOUNT} USDT")
            print(f"   当前余额: {usdt_balance:.2f} USDT")

        return True

    except Exception as e:
        print(f"\n❌ 测试失败: {e}")
        return False

if __name__ == '__main__':
    test_connection()
