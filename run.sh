#!/bin/bash
# 币安交易机器人 - 管理脚本
# 用法:
#   ./run.sh start    启动机器人
#   ./run.sh stop     停止机器人
#   ./run.sh restart  重启机器人
#   ./run.sh log      查看今天的日志（实时）
#   ./run.sh log 3    查看最近3天的日志（实时）
#   ./run.sh log all  查看所有日志（实时）
#   ./run.sh status   查看运行状态

cd "$(dirname "$0")"

PID_FILE=".trader.pid"

start() {
    if [ -f "$PID_FILE" ] && kill -0 "$(cat $PID_FILE)" 2>/dev/null; then
        echo "⚠️  机器人已经在运行 (PID: $(cat $PID_FILE))"
        return 1
    fi

    echo "🚀 启动交易机器人..."
    nohup python3 main.py > trader.log 2>&1 &
    echo $! > "$PID_FILE"
    echo "✅ 已启动 (PID: $!)"
    sleep 1

    # 自动跟踪今天的日志
    echo "📋 正在加载今日日志... (Ctrl+C 退出日志查看，机器人继续运行)"
    echo "────────────────────────────────────────"
    show_log 0
}

stop() {
    if [ -f "$PID_FILE" ]; then
        PID=$(cat "$PID_FILE")
        if kill -0 "$PID" 2>/dev/null; then
            kill "$PID"
            echo "✅ 机器人已停止 (PID: $PID)"
        else
            echo "⚠️  进程已不存在"
        fi
        rm -f "$PID_FILE"
    else
        # 回退：尝试 pkill
        if pkill -f "python3 main.py"; then
            echo "✅ 机器人已停止"
        else
            echo "⚠️  没有找到运行中的机器人"
        fi
    fi
}

status() {
    if [ -f "$PID_FILE" ] && kill -0 "$(cat $PID_FILE)" 2>/dev/null; then
        PID=$(cat "$PID_FILE")
        echo "✅ 机器人运行中 (PID: $PID)"
        echo ""
        # 显示最后5行日志
        TODAY=$(date +%Y%m%d)
        LOG_FILE="logs/trade_${TODAY}.log"
        if [ -f "$LOG_FILE" ]; then
            echo "📋 最新日志:"
            echo "────────────────────────────────────────"
            tail -5 "$LOG_FILE"
        fi
    else
        echo "❌ 机器人未运行"
        rm -f "$PID_FILE"
    fi
}

show_log() {
    DAYS=${1:-0}

    if [ "$DAYS" = "all" ]; then
        echo "📋 查看所有日志..."
        tail -f logs/trade_*.log
        return
    fi

    # 收集最近 N 天的日志文件
    LOG_FILES=""
    for i in $(seq 0 "$DAYS"); do
        if [ "$(uname)" = "Darwin" ]; then
            DAY=$(date -v-${i}d +%Y%m%d)
        else
            DAY=$(date -d "${i} days ago" +%Y%m%d)
        fi
        FILE="logs/trade_${DAY}.log"
        if [ -f "$FILE" ]; then
            LOG_FILES="$LOG_FILES $FILE"
        fi
    done

    if [ -z "$LOG_FILES" ]; then
        echo "⚠️  没有找到日志文件"
        return 1
    fi

    tail -f $LOG_FILES
}

case "${1}" in
    start)
        start
        ;;
    stop)
        stop
        ;;
    restart)
        stop
        sleep 1
        start
        ;;
    log)
        show_log "${2:-0}"
        ;;
    status)
        status
        ;;
    *)
        echo "币安交易机器人管理脚本"
        echo ""
        echo "用法: $0 {start|stop|restart|log|status}"
        echo ""
        echo "  start      启动机器人"
        echo "  stop       停止机器人"
        echo "  restart    重启机器人"
        echo "  log        查看今天的日志（实时跟踪）"
        echo "  log N      查看最近N天的日志（如: log 3）"
        echo "  log all    查看所有日志"
        echo "  status     查看运行状态"
        ;;
esac
