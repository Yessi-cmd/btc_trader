# 从根目录脚本版本迁移

1. 停止旧机器人，备份 `.env`、`data/` 和 `logs/`，确认旧进程已经退出。
2. 创建或激活 Python 3.10+ 虚拟环境，执行 `python -m pip install -e .`。
3. 对照 `.env.example` 更新配置。默认新增 `BINANCE_TESTNET=true`，必须使用测试网密钥。
4. 旧实盘持仓留在原来的 `data/position.json`；测试网默认使用 `data/testnet/`，不会接管旧实盘记录。
5. 若延续旧实盘运行，明确设置 `BINANCE_TESTNET=false` 和 `DATA_DIR=data`，先核对旧持仓数量与实际可用余额。
   旧版本数量可能未扣买入手续费；余额不足时新版会终止启动并保留记录，需要人工修正成本与净数量。
6. `python main.py` 改为 `python -m btc_trader run` 或 `btc-trader run`。
   `python test_api.py` 改为 `btc-trader check`；`./run.sh` 改为 `bash scripts/run.sh`。
7. 运行前执行离线测试和 `btc-trader check`，确认配置环境及账户正确。

现有 `position.json` 和按月 `trades_YYYYMM.json` 格式仍可读取。
旧 `trades.json` 在 run 启动时迁移到按月文件，并保留 `trades_old_backup.json`；迁移重复执行不会重复追加相同记录。
损坏的 JSON 现在会报错，而非被当作空仓。不要把不同环境或不同交易对的数据混在同一目录。

根目录原来的 Python 模块不再提供导入兼容层，外部代码应改用 `btc_trader.*` 包路径。
原来的 pandas/numpy 依赖未被使用，已移除；依赖统一定义在 `pyproject.toml`，`requirements.txt` 只是兼容安装入口。
日志文件名改为 `logs/trader.log`，历史轮转由标准库处理。
