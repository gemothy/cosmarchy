#!/bin/bash
# macOS. Use the USB Ethernet interface, never the Wi-Fi interface.
set -eu
if [[ $# != 4 || ! $1 =~ ^en[0-9]+$ || ! $4 =~ ^[a-zA-Z_][a-zA-Z0-9_-]*$ ]]; then
  echo "Usage: $0 <USB interface> <Mac IPv4> <Cosmo IPv4> <SSH user>" >&2
  exit 2
fi
iface=$1
host=$2
phone=$3
login=$4
for addr in "$host" "$phone"; do
  octet='(0|[1-9][0-9]?|1[0-9]{2}|2[0-4][0-9]|25[0-5])'
  if [[ ! $addr =~ ^$octet\.$octet\.$octet\.$octet$ || $addr == *.0 || $addr == *.255 ]]; then
    echo "Expected an IPv4 host address on a /24 subnet" >&2
    exit 2
  fi
done
if [[ $host == "$phone" || ${host%.*} != ${phone%.*} ]]; then
  echo "Use distinct addresses in the same /24 subnet" >&2
  exit 2
fi
# Refuse to change the current default-route interface.
default_if=$(route -n get default 2>/dev/null | awk '/interface:/{print $2}')
if [[ $iface == "$default_if" ]]; then
  echo "Refusing to reconfigure the default-route interface" >&2
  exit 1
fi
sudo ifconfig "$iface" inet "$host/24" up
exec ssh -b "$host" -l "$login" "$phone"
