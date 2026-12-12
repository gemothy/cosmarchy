#!/usr/bin/env bash
# Build in an already prepared ARM64 tree using the exact running configuration.
set -euo pipefail
src=$(cd "$(dirname "$0")" && pwd)
kernel=$(realpath "${1:?supply prepared kernel source tree}")
test "$(cat "$kernel/include/config/kernel.release")" = 6.18.58-cosmo
test -s "$kernel/Module.symvers"
export ARCH=arm64 LOCALVERSION=
# Keep DWARF paths identical to the reference build even in a fresh checkout.
# The kernel build tree itself was at /linux-6.18.58.
build_modules() {
    local dir=$1 reference=$2
    make -C "$kernel" M="$dir" \
        KCFLAGS="${KCFLAGS:-} -ffile-prefix-map=$dir=$reference -ffile-prefix-map=$kernel=/linux-6.18.58" modules
}
build_modules "$src/cosmo-md1" /md1
compat=$(mktemp -d)
cp "$kernel"/net/netfilter/xt_{hl,limit}.c "$kernel/net/ipv6/netfilter/ip6t_rt.c" "$compat"
echo "obj-m := xt_hl.o xt_limit.o ip6t_rt.o" > "$compat/Makefile"
build_modules "$compat" /compat
printf 'Netfilter modules in %s\n' "$compat"
for f in "$src"/cosmo-md1/*.ko "$compat"/*.ko; do
    modinfo -F vermagic "$f"
done
