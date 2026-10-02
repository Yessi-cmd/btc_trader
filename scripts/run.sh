#!/usr/bin/env bash
# Usage: ./scripts/run.sh {start|stop|restart|status|log|check}
set -euo pipefail
cd "$(dirname "$0")/.."
PID_FILE=".trader.pid"
PYTHON="${PYTHON:-.venv/bin/python}"

running() {
    [[ -f "$PID_FILE" ]] && kill -0 "$(cat "$PID_FILE")" 2>/dev/null
}
start() {
    if running; then
        echo "机器人已经运行，PID: $(cat "$PID_FILE")"
        return 1
    fi
    [[ -x "$PYTHON" ]] || { echo "请先创建 .venv 并安装项目，或指定 PYTHON"; return 1; }
    mkdir -p logs
    nohup "$PYTHON" -m btc_trader run > logs/process.log 2>&1 &
    echo $! > "$PID_FILE"
    sleep 1
    if running; then
        echo "已启动，PID: $(cat "$PID_FILE")；日志: logs/process.log"
    else
        cat logs/process.log
        return 1
    fi
}
stop() {
    if running; then
        local pid
        pid=$(cat "$PID_FILE")
        kill "$pid"
        for _ in {1..15}; do
            if ! kill -0 "$pid" 2>/dev/null; then
                rm -f "$PID_FILE"
                echo "已停止"
                return
            fi
            sleep 1
        done
        echo "进程仍在退出，请稍后检查 status"
        return 1
    fi
    rm -f "$PID_FILE"
    echo "未运行"
}
case "${1:-}" in
    start) start ;;
    stop) stop ;;
    restart) stop; start ;;
    status) if running; then echo "运行中，PID: $(cat "$PID_FILE")"; else echo "未运行"; fi ;;
    log) tail -F logs/process.log ;;
    check) "$PYTHON" -m btc_trader check ;;
    *) echo "用法: $0 {start|stop|restart|status|log|check}"; exit 2 ;;
esac
