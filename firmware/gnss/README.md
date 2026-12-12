# Cosmo GNSS bring-up

**Experimental transport only. No position fix has been verified.** The receiver is part of the MT6771 connectivity subsystem shared with Wi-Fi and Bluetooth. The MD1 cellular modem is separate.

## Evidence on the NT36672 reference phone

- The running kernel is 6.18.58-cosmo. The original WMT and GNSS module build IDs differ from the local build, but the .text, .rodata and .data sections of each matched byte for byte by SHA-256. The original WMT module exports transport operations but lacks wmt_func_gps_on, wmt_func_gps_off and wmt_func_gps_ops.
- The [vendor GPS device](https://github.com/planet-community/android_kernel_planetcom_mt6771/blob/5ba79b000e56509dae238a647114ebbe1e32e3a2/drivers/misc/mediatek/connectivity/gps/stp_chrdev_gps.c) uses WMT function GPS and STP channel 2. The [6.18 port](https://github.com/atzandrew/cosmo-linux618/tree/9061f5583d5167af12fe541eef8074bf90a8a61b/kernel/delta/drivers/misc/mediatek-connectivity/common) gates those operations on CONFIG_MTK_COMBO_GPS in common_main/core/include/wmt_func.h and otherwise sets the GPS dispatch slot to NULL in wmt_core.c.
- The temporary receive-only adapter loaded and unloaded. Access was root-only, mode 0600, and opening was denied by default. With access briefly permitted, the installed WMT rejected GPS power-on with EIO. Wi-Fi remained up and the adapter was removed. The original startup log also reports a missing GPS LNA pin state. Antenna power and receiver protocol still need hardware verification.
- The isolated candidate enables just the two GPS core objects. Two fresh builds produced identical binaries, unchanged imports, all 108 original exports and matching module version strings. These checks cannot establish runtime safety.

## Build without installing

Use an already built ARM64 Cosmo kernel tree with its original Module.symvers and WMT modules. On the development ARM64 Linux builder run the following from the repository root.

```sh
bash firmware/gnss/build.sh /linux-6.18.58 /tmp/cosmo-gps-candidate
```

The second argument must be a new directory. The script builds outside the original tree. No module is installed, loaded at boot or added to an initramfs.

| Artifact | Reference candidate SHA-256 |
|---|---|
| common/wmt_drv.ko | bb32dec2e08cf96562d87e3b31151c3de96be201abb8a725f68d0a759aec65b3 |
| receiver/cosmo_gnss.ko | b649ea11477c68a02d449ad07c7d72e9f7ea4f91cc4c4630b3179e36c4eeeec0 |

## Temporary transport trial

The phone booted the transport-only WMT module once. Its running build ID matched the candidate. The first 30-second receive-only observation opened and closed successfully but returned zero bytes. A 65-second repeat read the ring immediately and every half second even without a wakeup, also returning zero bytes. Both runs closed access again with no reported shutdown fault. Wi-Fi stayed up and Bluetooth reported powered. No raw messages, coordinates or GPS fix were obtained.

The active tree still lacked GPS LNA states and logged a GPS sync warning. These warnings do not establish why the channel stayed silent. The next investigation should distinguish receiver initialization requirements from antenna power. Do not assume the antenna experiment alone will produce NMEA.

## Supervised boot requirements

A supervised trial needs a working left USB link, the original WMT module and recovery access. Changing WMT interrupts Wi-Fi and Bluetooth. **Do not unload the reference WMT module.** Use a one-boot preloader that disarms before insertion and leaves the installed module untouched. Compare the running build ID to the test file, then reboot to restore stock and compare the original ID. Check both radios on each boot. A hang may require a physical reboot.

The adapter exposes /dev/cosmo-gnss only when loaded. This avoids gpsd auto-opening a GNSS class device before the protocol is identified. The probe briefly permits a single privileged open, then closes access again. It reads in memory, counts checksum-valid NMEA sentence types, malformed checksums and candidate binary sync words, then closes the device to shut down GPS. It never prints coordinates, raw frames or satellite IDs. A sync pattern alone cannot identify the protocol. A receiver fix flag is not a test of location accuracy. No GPS transmit, calibration or proprietary initialization sequence is implemented.

## Antenna experiment for the NT36672 board

The [stock board tree](https://github.com/planet-community/android_kernel_planetcom_mt6771/blob/5ba79b000e56509dae238a647114ebbe1e32e3a2/arch/arm64/boot/dts/mediatek/k71v1_64_bsp.dts) and the phone's bootloader overlay under `mtk-lk-sink/pio` both identify GPIO155, low at initialization, high for GPS and low afterward. The active `consys@18070000` only has on/off states, and GPIO155 was unclaimed. The installed WMT configuration selects host control. The existing driver treats absent antenna states as success, so a successful channel open alone cannot prove antenna power.

The optional experiment below builds an **offline pair**. It targets the standard NT36672 tree only. Do not flash its build products. No boot image, bootloader overlay validation or hardware test is included.

```sh
bash firmware/gnss/antenna.sh /linux-6.18.58 /tmp/cosmo-gps-antenna
```

The script checks the compiled pin groups against a fresh baseline. Shared chip power transitions select on/off with the amplifier low. GPS selects on-gps with the amplifier high, then on with it low. Separate states prevent a GPS shutdown from disconnecting the Wi-Fi and Bluetooth bus or a chip shutdown from reselecting the active bus. The pinned WMT patch checks pinctrl errors and requests antenna shutdown on a failed GPS start. Build outputs include the following SHA-256 digests on the reference builder.

| Artifact | SHA-256 |
|---|---|
| antenna.dtb | 9024f224b6700d19576ba378090297cf7fd0bce0bb512e3a3821be9bc2668a72 |
| modules/common/wmt_drv.ko | deb8648f13c95d5330fcb07bd62c1bdbdbed8c3145a6337ba183b8b151d0f4f7 |

Keep the first temporary transport trial separate. The antenna variant requires its matching tree and a supervised boot with recovery available. Before considering it for release, verify amplifier shutdown, Wi-Fi and Bluetooth coexistence, suspend and resume, receiver protocol and a valid outdoor fix.

## Why a live WMT swap is unsafe

At the pinned 6.18 revision, [wmt_lib.c](https://github.com/atzandrew/cosmo-linux618/blob/9061f5583d5167af12fe541eef8074bf90a8a61b/kernel/delta/drivers/misc/mediatek-connectivity/common/common_main/core/wmt_lib.c) starts both mtk_wmtd and mtk_wmtd_worker. Both were present on the phone. The worker loops without checking for a stop after its wait. Deinitialization leaves that worker running and calls both osal_thread_stop and osal_thread_destroy on the main thread. [osal.c](https://github.com/atzandrew/cosmo-linux618/blob/9061f5583d5167af12fe541eef8074bf90a8a61b/kernel/delta/drivers/misc/mediatek-connectivity/common/common_main/linux/osal.c) calls kthread_stop in both paths without clearing the pointer in between. A zero module reference count would not rule out a worker accessing released memory.

A separate compile-only experiment is available with `bash firmware/gnss/build.sh /linux-6.18.58 /tmp/cosmo-wmt-review --shutdown-review`. It addresses both thread lifetimes, the UTC and worker timers, queued work and history buffers. The build checks the two additional imports, cancel_work_sync and flush_work, against the kernel symbol table. This patch has not been run on hardware. Other callbacks, error paths and subsystems still require review. It does not make the already running driver safe to unload.

## Reproducing GPS initialization without touching the receiver

The phone's Android vendor image includes a 32-bit mnld service, libmnl.so and gps.default.so. On the reference phone Linux ran that stack in a disposable Bubblewrap environment with isolated networking, an empty data tree, a private log socket and a virtual serial port. The test client requests initialization, start, stop and cleanup. It does not provide a position or access to the actual GPS device. The observer only counts output and reports selected startup markers. Read sizes are transport chunks, not protocol frame lengths.

Two fresh virtual serial runs each received 1,028 bytes from the daemon. The daemon reported both missing NVRAM initialization and an unknown chip. This establishes that the unconfigured Android stack **writes** during startup. It does not identify a valid sequence for MT6771 or establish that those bytes are safe to send. Do not replay them. Chip identification, calibration and the driver interface need independent validation before hardware transmission.

Build the test-only client with arm-none-eabi-gcc and binutils in a Linux environment. Only the small client and Python sources should be transferred to the Cosmo.

```sh
cd firmware/gnss/simulation
bash build.sh < client.c > sim-client
```

On the reference phone, run `python3 -I -B simulate.py ./sim-client` as the desktop user. The test expects Linux AArch32 compatibility, Bubblewrap, readelf, findmnt and read-only debugfs access via sudo to the phone's own unmounted Android system and vendor partitions. The stock library layout is specific to this device. Run only with trusted original firmware. The wrapper uses a private session directory in tmpfs and deletes it on exit. No vendor files are distributed here. Never run the client directly or connect the simulated port to hardware.
