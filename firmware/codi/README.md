# Cosmarchy • In Orbit

Experimental cover display firmware for the Cosmo Communicator. The cat, Cosmorca, clock, terrain and effects are drawn procedurally by the same C renderer in the demo and Cortex-M4 build. No image assets or floating point are required.

## Run locally

Run `sh preview.sh` with a C11 compiler and FFmpeg with libx264 on a little-endian host. It writes a 12-second movie in the parent directory. The demo uses synthetic time and battery frames and changes scenes every three seconds. Clock and battery values are illustrative.

Compile the renderer alone with `clang --target=arm-none-eabi -mcpu=cortex-m4 -mthumb -ffreestanding -Os -c codi.c -o codi.o`. The resulting object is not a flashable image.

## Integration

- Feed complete packets to accept_frame. It recognizes host-to-cover X!X! command 8 (local hour and minute) and 42 (battery percent and charging flag) from [cosmo-codi](https://github.com/atzandrew/gemini-debian/blob/main/overlay-cosmo/usr/local/sbin/cosmo-codi). Validate packet length before buffering. No serial port is opened. Keep one owner of the serial link.
- Call render with a valid initialized Status, scene and a 24 Hz tick. Use a single rendering task with an RGB565 buffer of 536 × 240 pixels (257,280 bytes). The buffer is caller-owned. No heap allocation. The caller selects CHARGE from the charging flag. MESSAGE is a local tap animation and SLEEP precedes timed blanking.
- On hardware, stop drawing and turn off the panel after a short sleep animation. Benchmark display bandwidth, power use and free SRAM before choosing a sustained frame rate. The preview runs on a computer.
- The STM32 application has been installed on the NT36672 reference unit. Android compatibility, sustained power and complete peripheral support remain open. See [CoDiOS notes](https://github.com/Cosmo-CoDiOS/CoDiOS/blob/c61caf86c745bda1d0a191e5f0c34f60d93f35bc/DESIGN_NOTES.md).

## On-device preview verified on Cosmarchy

The installed /usr/local/sbin/cosmo-cover uses session 1 and command 42 carries the percentage alone. For that session the parser preserves the charging flag provided separately. The upstream session 1234 embeds charging in bit 7. The included live.py reads the charging state from Linux power_supply and synthesizes session 1 packets from current values. It never opens ttyS1. Live time and battery are sampled once per run.

In a private working directory on Cosmarchy with GCC, Python and FFmpeg, run `bash live.sh > preview.mp4`. This compiles the helper as ./live and emits a four-second preview, leaving the installed service in control of the cover. This is an offline protocol replay on the Linux CPU, not an STM32 performance test.

## STM32 experiment

Starlight at [13904f6](https://github.com/atzandrew/starlight-codi/tree/13904f672c9ac769fce47b2728481b22c34e77cb) defines a 240 × 536 portrait panel. This revision uses that geometry and renders directly to the rotated RGB565 framebuffers. Run `bash test.sh` in the full Cosmarchy checkout to replay Linux messages through the MCU scheduler, then compare all 576 demo frames across both companions with the portrait versions under sanitizers. Keep the desktop preview separate from hardware tests.

Use a fresh clone of Starlight, check out the full commit above and initialize its pinned submodules. Run `python3 stm32/prepare.py /path/to/fresh/starlight` from this directory, then build there with `make` using arm-none-eabi GCC and newlib. The preparation script modifies that disposable checkout. The original cat build linked the vector table at 0x08080000, with 24,004 bytes of application flash, two 257,280-byte buffers and a 16 KiB stack reservation. The initial image appeared upside down on this unit. The second image reverses both pixel axes.

The development application receives time, battery and lid frames. Outside calls, tapping the awake companion triggers a wink and a floating pixel heart. Holding a finger down does not repeat the reaction. No notification content crosses the link. On wake, the board requests command 130 for the standard timeout and sends command 0x434f4449 with the four ASCII bytes ORBT and version byte 3. The Linux service answers that exact request with the same prefix, a one-byte charging flag and a big-endian 32-bit remaining lifetime in milliseconds, followed by a one-byte closed-lid flag and a companion byte (0 for Astro Cat, 1 for Cosmorca). The controller replies with PET and the applied byte. Version 2 requests omit the character and version 1 also omits the lid flag. The old battery packet remains unchanged. The stock controller never needs to understand this extension.

With the lid open, Linux refreshes every 20 seconds. Keepalives preserve the animation phase and touch effects. On battery, the service caps the deadline at the remaining part of 30 seconds. When charging, a missed connection causes the display to blank after 60 seconds without refresh. Touch does not extend an explicit host timeout. The last 2.5 seconds of a timed wake show the sleep scene. The UI stops polling touch when blank. The owner confirmed the 30-second timeout and wake on reconnect on the reference phone. The missed-refresh deadline and touch timing were checked in simulation.

The replay uses the service encoder and a mock panel. It ran on the Mac and the phone's Linux CPU. The test supplies the requests directly and does not exercise physical UART, DSI, I2C, or the bootloader. Original cat image SHA-256 was `d1af6c95f76e56c6491e2ad8cba93e1d8b9dc8a19891fec1d9ff2c650ba803d1`. The first load segment starts at 0x08080000.

## Right connector and wake input

In the reference V1.1.1.16 application, the command 144 dispatch around 0x080b0b28 calls the switch routine at 0x080bdca8. The GPIO base resolves to port C. Session 1 commands use two big-endian bytes. Types 2 and 1 both drive PC0 high. Type 0 drives PC0 low and then PC1 low. The code mirrors the observed pin initialization and 2 ms delay calls. This only covers the data switch. Linux manages the role and power supply. The original application's other internal state and transitions are not reproduced. Simulated GPIO tests check order and reject invalid command lengths, sessions and values.

The stock wake scan near 0x080bdffa reads button index zero. The input mask at 0x080cde1c is 0x2000 and the board initialization enables port C, suggesting PC13. Verify electrically. The new application reads this candidate input with no pull. It only handles a debounced press after an explicit closed-lid reply and release, and never asserts PA8 or resets on a long hold. Those stock behaviors require further board validation. The Linux PMIC input continues to handle open-lid actions.

Neither pin behavior has been tested on physical hardware running In Orbit. Before release, exercise a right-port peripheral in both orientations, HDMI attach and detach with EDID, lid and button combinations, active USB across suspend and repeated idle/wake cycles.

## Display and watchdog

On an idle transition the application sends zero brightness and DCS display-off (0x28). Wake uses display-on (0x29) then brightness. The reference application uses short packets without parameters near 0x080c2558 and 0x080c24e8. A blank panel is not proof of deep sleep. SysTick and the link remain active.

The independent watchdog starts after clock and serial setup and before the display. Its nominal timeout is eight seconds at 32 kHz LSI. Only main-loop progress feeds it. A display transfer busy for 500 ms latches a failure. If the IWDG reset flag survives the stock loader, the next boot skips the panel and touch and announces Cosmarchy-safe. Linux shows Controller recovery, refuses display overrides and reissues routing. The serial and routing code remain active. This fallback does not restore stock firmware. No physical watchdog reset has been induced. Verify reset flag retention, panel power after reset and recovery without a reboot loop on a bench unit.

## Stock recovery evidence

The reference unit returned V1.1.1.16 and R1.1.1.14 through command 2 after a command 1 query. Run `cosmarchy-cover status` to inspect the last startup result. Unknown means no recognized reply. The [Planet FOTA list](https://fota.planetcom.co.uk/stm32flash/cosmo_stm32_firmware_versions.txt) pairs these versions. Only the resource in the older [archive](https://github.com/Wenri/planet-pda-archive/tree/main/Cosmo) matches. The application came from the HTTP location specified in the HTTPS manifest. Sizes and MD5s matched the manifest. The SHA-256 hashes in `stm32/check_stock.py` pin the downloaded files for local integrity checks. They do not establish manufacturer signatures or prove that this unit can restore them.

Run `python3 stm32/check_stock.py /path/to/files V1.1.1.16 R1.1.1.14` after confirming both live versions. This checks sizes, hashes, vector ranges and embedded labels offline. Do not use the 1.1.1.14 application. Both matching files are in private storage on the development Mac, outside Git.

The receive-only rehearsal in `stm32/probe_cover.py` ran under a systemd sleep inhibitor with a separate service restart fallback. It temporarily stops the cover service and resets the controller, so it interrupts the display and can interrupt the right connector. It is specific to this reference setup. The GPIO mapping was cross-checked against the [vendor device tree](https://github.com/planet-community/android_kernel_planetcom_mt6771/blob/5ba79b000e56509dae238a647114ebbe1e32e3a2/arch/arm64/boot/dts/mediatek/aeon_gpio.dtsi). With ttyS1 open read-only at 230400, the phone returned an 876-byte IAP 1.0.0 banner with internal and external flash options and an execute option. No menu selection or application command was sent during the probe. Normal reset restored both version strings and the USB route request. The selector returned to input mode.

`stm32/transport.py` models the application transfer with a strict acknowledgement policy. It has no serial adapter or menu selector. The [Gemian updater](https://github.com/gemian/codi-app/blob/d35152afe434c45daf8d9cc794049799f5a2fc3c/codi-app/xmodem/__init__.py) handles additional response variants and a different end sequence. The phone uses a separate receiver-paced adapter in `stm32/iap.py`. The offline receiver rebuilt all 24 candidate blocks and 1,164 stock blocks byte for byte. Tests cover block number wrap, rejection, cancellation, ambiguous replies, padding, and missing completion acknowledgement. Never use the model as evidence that the phone accepted an image.

## Supervised trial on the reference unit

The real bootloader returned its programming success message with the expected name and byte length for all three completed writes below. These are source image hashes. The bootloader did not provide a flash readback.

| Application | Bytes | Result |
| --- | ---: | --- |
| Planet V1.1.1.16 | 1,191,137 | Restored from an incomplete write, 1,164 acknowledged blocks. Reported original resource R1.1.1.14 twice |
| In Orbit, first orientation | 24,012 | 24 acknowledged blocks. Visible image rotated 180 degrees |
| In Orbit, reversed axes | 24,004 | 24 acknowledged blocks. Reported Cosmarchy-dev twice on charging power |
| In Orbit, Astro Cat and Cosmorca | 26,076 | 26 blocks acknowledged. Both character selections confirmed on the reference controller |

The loader uses 230400 baud. Two attempts without per-block pacing exhausted retries at blocks 71 and 981. The second stopped in IAP and Linux kept the normal serial owner stopped. Waiting for the loader's C before every subsequent block completed stock in 12 minutes 32 seconds including boot checks, then both development builds. Do not use fast mode. The empty resource label in development means that In Orbit renders procedurally. The external resource was never selected for writing.

The phone-side `stm32/reference_trial.py` is restricted to this installation. It checks the root-owned bundle, board, kernel, power, role, image hashes and receipt from the stock restore. It uses one UART owner and runs under a sleep and shutdown inhibitor. Do not run a second transfer while a unit is active. The automatic fallback is limited to detected failures and cannot guarantee recovery after power loss. A manual stock rollback from the trial erases the trial application. Use the reference notes only for that unit.

**Experimental status.** The restore path works on the reference unit. Hardware validation remains incomplete for power management, watchdog recovery, USB, HDMI and Android compatibility. No binary or stock image is distributed.


## Choosing a companion

Run `sh preview.sh` for Cosmorca or `sh preview.sh cat` for Astro Cat.
Run `bash atlas.sh` to regenerate both Home sprite sheets from the panel renderer with FFmpeg.
Home uses 12 columns of 192-pixel frames. Both characters share four mood rows.
Cosmorca adds rows 5–8 for the dive and tail flick, 9–10 for the fountain
and 11 for petting hearts. Home starts a dive after 5–9 seconds of visibility,
then alternates moves with 10–18 seconds of bobbing between them. Hiding Home,
chatting, petting or a low battery interrupts the longer moves.
These extra animations run entirely in Home. Updating them requires no controller flash.

Choose Astro Cat or Cosmorca under Cover in the right toolbar. Home follows that selection.
Tap the character to ask a question or hold to pet. Home requires the existing
Cosmo Home helpers for notes, calendar and chat. Install the updated Linux service,
CLI and JSON bridge together before enabling the new firmware. Use
`cosmarchy-cover status` to compare `companion` with `applied` when the cover is on.
The service saves the selection in `/var/lib/cosmarchy/cover/companion` and
replays it on wake. A dark cover stays dark. Cosmorca is the default when no valid selection is saved. An explicit Astro Cat choice survives restarts.
Older controllers keep their original controls with switching disabled.
The reference recovery bundle is specific to the tested device.

## Call overlay

The call build advertises command 0x43414c4c with the two bytes V2 on display refresh. Only after that handshake does the Linux cover daemon send session 1 updates with a seven-byte header. The first byte selects idle (0), incoming (1), connected (2) or outgoing (3). A big-endian 32-bit nonzero state token and 16-bit elapsed seconds follow. A zero state clears the overlay. The normal cover timeout continues underneath it.

The screen sends back the current token and an action byte, 1 for answer or 2 for decline or end. Both the host and phone worker check the token. A held contact at transition must release before input is armed. Two short taps answer an incoming call. A continuous 1.2-second hold declines an incoming call. Ending an active call requires a tap followed by a hold. Gestures are sent once per state, and an overlay with no update expires after four seconds. V1 controllers receive only the header. For V2, incoming frames can append an optional plus sign and 1–15 ASCII digits, or P for private. Missing or malformed identity shows UNKNOWN. The controller clears the identity on expiry or a state change.

See [hardware verification and limits](../../docs/firmware.md#phone-and-cover-controls).

### Guarded handset gesture

The reference controller accepted all 28 blocks of the 28,376-byte application and passed both startup checks. Its SHA-256 is `151b196767b5c49775d26a0067d29065d63cdabcc6230b802be477d07592eb74`. The previous V2 image used hold anywhere to hang up. Both versions use double tap to answer and hold to decline an incoming call. When dialing or connected, tap for 40–350 ms, lift for 70–650 ms, then hold near that spot for 1.2 seconds to end. A continuous press by itself, an invalid touch reading, a second finger, a slide beyond 56 pixels on either axis or a new call token cancels the sequence.

![Simulated active call with the tap then hold instruction](../../docs/images/cover-guard.png)

### Companion wink

![Cosmorca winks and sends up a heart on tap](../../docs/images/cover-wink.gif)

A tap while awake starts a one-second local reaction. The clock and charging status keep updating. Calls take priority and use the guarded gestures above.

Two clean builds produced the same 28,560-byte application with SHA-256 `e212ec809dcb5fa154c1cbc3a62a8bef52132cc592df762f90fb0c9153c7c432`. The reference controller acknowledged 28 blocks and passed both startup checks. The animation above comes from the renderer.
