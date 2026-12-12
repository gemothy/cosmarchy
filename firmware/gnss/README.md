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

## Next hardware check

A supervised trial needs a working left USB link, the original WMT module and recovery access. Changing WMT interrupts Wi-Fi and Bluetooth. Do not replace the installed driver or force a module unload. First verify the receiver with a temporary build, then restore normal wireless operation and check both radios. A hang may require a physical reboot.

The adapter exposes /dev/cosmo-gnss only when loaded. This avoids gpsd auto-opening a GNSS class device before the protocol is identified. The probe briefly permits a single privileged open, then closes access again. It reads in memory, counts checksum-valid NMEA sentence types, malformed checksums and candidate binary sync words, then closes the device to shut down GPS. It never prints coordinates, raw frames or satellite IDs. A sync pattern alone cannot identify the protocol. A receiver fix flag is not a test of location accuracy. No GPS transmit, calibration or proprietary initialization sequence is implemented.
