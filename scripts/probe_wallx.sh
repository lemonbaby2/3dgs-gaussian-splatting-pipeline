#!/bin/bash
echo "===== A. 当前所有 wallx/python 训练进程 ====="
ps -eo pid,ppid,sid,tty,etime,stat,user,cmd --sort=-etime | grep -iE 'wall|train|isaac|rl_|python' | grep -v grep | grep -vE 'pt_data_worker|sop-vision|comfy|ollama' | head -25

echo "===== B. wallx 训练进程完整命令行 ====="
WPIDS=$(pgrep -f 'wallx-env/bin/python' | tr '\n' ' ')
echo "wallx pids: $WPIDS"
for p in $WPIDS; do
  echo "--- PID $p ---"
  echo "CMD: $(tr '\0' ' ' < /proc/$p/cmdline 2>/dev/null)"
  echo "PPID: $(awk '/PPid/{print $3}' /proc/$p/status 2>/dev/null)"
  echo "CWD: $(readlink /proc/$p/cwd 2>/dev/null)"
  echo "START: $(ps -o lstart= -p $p 2>/dev/null)"
done

echo "===== C. 收割队列 tasks.conf / done.list 进度 ====="
for f in $(find /home/nvidia -maxdepth 5 \( -name 'tasks.conf' -o -name 'done.list' \) 2>/dev/null | head -10); do
  echo "--- $f ---"
  echo "行数: $(wc -l < $f)"
  tail -5 "$f"
done

echo "===== D. wall-x 项目目录 ====="
ls -la /home/nvidia/wall-x/ 2>/dev/null | head -25

echo "===== E. 启动脚本 (run/sh) ====="
find /home/nvidia/wall-x -maxdepth 3 \( -name '*.sh' -o -name 'run*.py' \) 2>/dev/null | head -20

echo "===== F. GPU 实时 ====="
nvidia-smi --query-gpu=index,memory.used,memory.total,utilization.gpu --format=csv,noheader
echo "===== DONE ====="
