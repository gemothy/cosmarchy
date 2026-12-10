#!/bin/bash
set -euo pipefail
SSID="$1"
PASS="${2:-}"
sudo bash <<ROOT
set -euo pipefail
# ensure wifi on
[[ -e /dev/wmtWifi ]] && echo 1 > /dev/wmtWifi || true
sleep 2
ip link set wlan0 up || true
echo "=== scan ==="
nmcli dev wifi rescan ifname wlan0 2>/dev/null || true
sleep 3
nmcli -t -f IN-USE,SSID,SIGNAL,SECURITY dev wifi list ifname wlan0 | head -30
if [[ -n "$PASS" ]]; then
  echo "=== connect to $SSID ==="
  nmcli dev set wlan0 managed yes 2>/dev/null || true
  nmcli radio wifi on 2>/dev/null || true
  # delete old
  nmcli con delete "$SSID" 2>/dev/null || true
  nmcli dev wifi connect "$SSID" password "$PASS" ifname wlan0
  sleep 3
  nmcli -t -f DEVICE,STATE,CONNECTION d
  ip -br a
  ip route
fi
ROOT
