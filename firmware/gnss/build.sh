#!/usr/bin/env bash
# Build the GPS-enabled WMT candidate outside the prepared tree. Never install it.
set -euo pipefail
kernel=$(realpath "${1:?prepared Cosmo kernel tree}")
out=$(realpath -m "${2:?new output directory}")
src=$(cd "$(dirname "$0")" && pwd)
test "$(cat "$kernel/include/config/kernel.release")" = 6.18.58-cosmo
test -s "$kernel/Module.symvers"
test ! -e "$out"
mkdir -p "$out/receiver"
base="$kernel/drivers/misc/mediatek-connectivity"
cp -R "$base"/{common,include,btif} "$out/"
cp "$src"/{Makefile,cosmo_gnss.c} "$out/receiver/"
export ARCH=arm64 LOCALVERSION=
# Keep absolute checkout paths out of debug records, __FILE__ and module IDs.
export KCFLAGS="${KCFLAGS:-} -ffile-prefix-map=$out=/cosmarchy-gnss -ffile-prefix-map=$kernel=/linux-6.18.58"
case "${3:-}" in
    --shutdown-review)
        (cd "$out/common/common_main" && echo "01dcc74edc212140210eb7319dd595e95b757f7e98a89e092a87afd9bb372bbc  core/wmt_lib.c" | sha256sum -c -)
        patch --batch --fuzz=0 -d "$out/common/common_main" -p1 < "$src/shutdown.patch" ;;
    --antenna)
        (cd "$out/common/common_main" && sha256sum -c "$src/antenna.sha256")
        patch --batch --fuzz=0 -d "$out/common/common_main" -p1 < "$src/antenna.patch" ;;
    "") ;;
    *) exit 2 ;;
esac
make -s -C "$kernel" M="$out/common" clean
grep -q 'defined(CONFIG_MTK_COMBO_GPS)' "$out/common/common_main/core/include/wmt_func.h"
cat >> "$out/common/Kbuild" <<'MAKE'

# GPS operations only. Leave vendor GPS character device initialization off.
CFLAGS_common_main/core/wmt_core.o += -DCONFIG_MTK_COMBO_GPS
CFLAGS_common_main/core/wmt_func.o += -DCONFIG_MTK_COMBO_GPS
MAKE
make -s -C "$kernel" M="$out/common" -j3 modules
make -s -C "$kernel" M="$out/receiver" modules
candidate="$out/common/wmt_drv.ko"
nm "$candidate" > "$out/symbols"
for sym in wmt_func_gps_on wmt_func_gps_off wmt_func_gps_ops; do
    grep -q " $sym$" "$out/symbols"
done
exports() { nm "$1" | awk '$3 ~ /^__ksymtab_/ {print $3}' | LC_ALL=C sort; }
exports "$base/common/wmt_drv.ko" > "$out/previous-exports"
exports "$candidate" > "$out/candidate-exports"
test -s "$out/previous-exports"
diff -u "$out/previous-exports" "$out/candidate-exports"
nm -u "$base/common/wmt_drv.ko" | LC_ALL=C sort > "$out/previous-imports"
nm -u "$candidate" | LC_ALL=C sort > "$out/candidate-imports"
if [[ ${3:-} == --shutdown-review ]]; then
    # Only this separate cleanup experiment needs two additional kernel APIs.
    for symbol in cancel_work_sync flush_work; do
        grep -qw "$symbol" "$kernel/Module.symvers"
        grep -E " U ${symbol}$" "$out/candidate-imports" >> "$out/previous-imports"
    done
    LC_ALL=C sort -o "$out/previous-imports" "$out/previous-imports"
fi
diff -u "$out/previous-imports" "$out/candidate-imports"
for f in "$candidate" "$out/receiver/cosmo_gnss.ko"; do
    test "$(modinfo -F vermagic "$f")" = "$(modinfo -F vermagic "$base/common/wmt_drv.ko")"
    sha256sum "$f"
done
