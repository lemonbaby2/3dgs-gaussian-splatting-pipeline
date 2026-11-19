#!/bin/bash
echo "===== 1. runner.sh 全文 ====="
cat /home/nvidia/wall-daily/runner.sh 2>/dev/null

echo "===== 2. state 目录 (队列状态) ====="
ls -la /home/nvidia/wall-daily/state/ 2>/dev/null
for f in /home/nvidia/wall-daily/state/*; do
  [ -f "$f" ] && echo "--- $f ---" && tail -10 "$f"
done

echo "===== 3. cron 配置 ====="
crontab -l -u nvidia 2>/dev/null | head -30
echo "--- /etc/cron.d ---"
grep -riE 'wall|runner|harvest|train' /etc/cron.d/ /etc/crontab 2>/dev/null | head -15

echo "===== 4. cron.log 尾部 ====="
tail -30 /home/nvidia/wall-daily/logs/cron.log 2>/dev/null

echo "===== 5. 当前 tron2 训练日志 (进度) ====="
ls -lt /home/nvidia/wall-daily/logs/*20261117* 2>/dev/null | head -5
LF=$(ls -t /home/nvidia/wall-daily/logs/*tron2_20261117* 2>/dev/null | head -1)
echo "logfile=$LF"
[ -n "$LF" ] && tail -25 "$LF"

echo "===== 6. 输出到 models 目录的 ckpt ====="
find /home/nvidia -maxdepth 4 -type d -iname '*tron2*' 2>/dev/null | head -10
find /home/nvidia/wall-daily/outputs /home/nvidia/outputs -maxdepth 4 -type f 2>/dev/null | head -15
echo "===== DONE ====="
