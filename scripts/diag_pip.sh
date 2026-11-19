#!/bin/bash
PID=$(pgrep -f "pip install --index-url" | head -1)
echo "pip pid=$PID"
if [ -n "$PID" ]; then
  r1=$(awk '/read_bytes/{print $2}' /proc/$PID/io)
  w1=$(awk '/write_bytes/{print $2}' /proc/$PID/io)
  echo "sample1 read=$r1 write=$w1"
  sleep 8
  r2=$(awk '/read_bytes/{print $2}' /proc/$PID/io)
  w2=$(awk '/write_bytes/{print $2}' /proc/$PID/io)
  echo "sample2 read=$r2 write=$w2"
  echo "delta read=$(( (r2-r1)/1024 )) KB  write=$(( (w2-w1)/1024 )) KB in 8s"
  echo "--- open sockets ---"
  ss -tnp 2>/dev/null | grep "$PID" | head -5
  echo "--- cmdline tail ---"
  tr '\0' ' ' < /proc/$PID/cmdline | tail -c 200
  echo
fi
echo "--- pip cache wheels ---"
find ~/.cache/pip -name "*.whl" -newermt "-30 minutes" 2>/dev/null | head -8
du -sh ~/.cache/pip/wheels 2>/dev/null
