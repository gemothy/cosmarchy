#!/bin/bash
# Read-only smoke test for the NT36672 reference installation.
set -eu
export PATH=/usr/bin:/usr/sbin:/bin:/sbin LC_ALL=C
if (( EUID != 0 )); then echo "Run as root on the reference phone" >&2; exit 2; fi
if (( $# > 1 )) || [[ $# == 1 && $1 != --after-sleep ]]; then
    echo "Usage: check-reference.sh [--after-sleep]" >&2
    exit 2
fi
failed=0
check() {
    local label=$1
    shift
    if "$@"; then echo "PASS  $label"; else echo "FAIL  $label"; failed=1; fi
}
matches() {
    local actual
    actual=$(sha256sum "$1") || return 1
    [[ ${actual%% *} == "$2" ]]
}
modem_idle() {
    local state=/sys/kernel/debug/cosmo-md1/status
    [[ ! -e /sys/module/cosmo_md1 ]] || grep -qx 'stage: idle' "$state" || return 1
    [[ ! -e /dev/wwan0at0 && ! -L /usr/lib/firmware/cosmo-md1-lk-tags.bin ]] || return 1
    local unit
    for unit in cosmarchy-cellular.service cosmarchy-offline.service cosmo-lte-fsd.service; do
        [[ $(systemctl show --value -p ActiveState "$unit") == inactive ]] || return 1
    done
}
data_disabled() {
    local params=/sys/module/cosmo_md1/parameters
    if compgen -G '/sys/class/net/ccmni*' >/dev/null; then return 1; fi
    [[ ! -e /sys/module/cosmo_md1 ]] ||
        { grep -qx N "$params/allow_net" && grep -qx N "$params/cldma_early"; }
}
power_tuned() {
    local unit=omarchy-powerprofiles-tune.service
    [[ $(systemctl show --value -p ExecMainStartTimestampMonotonic "$unit") =~ ^[1-9][0-9]*$ &&
       $(systemctl show --value -p Result "$unit") == success ]]
}
cover() {
    local status
    status=$(/usr/local/bin/cosmarchy-cover status) || return 1
    echo "$status"
    [[ $status == *"firmware=Cosmarchy-dev resource=none"* ]] || return 1
    if [[ $status == *"requested=on "* ]]; then
        [[ $status == *" link=responsive "* && $status == *" selectable=1 calls=1 callerid=1"* ]] || return 1
        [[ $status == *" companion=cat applied=cat "* ||
           $status == *" companion=cosmorca applied=cosmorca "* ]] || return 1
        [[ $status =~ last_rx_seconds=([0-9]+)[[:space:]] ]] && (( BASH_REMATCH[1] < 30 ))
    else
        [[ $status == *"requested=off "* || $status == *"requested=closed-lid "* ]]
    fi
}
check "Reference kernel" test "$(uname -r)" = 6.18.58-cosmo
check "MD1 node" grep -azxq 'cosmo,mt6771-md1-draft' /sys/firmware/devicetree/base/modem@10014000/compatible
check "Linux slot" matches /dev/disk/by-partlabel/DEBIAN_KDE c7fff997dfb9058d4489188650d9e94b3d556aee11cf539c8a6b7febc362211f
check "Original overlay" matches /dev/disk/by-partlabel/dtbo 532e60608ff3516b712400ef178a80d3842c95709a06ab7ba12522f750283d5a
check "MD1 module" matches /var/lib/cosmarchy/md1/cosmo-md1.ko 443a93c9a0aa7941fc032ad63b188aa2e6c07d667ee8e8dd99ccef71a1d94449
md1=/var/lib/cosmarchy/md1
check "Radio helper offline.py" matches "$md1/offline.py" 1adbd62ebfb22eed74d62778500a7cb9f8a46bfc4f13439179b4c75577e802f3
check "Radio helper cellular.py" matches "$md1/cellular.py" 73abd40ad76f41f57f89bfa891af85f563bca777e128d56b4f3f25cd9f595dbf
check "Phone call helper" matches "$md1/phone.py" c572d8656923ac323dda3a1033635965614afc3f44173b49b3d76ea87cb5e7cf
check "Handset speech helper" matches "$md1/voice.py" 865c2fbcae53dacc3060a11080e19bf491f4e116daf1d4c33455fa08e426bb06
check "Speech port closed" test ! -e /dev/ccci_aud
if [[ -e /sys/module/cosmo_md1 ]]; then
    check "Speech disabled after shutdown" grep -qx N /sys/module/cosmo_md1/parameters/allow_aud
fi
check "Phone service template" matches /etc/systemd/system/cosmarchy-phone@.service 0cef429bd1c9a49ea09ee7471b1c4c80b88c552746f939d2850be6aacaa03ffc
check "Opt-in LTE service" matches /etc/systemd/system/cosmarchy-cellular.service 89a81879733f4be7561824f9ac7e133fa4847789763f5decc1b6d8674d567898
check "LTE service has no boot target" test "$(systemctl show -p UnitFileState --value cosmarchy-cellular.service)" = static
check "Radio helper transport.py" matches "$md1/transport.py" a050f7baca8565cd06b52b383c7e81916193695071dd008d2629c7b36c720a4b
check "Radio helper cosmo-lte" matches "$md1/cosmo-lte" 3b45f8a0268e830c23ccca392874d10b6b34712c9e27af6c06e72e904041d820
check "Radio helper aw6302.py" matches "$md1/aw6302.py" afc8c6974cd92a085b0e324d7f72cc904ea739ad5f9f091ba04f73af822f37f4
check "Radio helper cosmarchy-radio" matches "/usr/local/bin/cosmarchy-radio" aeebb2cb0812308ee4e31bf93ef0ef029447d63ae1fde8aa62bb1d4d869b2a85
check "eSIM private helper" matches "$md1/lpac-private" 81292c9ccb7d7a5bc3d3a01cbc23747fe22804a1fb0a6799205facb4538cb726
check "eSIM install" matches "$md1/install.py" 2e405befc15e73c1879bd971269fbfa9562d2d2b67ce2f16f824c108401a9d18
check "eSIM validator" matches "$md1/activation.py" 731dd6d82fbccaece1e5ccd8d46389028dff5a918487c136de13b8da4330a728
check "eSIM local validator" matches "/usr/local/lib/cosmarchy/activation.py" 731dd6d82fbccaece1e5ccd8d46389028dff5a918487c136de13b8da4330a728
check "eSIM wrapper" matches "/usr/local/bin/cosmarchy-esim-install" 1311f7abeba881a6e57b30c82fda17490f8187ced0ab6f4d5b6d2a85176fde7e
check "eSIM inventory binary" matches "$md1/lpac" 8dea55c913f1482f03507ac33d125cc7df36154134e3a887eff9766bac879ac6
check "MD1 file service binary" matches "$md1/ccci-fsd" b1e2f258d37266cc92cd515cd751dac360b44c1783c9d58e9718ba30d36f34cf
check "Modem idle or unloaded" modem_idle
check "MD1 data path disabled" data_disabled
check "System running" systemctl is-system-running --quiet
check "Power daemon" systemctl is-active --quiet cosmo-powerd
check "Power tuning ran successfully" power_tuned
check "Cover service" systemctl is-active --quiet cosmo-cover
check "No automatic cover restarts" test "$(systemctl show -p NRestarts --value cosmo-cover)" = 0
check "Cover service build" matches /usr/local/sbin/cosmo-cover bbe251b725c9caaf6f8f7055796c86a65a89bca836ccfaf2c41cf558740b315b
check "Sleep hook" matches /usr/lib/systemd/system-sleep/cosmo-cover-sleep 7c32ddaee5c1e28301b948df398ee3d7d0937d93134758a163e11536cea08bba
check "Wi-Fi sleep hook" matches /usr/lib/systemd/system-sleep/cosmo-wifi-sleep 27303cccd6b1a370d27c3528e4bb61677eb5190ba21dbdde54f4d39d3f91931b
check "Ethernet gadget sleep hook" matches /usr/lib/systemd/system-sleep/cosmo-gadget-sleep 802a5834e10b87e168643c02a50cd475bb4dc3811bd1698d5bfd65b506427222
check "USB restore marker cleared" test ! -e /run/cosmo-gadget-restore
check "Reference suspend policy" matches /etc/systemd/sleep.conf.d/10-cosmo-s2idle.conf 862dd6fb946a02336515246449818a81972a793f892ab1625b86852339986e02
check "In Orbit controller" cover
if [[ ${1:-} == --after-sleep ]]; then
    # Counters cover this entire boot. Check the journal for the specific cycle.
    stats=/sys/power/suspend_stats
    check "At least one successful suspend this boot" test "$(cat "$stats/success")" -gt 0
    check "Zero failed suspends this boot" test "$(cat "$stats/fail")" = 0
    check "s2idle selected after resume" grep -Fq '[s2idle]' /sys/power/mem_sleep
    check "Wi-Fi restore marker cleared" test ! -e /run/cosmo-wifi-restore
    check "Cover sleep marker cleared" test ! -e /run/cosmo-cover.sleeping
    check "Cover handshake finished" test ! -e /run/cosmo-cover.busy
fi
# Hash the private files without loading or running any recovery code.
boot=/var/lib/cosmarchy/boot-test
# Early builds used unique private directories. Never choose between multiple trials.
bundle() {
    local root=/var/lib/cosmarchy/cover
    if [[ -d "$root/reference-$1" ]]; then
        printf '%s\n' "$root/reference-$1"
        return
    fi
    local dirs=("$root/$2".*)
    if (( ${#dirs[@]} != 1 )) || [[ ! -d ${dirs[0]} ]]; then
        echo "Missing or ambiguous $1 recovery bundle" >&2
        return 1
    fi
    printf '%s\n' "${dirs[0]}"
}
trial=$(bundle trial check)
stock=$(bundle stock stock)/stock
check "Original Linux image" matches "$boot/previous.img" 0293787165ae6b819efb99ee8f19c1fe68dc92d20e0850af556c8453f84d818d
check "Installed Linux image copy" matches "$boot/candidate.img" c7fff997dfb9058d4489188650d9e94b3d556aee11cf539c8a6b7febc362211f
play=$(bundle play play)
check "Companion wink image" matches "$play/orbit-play-fw.bin" e212ec809dcb5fa154c1cbc3a62a8bef52132cc592df762f90fb0c9153c7c432
check "Companion wink trial helper" matches "$play/stm32/reference_trial.py" 5be821be9c31df14256ea937b6a8f74e53ce3af8794837102942e7fa19df3b66
guard=$(bundle guard guard)
check "Guarded call image" matches "$guard/orbit-guard-fw.bin" 151b196767b5c49775d26a0067d29065d63cdabcc6230b802be477d07592eb74
check "Guarded call trial helper" matches "$guard/stm32/reference_trial.py" 40d02be6742d7ea5f7b2b9b85b5d596b7cfc7e2a92732f4dace528810175e061
callerid=$(bundle callerid callerid)
check "Caller ID image" matches "$callerid/orbit-id-fw.bin" 30e57b3bc8e9ceaf0697ada40bc742e41217fc0c1034a4b2f5941094582593b0
check "Caller ID trial helper" matches "$callerid/stm32/reference_trial.py" 347ba6d214aa78e1d454cc38e78db66dfc474fad28b2e0b9d53ac5cbb0da71d0
calls=$(bundle calls calls)
check "Cover call image" matches "$calls/orbit-calls.bin" d7a58088c2e856cf56c56c49c17d5949edeec117a9e013978783c850dff0f9c3
check "Cover call trial helper" matches "$calls/stm32/reference_trial.py" a3a73355dc6cb387e02a3e5538b7f8f91adfb0b34bd7405b14e47e7ac976b7a3
companions=$(bundle companions companions)
check "Companion image copy" matches "$companions/orbit-companions.bin" b81600f0dd1633c771bcf657a1e1e2307f181ff0e97cfb9e5cbf69d3f0d2e48f
check "Companion trial helper" matches "$companions/stm32/reference_trial.py" eaf54e626998d0ccf2e0400796224d16759d345e24eec3075ad91d4061966f45
check "Cover control" matches /usr/local/bin/cosmarchy-cover cc13f72eddf46f18c9fa74be8a1f16643b2b42469995e2fd40785b2378ba29fb
check "Previous cat image copy" matches "$trial/orbit-upright.bin" d1af6c95f76e56c6491e2ad8cba93e1d8b9dc8a19891fec1d9ff2c650ba803d1
check "Stock Cosmo_firmware" matches "$stock/Cosmo_firmware-stem_ospi2_1_1_1_16.bin" 627d807c6c365f9be617bb411823a1d6b7dc8d0123c9e9bbd5bfb5f56c315606
check "Stock restore receipt" test "$(cat "$trial/stock-restored")" = 627d807c6c365f9be617bb411823a1d6b7dc8d0123c9e9bbd5bfb5f56c315606
check "Stock Cosmo_resource" matches "$stock/Cosmo_resource-stem_resource_1_1_1_14.bin" 6b3e63d0a54ad6bf64a0fefb37c892a731dcbc570c7d31e4c2c116865c758419
check "Recovery tool reference_trial.py" matches "$trial/stm32/reference_trial.py" 5602c92872c8dc2b363005b63a4446774ab3abdbfeb5f007351270b592913bce
check "Recovery tool iap.py" matches "$trial/stm32/iap.py" b5eca98cd055c196876d2ac0907d70598c0851455b2f3efb33372ce4f552722f
check "Recovery tool transport.py" matches "$trial/stm32/transport.py" 91d980303ecbf0c22b83ef506dad7d9c6d93f8673a107ee8e6b3e739fa10f191
check "Recovery tool probe_cover.py" matches "$trial/stm32/probe_cover.py" df893bbbc427bbd2654734228322d57d7e56f70d71b24e683dee1a16a9470b47
check "Recovery tool check_stock.py" matches "$trial/stm32/check_stock.py" 58a14a40c90f4416b17799a52dfc495d12a07b47e0241cd906edf5acad4ce706
exit "$failed"
