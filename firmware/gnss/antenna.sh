#!/usr/bin/env bash
# Offline only. Build beside the original baseline and inspect the actual DTB.
set -euo pipefail
kernel=$(realpath "${1:?prepared kernel}")
out=$(realpath -m "${2:?new build directory}")
src=$(cd "$(dirname "$0")" && pwd)
dts="$kernel/arch/arm64/boot/dts/mediatek"
board=mt6771-cosmo-communicator
test ! -e "$out"
mkdir -p "$out"
for variant in baseline antenna; do
    cp "$dts/$board.dts" "$out/$variant.dts"
    if [[ $variant == antenna ]]; then
        cat "$src/antenna.dtsi" >> "$out/$variant.dts"
    fi
    cpp -nostdinc -I"$kernel/include" -I"$dts" -I"$kernel/scripts/dtc/include-prefixes" \
        -undef -D__DTS__ -x assembler-with-cpp "$out/$variant.dts" > "$out/$variant.pp"
    dtc -@ -I dts -O dtb -o "$out/$variant.dtb" "$out/$variant.pp" 2>"$out/$variant.log" || {
        tail "$out/$variant.log"; exit 1;
    }
done
get() { fdtget -t "$1" "$out/$2.dtb" "$3" "$4"; }
node=/consys@18070000
test "$(get s baseline "$node" pinctrl-names)" = "on off"
test "$(get s antenna "$node" pinctrl-names)" = "on off on-gps"
for i in 0 1 2; do
    bus=on level=low
    if [[ $i == 1 ]]; then bus=off; fi
    if [[ $i == 2 ]]; then level=high; fi
    buspath=$(get s antenna /__symbols__ "consys_pins_$bus")
    lna=$(get s antenna /__symbols__ "cosmo_lna_$level")
    test "$(get x antenna "$node" pinctrl-$i)" = "$(get x antenna "$buspath" phandle) $(get x antenna "$lna" phandle)"
    test "$(get x antenna "$lna/pins-lna" pinmux)" = 9b00
    fdtget -p "$out/antenna.dtb" "$lna/pins-lna" | grep -qx "output-$level"
    test "$(get x antenna "$buspath/pins-conn" pinmux)" = "$(get x baseline "$buspath/pins-conn" pinmux)"
    echo "state $i bus $bus GPIO155 $level"
done
bash "$src/build.sh" "$kernel" "$out/modules" --antenna
