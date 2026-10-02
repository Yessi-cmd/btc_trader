# BTC Trader

Python 现货交易机器人，使用 4H 趋势过滤、15m RSI/MA 信号及固定/追踪止损。
默认连接 Binance 测试网。项目仍处于实验阶段，重构并不代表策略盈利能力已经得到验证。

## 项目结构

```text
btc_trader/
├── src/btc_trader/
│   ├── cli.py                  # run / check / report 命令
│   ├── app.py                  # 组装配置与各项服务
│   ├── config.py               # 配置加载与校验
│   ├── reporting.py            # 日报统计
│   ├── exchanges/              # 交易所接口与 Binance SDK 适配
│   ├── strategy/               # 指标、信号、止盈止损规则
│   ├── runtime/                # 调度、执行、进程锁、日志
│   ├── storage/                # 原子 JSON、持仓、订单意图、交易记录
│   └── notifications/          # Telegram 通知
├── tests/                      # 离线行为及故障测试
├── scripts/                    # Linux/macOS 与 Windows 启动脚本
├── docs/                       # 架构与迁移说明
├── .github/workflows/          # 跨平台自动测试
├── .env.example
└── pyproject.toml              # 包信息、依赖与 CLI 入口
```

## 安装与运行

需要 Python 3.10 或以上。从仓库根目录运行：

```bash
python -m venv .venv
# Linux/macOS
source .venv/bin/activate
# Windows PowerShell
# .\.venv\Scripts\Activate.ps1
python -m pip install -e .
```

复制 `.env.example` 为 `.env`（PowerShell: `Copy-Item .env.example .env`），填写测试网密钥。
系统环境变量优先于 `.env`。配置、日志与数据路径默认相对于启动时工作目录。

```bash
btc-trader check                 # 只读检查连接，不下单
btc-trader run                   # 启动交易循环
btc-trader report --date 2026-10-01 --balance 1000
# 等价入口：python -m btc_trader run
# 指定配置：btc-trader --env-file /path/to/.env run
```

`run` 会实际向所选环境提交订单，测试网也需要对应 API 密钥。`report` 只读取本地数据。
实盘需显式设置 `BINANCE_TESTNET=false`；默认数据目录为 `data`，测试网为 `data/testnet`。
不要让测试网与实盘共用 `DATA_DIR`。通知需 `ENABLE_NOTIFICATION=true` 并配置 Telegram Token/Chat ID。

Linux/macOS 后台管理：`bash scripts/run.sh start`；Windows 前台运行：`powershell -File scripts/run.ps1 run`。
Ctrl+C 或 SIGTERM 结束交易循环。日志写入 `logs/trader.log`，每日轮转，保留 30 份。

## 策略规则

- 4H 判断下跌时禁止买入。
- 15m RSI < 30，或 RSI < 40 且当前价格高于 MA20 时买入。
- 成交量仅用于信号描述，不影响买入决定。
- 默认止损 2%、止盈 5%，卖出后冷却 10 分钟。
- 最高盈利达到 1% 后启动追踪止损，默认最高价回落 2.5% 触发。
- 仅使用已收盘 K 线；默认每 10 秒检查价格，15m/4H 数据分别按周期刷新。

## 订单与持仓

只卖出本程序记录的持仓数量，不自动接管账户里的其他资产。恢复持仓时余额查询失败或余额不足会终止启动，并保留记录。
提交订单前保存订单意图与客户端订单 ID；订单异常、部分成交或成交后写盘失败都会停止交易，保留 `pending_order.json`。
重启也会阻止继续下单，需要人工核对。详细流程见 [架构说明](docs/architecture.md)。

日报支持跨日/跨月配对，只统计毛收益胜率，不宣称账户净收益。完整手续费核算、自动订单对账、交易所保护单、回测与样本外验证尚未实现。
追踪最高价与冷却时间仍只在内存中；数量取整留下的零头不再视为可交易持仓。单机文件存储不适用于多机部署。

## 验证

```bash
python -m unittest discover -s tests -v
python -m btc_trader --help
```

测试使用临时目录与模拟交易所，无需 API 密钥，不访问真实账户或发送通知。
旧版目录与启动命令已经调整，升级前阅读 [迁移说明](docs/migration.md)。
