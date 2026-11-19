#!/bin/bash
echo "===== 1. tron2 训练进程完整链 ====="
for p in 3673773 3674166 3704923 3704973; do
  echo "--- PID $p ---"
  echo "CMD: $(tr '\0' ' ' < /proc/$p/cmdline 2>/dev/null)"
  grep -E '^(PPid|State)' /proc/$p/status 2>/dev/null
  echo "CWD: $(readlink /proc/$p/cwd 2>/dev/null)"
  echo "START: $(ps -o lstart= -p $p 2>/dev/null)"
done

echo "===== 2. 启动链祖先 (找 tmux/bash/systemd) ====="
p=3673773
for i in 1 2 3 4 5 6; do
  [ -z "$p" ] && break
  line=$(ps -o pid,ppid,user,cmd --no-headers -p $p 2>/dev/null)
  [ -z "$line" ] && break
  echo "  $line"
  p=$(awk '{print $2}' <<<"$line")
  [ "$p" = "1" ] && break
done

echo "===== 3. tron2 配置 ====="
cat /home/nvidia/wall-daily/cfg/tron2_20261117_020.yml 2>/dev/null | head -60

echo "===== 4. checkpoint / 输出目录 ====="
find /home/nvidia/wall-daily -maxdepth 4 -type d 2>/dev/null | head -30
echo "--- ckpt files ---"
find /home/nvidia/wall-daily -maxdepth 5 \( -iname '*.ckpt' -o -iname '*checkpoint*' -o -iname '*.pt' \) 2>/dev/null | head -20
echo "--- logs ---"
find /home/nvidia/wall-daily -maxdepth 4 -iname '*.log' 2>/dev/null | head -10

echo "===== 5. tmux 会话 ====="
tmux ls 2>&1 | head -10
echo "--- tmux panes cmd ---"
tmux list-panes -a -F '#{session_name}:#{pane_pid} #{pane_current_command}' 2>/dev/null | head -15

echo "===== 6. 启动脚本/守护 ====="
ps -eo pid,ppid,cmd | grep -iE 'bash.*train|nohup|setsid|harvest|daily' | grep -v grep | head -15
echo "===== DONE ====="
