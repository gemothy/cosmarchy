#!/bin/bash
set -euo pipefail
sudo -v
sudo bash <<'ROOT'
set -euo pipefail

# ensure fw+nvram still there (previous run succeeded)
if [[ ! -f /lib/firmware/WIFI_RAM_CODE_6759 ]]; then
  mkdir -p /mnt/vendor_ro /lib/firmware
  mount -o ro /dev/disk/by-partlabel/vendor /mnt/vendor_ro
  for f in ROMv4_be_patch_1_0_hdr.bin ROMv4_be_patch_1_1_hdr.bin WIFI_RAM_CODE_6759 WMT_SOC.cfg; do
    cp -f "/mnt/vendor_ro/firmware/$f" /lib/firmware/$f
  done
fi
if [[ ! -f /mnt/vendor/nvdata/APCFG/APRDEB/WIFI ]]; then
  mkdir -p /mnt/nvdata_ro /mnt/vendor/nvdata/APCFG/APRDEB
  mount -o ro /dev/disk/by-partlabel/nvdata /mnt/nvdata_ro
  cp -f /mnt/nvdata_ro/APCFG/APRDEB/WIFI /mnt/vendor/nvdata/APCFG/APRDEB/WIFI
  cp -f /mnt/nvdata_ro/APCFG/APRDEB/WIFI_CUSTOM /mnt/vendor/nvdata/APCFG/APRDEB/WIFI_CUSTOM 2>/dev/null || true
fi

# modules (idempotent)
modprobe btif 2>/dev/null || true
modprobe wmt_drv 2>/dev/null || true
modprobe wmt_chrdev_wifi 2>/dev/null || true
modprobe wlan_drv_gen3 2>/dev/null || true
sleep 2

echo "=== power on WiFi via /dev/wmtWifi ==="
ls -l /dev/wmtWifi /dev/stpwmt /dev/wmtdetect 2>&1 || true
# '1' = WMT turn on WIFI → registers wlan0
echo 1 > /dev/wmtWifi
sleep 8
ip -br l
iw dev 2>/dev/null || true
dmesg | grep -iE 'WMT turn|wlan0|WIFI_RAM|turn on WIFI|fail' | tail -30
dmesg | tail -25
ROOT
