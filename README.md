# Cosmarchy

Omarchy on the Planet Computers Cosmo Communicator, dual-booting with stock Android.

This repo collects what one owner needed, beyond the upstream projects, to run
[Omarchy](https://omarchy.org) on a Cosmo: the install recipe, device-specific
services and configuration, and notes on problems found along the way. It does not
contain a kernel or a system image. Those come from the projects listed under
[Built on](#built-on).

**Status: early.** One unit runs this setup. The install recipe is not written up
yet, and nothing here has been tested on a second device.

## The reference unit

| | |
|---|---|
| Device | Cosmo Communicator, 6 GB / 128 GB, Japanese Kana + QWERTY keyboard |
| Screen | Novatek NT36672 (`NT36672 id = 0x80, id1=0x70`) |
| Desktop | Omarchy 4.6.0 on Arch Linux ARM |
| Kernel | `6.18.58-cosmo`, built from cosmo-linux618 |
| Boot | Planet multiboot: Android in `boot`, Linux kernel in the `DEBIAN_KDE` slot, bootloader locked |
| Android | Kept as the second boot option, for calls and mobile data |

The Cosmo shipped with two different screens. Check which one you have before
anything else: see the cosmo-linux618
[install guide](https://github.com/atzandrew/cosmo-linux618/blob/main/docs/install.md).

## Hardware compatibility

| Hardware | Evidence |
|---|---|
| NT36672 | One device booted Linux with the MD1 node. Offline SIM checks, the cover and s2idle resume were tested. |
| SSD2092 | Untested with this configuration. Do not apply the NT36672 boot recipe. |
| Other builds | The recovery scripts require private reference files. No general installer is provided. |

[Contributions](CONTRIBUTING.md) are welcome. A redacted hardware report or a host-side test helps even if you never flash a device.

## Reference firmware experiment

[Build, recovery and test notes](docs/firmware.md) cover the NT36672 Linux slot, offline physical SIM and eSIM checks, firewall modules and the open-lid cover controls. The reference phone runs [In Orbit](firmware/codi/README.md), an experimental STM32 application. Cosmorca is the default companion. Hold **Cover display** in the right toolbar to choose Cosmorca or Astro Cat for both Home and the cover, or to change the power policy. The original external resources remain intact. The **SIM & eSIM** cards run offline checks only.

The experiment uses [Yang’s MD1 driver](https://github.com/yangzepa/cosmo-linux618/tree/cc03e07b5be3d1e756fa98dbf076eeb9add35590/modem/cosmo-md1) and [device tree work](https://github.com/yangzepa/cosmo-linux618/tree/8cb09849fd805256edc995884190a6cb102b6387). Cosmarchy adds repeat-start handling for offline checks, an lpac adapter and NT36672 hardware results. See [the upstream discussion](https://github.com/atzandrew/cosmo-linux618/pull/5).

## Remaining Linux limitations

- The modem supports offline physical SIM and eSIM inventory on this unit. A single radio test with an unactivated physical SIM detected signal and registration was denied. Carrier service, calls, SMS and mobile data remain unverified. Use Wi-Fi or a hotspot.
- No GPS, rear camera, NFC or fingerprint reader.
- Wi-Fi is off during sleep and no WPA3-only networks.

See the cosmo-linux618 README for the current list.

## Known issues on the reference unit

- **Charging stops on a USB PD PPS charger.** Seconds after fast charging starts,
  the port detaches and the battery drains while plugged in. A workaround that
  needs no kernel rebuild is described in [docs/charging.md](docs/charging.md).

## Repository guide

| Path | Contents |
|---|---|
| `firmware/` | In Orbit renderer and controller sources, experimental MD1 integration and offline helpers |
| `services/` | Reference systemd units, charging clamp, power, Wi-Fi, sleep and cover helpers |
| `config/` | Omarchy settings for the 6-inch screen and the Cosmo keyboard |
| `docs/` | Investigations and findings |

## Before you flash anything

- Take a full partition backup with `mtkclient` and copy it off the computer. The
  `nvdata`, `nvram` and `proinfo` partitions hold the phone's identity and radio
  calibration and cannot be recreated.
- Never publish that backup, or a system image built from your phone. They contain
  your IMEI, MAC address and Wi-Fi calibration.

## Built on

- [atzandrew/cosmo-linux618](https://github.com/atzandrew/cosmo-linux618): mainline
  Linux 6.18 for the Cosmo. Kernel fixes found here are reported there.
- [alexisraitano-myffu/omarchy-arm](https://github.com/alexisraitano-myffu/omarchy-arm)
  (`arm64` branch): the Omarchy ARM installer used on the reference unit.
- [planet-community/pennyos](https://github.com/planet-community/pennyos): worked
  out how Planet's multiboot bootloader loads a mainline kernel next to Android.
- [Omarchy](https://github.com/basecamp/omarchy).
