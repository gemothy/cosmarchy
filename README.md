<h1 align="center">
  <img src="docs/images/cosmarchy.png" alt="Cosmarchy — Linux on the Cosmo" width="960">
</h1>

<p align="center">
  <strong>A pocket Linux desktop for the Planet Computers Cosmo Communicator</strong><br>
  Omarchy on Arch Linux ARM, with stock Android one boot away.
</p>

<p align="center">
  <a href="#meet-the-companions">Meet the companions</a> ·
  <a href="#hardware-compatibility">Check your panel</a> ·
  <a href="docs/desktop-setup.md">Desktop setup</a> ·
  <a href="CONTRIBUTING.md">Contribute</a>
</p>

Welcome! Cosmarchy brings [Omarchy](https://omarchy.org) to the Cosmo’s six-inch screen, physical keyboard and little outside display. Here you’ll find the desktop configuration, device services and firmware experiments that run on one Cosmo.

> **Early hardware preview.** This repository contains source and setup notes. There’s no ready-to-flash image or complete installer yet. Check [hardware compatibility](#hardware-compatibility) and [backup requirements](#before-you-flash-anything) before making changes to a phone.

## Meet the companions

**Cosmorca**, the default companion, dives under the waves and comes back with a splash. **Astro Cat** waves from orbit. Pick a companion once and it follows you from Home to the cover.

<p align="center">
  <a href="docs/images/cosmorca.gif"><img src="docs/images/cosmorca.gif" alt="Cosmorca surfacing beside the clock on the cover display" width="49%"></a>
  <a href="docs/images/cat.gif"><img src="docs/images/cat.gif" alt="Astro Cat waving beside the clock on the cover display" width="49%"></a>
</p>

*These cover previews use the [In Orbit renderer](firmware/codi/README.md) with sample time, battery and message data.*

- **On Home**, tap your companion to ask a question or press and hold to pet it.
- **Privacy mode** in the right toolbar blocks radios for the current Linux boot. Tap twice to confirm and wait for **Radios blocked**. [How it works and what it cannot prevent](docs/privacy.md).
- **In the right toolbar**, hold **Cover display** to switch companions or change the power policy. With the lid open, **Auto** stays lit on external power and times out after 30 seconds on battery.

<details>
<summary>See the cover controls on the Cosmo</summary>

![Quick Settings showing the Auto power policy and Cosmorca selected for Home and the cover](docs/images/cover-controls.png)

</details>

### Try it without a phone

With a C11 compiler and FFmpeg with libx264, run either command from the repository root. Each writes a 12-second preview to `firmware/codi.mp4` on your computer.

```sh
sh firmware/codi/preview.sh       # Cosmorca
sh firmware/codi/preview.sh cat   # Astro Cat
```

To help out, try a [host-side test](CONTRIBUTING.md#checks-without-a-phone) or share a redacted hardware report. We’d especially like to hear from owners of the SSD2092 variant.

## Hardware compatibility

| Hardware | Evidence |
|---|---|
| NT36672 | One device booted Linux with the MD1 node. LTE data, Wi-Fi fallback, offline SIM checks, the cover and s2idle resume were tested. |
| SSD2092 | Untested with this configuration. Do not apply the NT36672 boot recipe. |
| Other builds | The recovery scripts require private reference files. No general installer is provided. |

### The reference unit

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

## Firmware and modem experiments

[In Orbit](firmware/codi/README.md) runs on the cover’s STM32 controller. It leaves the original external resources intact. The **Mobile data & SIMs** panel keeps physical SIM and eSIM inventory offline. A separate switch starts an experimental LTE session for Lucky Mobile. See the [build, recovery and test notes](docs/firmware.md) for the NT36672 Linux slot, cover controls and modem results.

The experiment uses [Yang’s MD1 driver](https://github.com/yangzepa/cosmo-linux618/tree/cc03e07b5be3d1e756fa98dbf076eeb9add35590/modem/cosmo-md1) and [device tree work](https://github.com/yangzepa/cosmo-linux618/tree/8cb09849fd805256edc995884190a6cb102b6387). Cosmarchy adds repeat-start handling for offline checks, an lpac adapter and NT36672 hardware results. See [the upstream discussion](https://github.com/atzandrew/cosmo-linux618/pull/5).

<details>
<summary>See the optional LTE controls</summary>

![Mobile data off with separate offline physical SIM and eSIM checks](docs/images/mobile-data.png)

</details>

### Add an eSIM

Open **Mobile data & SIMs → Add eSIM** in the right toolbar. Scan a QR image or enter a carrier code. Review the server before confirming. The [experimental installer](firmware/esim/README.md) leaves new profiles disabled. Live provisioning and camera scanning are unverified. Phone and data still use the physical SIM.

<details>
<summary>See the setup and review screens</summary>

![Enter an activation code or read a QR image](docs/images/esim-setup.png)

![Review a fictional carrier server before download](docs/images/esim-review.png)

</details>

### Phone

The experimental [Phone panel](docs/firmware.md#phone-and-cover-controls) supports touch and keyboard dialing. For handset calls, close the lid and listen at the slits beside CODI at the Enter-key end. On CODI, double-tap to answer or hold to decline. During a call, tap once, lift briefly and hold the same spot for 1.2 seconds to end. The mic connects only on an active call. A caller heard Lucky Mobile’s automated greeting clearly. Outgoing microphone audio still needs confirmation. With Linux awake and Phone running, a live incoming call opened the phone panel with the toolbar closed and connected both audio streams. The caller ID update displays the incoming number on both screens while ringing, including when the lid is closed. Anyone nearby can see the cover. The previews use a fictional number.

<details>
<summary>See the dialer and incoming call screen</summary>

![Phone keypad and offline status](docs/images/phone.png)

![Simulated incoming number on the inside screen](docs/images/phone-incoming.png)

![Connected handset with microphone indicator](docs/images/handset.png)

![Cover preview with double-tap to answer and hold to decline](docs/images/cover-incoming.png)

</details>

## Remaining Linux limitations

- The modem supports offline physical SIM and eSIM inventory on this unit. An activated Lucky Mobile physical SIM passed a brief desktop HTTPS test with Wi-Fi disabled. Sustained use, other carriers, incoming calls during deep sleep, SMS and eSIM downloads remain unverified. Keep Wi-Fi or a hotspot available.
- [GPS bring-up](firmware/gnss/README.md) has an experimental driver candidate. No verified location fix, rear camera, NFC or fingerprint reader.
- Wi-Fi is off during sleep and no WPA3-only networks.

See the [cosmo-linux618 README](https://github.com/atzandrew/cosmo-linux618) for upstream hardware status.

## Known issues on the reference unit

- **Charging stops on a USB PD PPS charger.** Seconds after fast charging starts,
  the port detaches and the battery drains while plugged in. A workaround that
  needs no kernel rebuild is described in [docs/charging.md](docs/charging.md).

## Repository guide

| Path | Contents |
|---|---|
| [`firmware/`](firmware/) | In Orbit renderer and controller sources, experimental MD1 integration and offline helpers |
| [`services/`](services/) | Reference systemd units, charging clamp, power, Wi-Fi, sleep and cover helpers |
| [`config/`](config/) | Omarchy settings for the 6-inch screen and the Cosmo keyboard |
| [`docs/`](docs/) | Investigations and findings |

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
