#!/bin/bash
# 只读探测 DGX 上的 GPU 进程，目的：安全暂停 + 可恢复重启
echo "===== 1. GPU 计算进程完整信息 ====="
nvidia-smi --query-compute-apps=pid,used_memory,process_name --format=csv,noheader

echo "===== 2. 关键进程详情 (PID/PPID/SID/TTY/启动时间/命令行) ====="
for p in 1234076 2950070 2950024 3515752 1284728 1284725; do
  echo "--- PID $p ---"
  ps -o pid,ppid,sid,tty,lstart,etime,stat,user,cmd -p $p 2>/dev/null | tail -1
  echo "  cwd: $(readlink /proc/$p/cwd 2>/dev/null)"
  echo "  exe: $(readlink /proc/$p/exe 2>/dev/null)"
done

echo "===== 3. wallx 训练进程树 (父链) ====="
p=1234076
for i in 1 2 3 4 5; do
  line=$(ps -o pid,ppid,user,cmd -p $p --no-headers 2>/dev/null)
  [ -z "$line" ] && break
  echo "  $line"
  p=$(echo "$line" | awk '{print $2}')
  [ "$p" = "1" ] && break
done

echo "===== 4. 会话包装层 (tmux/screen/systemd) ====="
which tmux screen 2>/dev/null
tmux ls 2>/dev/null
screen -ls 2>/dev/null | head -10
systemctl list-units --type=service --state=running 2>/dev/null | grep -iE 'wall|train|rl|gs|3d' | head -10

echo "===== 5. wallx 项目结构与 checkpoint ====="
ls -la /home/nvidia/wallx-env/ 2>/dev/null | head -20
echo "--- 找 checkpoint / 进度文件 ---"
find /home/nvidia/wallx* /home/nvidia/*wall* -maxdepth 4 \( -iname '*.ckpt' -o -iname '*checkpoint*' -o -iname 'done.list' -o -iname 'tasks.conf' -o -iname '*.pth' \) 2>/dev/null | head -30

echo "===== 6. 3DGS 相关环境 (DGX 上有无现成工具) ====="
python3 -c "import torch;print('sys torch',torch.__version__,'cuda',torch.version.cuda)" 2>&1 | head -2
for v in /home/nvidia/*/.venv/bin/python /home/nvidia/*venv/bin/python /home/nvidia/miniconda3/bin/python; do
  [ -x "$v" ] && echo "--- $v ---" && "$v" -c "import torch;print(torch.__version__,torch.version.cuda)" 2>&1 | head -1
done
find /home/nvidia -maxdepth 4 -type d \( -iname '*gsplat*' -o -iname '*gaussian*' -o -iname '*3dgs*' \) 2>/dev/null | head -20

echo "===== 7. ollama / sop-vision 归属确认 ====="
for p in 3515752 2950070; do
  echo "--- PID $p ---"
  tr '\0' ' ' < /proc/$p/cmdline 2>/dev/null; echo
done
echo "===== PROBE_DONE ====="
