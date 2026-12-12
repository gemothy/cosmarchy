# Cosmo Linux and SD encryption plan

**Planning only · 12 December 2026.** Neither volume is encrypted. No volume conversion, key creation, boot image change or new vault was performed.

## What is on this phone

| Target | Current layout | Intended protection |
|---|---|---|
| Internal Linux | 60,000,000,512 bytes, ext4 on mmcblk0p43, about 17.3 GiB used | LUKS2 around a restored Linux filesystem, unlocked locally before root mount |
| Removable SD | 128,176,881,664 bytes, ext4 on mmcblk1p1, about 0.61 GiB used | Independent LUKS2 volume, manual unlock after login, optional at boot |
| Linux boot slot | DEBIAN_KDE, 32 MiB Android-format image, 8,221,518-byte kernel and 990,138-byte compressed ramdisk | Keep bootable and verify its integrity separately |
| Swap | zram0 at inspection | Keep swap in memory. Check for new disk swap, hibernation and crash dumps before release. |

Device names are observations only. Identify the live device again by its partition layout, size, mount and filesystem identifiers before doing anything destructive. Keep identifiers out of the public repository.

The running kernel is 6.18.58-cosmo. The boot-slot ramdisk contains BusyBox and lacks cryptsetup and dm-crypt.ko. The separate 53 MiB /boot/initramfs-linux.img includes modules for 7.3.8-1-aarch64-ARCH and exceeds the slot size. Do not flash it. The running kernel has dm-crypt as a module and advertises xts(aes). A cryptsetup benchmark could not exercise AES-XTS. Treat actual encrypted I/O as unverified until a disposable test volume passes.

## Migration and recovery gates

1. **Make independent backups.** Use separate, encrypted external storage, never the SD card being migrated. Allow at least 256 GB for raw copies of both target partitions, the original boot slot, partition layout and verification records. Keep a second independent copy of irreplaceable files. Use an offline environment for consistent images. Preserve ownership, modes, ACLs, extended attributes, hard links and application data. Verify hashes, then restore to spare media and compare files. Keep one recovery copy disconnected.
2. **Rehearse unlocking.** Build a small initramfs for the exact kernel with cryptsetup, its dependencies, device mapper, AES-XTS support, storage drivers and the Cosmo keyboard and console drivers. Use a disposable encrypted image or spare card. Verify local keyboard input, screen rotation, mistaken passphrase handling and recovery-key unlock without relying on Wi-Fi, SSH or the internal root. Measure unlock time and memory pressure on this device before choosing Argon2id parameters.
3. **Prove the rescue path.** Check the complete packed image fits the Linux slot and preserves the bootloader contract. First test an early unlock prompt that still boots the original plaintext system. Demonstrate restoring the original boot image from outside Linux and mounting encrypted test media in recovery. Once Linux is encrypted, the original boot image alone cannot unlock it.
4. **Migrate the SD card first, with separate approval.** Unmount and confirm the target from recovery. Use a fresh LUKS2 container and restore a verified filesystem backup. Choose a unique passphrase and a separate high-entropy recovery key. Use an explicit manual unlock and optional mount so a missing or locked SD card cannot prevent boot. Prevent applications silently writing to the underlying mount directory. Test boot with the card absent, unlock, safe eject, reinsertion and readback.
5. **Migrate Linux only after SD validation and fresh approval.** From recovery, build a new LUKS2 volume on the verified Linux root target and restore the filesystem into the unlocked mapping. Update the early root mapping and mount configuration. Preserve Android, modem calibration, bootloader, cover resources and other partitions. Keep passphrases and recovery secrets off the boot partition. Test two cold boots, shutdown, suspend, resume, storage permissions, USB access and radio controls. Verify both recovery keys from outside the installed OS.
6. **Prepare for loss and rollback.** Keep current LUKS header backups encrypted offline, separate from recovery keys. A header backup and a matching old passphrase can still unlock the data. Refresh backups after key changes. If unlock or verification fails, stop and use the verified external restore path. Keep the old backups until both filesystems and the rescue process pass.

## Limits

Encryption protects data at rest while locked. A running, unlocked system exposes mounted files to privileged software. Suspend can leave keys in memory. Shut down for theft protection. The boot image and bootloader remain separate trust concerns. Verify the boot chain before relying on it against tampering. Reformatting flash does not guarantee erasure of old plaintext from remapped cells.

References include the [kernel dm-crypt documentation](https://docs.kernel.org/admin-guide/device-mapper/dm-crypt.html), [cryptsetup header backup guidance](https://man7.org/linux/man-pages/man8/cryptsetup-luksHeaderBackup.8.html) and [systemd crypttab options](https://man.archlinux.org/man/crypttab.5.en).
