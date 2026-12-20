#!/data/data/com.termux/files/usr/bin/bash
cd ~/barsik
termux-wake-lock 2>/dev/null || true

start_bot() {
  pkill -9 -f "iris_bot.py" 2>/dev/null || true
  sleep 1
  date +%s > iris_heartbeat.txt
  echo "[$(date '+%H:%M:%S')] Запуск @irisl_bot..."
  python3 -u iris_bot.py >> iris.log 2>&1 &
}

start_bot

while true; do
  sleep 8
  if ! pgrep -f "iris_bot.py" >/dev/null; then
    echo "[$(date '+%H:%M:%S')] Процесс упал — перезапускаю..."
    start_bot
    continue
  fi
  NOW=$(date +%s)
  HB=$(cat iris_heartbeat.txt 2>/dev/null || echo 0)
  DIFF=$((NOW - HB))
  if [ "$DIFF" -gt 25 ]; then
    echo "[$(date '+%H:%M:%S')] Зависание сети ($DIFF сек) — принудительный перезапуск..."
    start_bot
  fi
done
