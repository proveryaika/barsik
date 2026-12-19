#!/data/data/com.termux/files/usr/bin/bash
pkill -9 -f barsik_bot.py 2>/dev/null || true
termux-wake-lock 2>/dev/null || true
while true; do
  echo "[$(date '+%H:%M:%S')] Запуск Барсика..."
  python3 -u barsik_bot.py
  echo "[$(date '+%H:%M:%S')] Перезапуск через 2 сек..."
  sleep 2
done
