#!/bin/bash
# Run this in Terminal (you'll type your Mac password once for sudo)
set -e
IF=$(ifconfig -a | awk '/^[a-z]/{i=$1; gsub(":","",i)} /42:00:15:19:83:00/{print i; exit}')
IF=${IF:-en12}
echo "Using $IF"
sudo ifconfig "$IF" inet 10.15.19.84 netmask 255.255.255.0 up
sudo route -n delete -net 10.15.19.0/24 2>/dev/null || true
sudo route -n delete default -ifscope "$IF" 2>/dev/null || true
sudo route -n add -net 10.15.19.0 -netmask 255.255.255.0 -interface "$IF"
ping -c1 10.15.19.83
echo "--- SSH ---"
exec ssh -i "$HOME/.ssh/id_ed25519" -o StrictHostKeyChecking=no cosmo@10.15.19.83
