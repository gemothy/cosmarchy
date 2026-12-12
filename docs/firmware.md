# Cosmarchy firmware • NT36672 reference unit • 12 December 2026

The reference unit runs Omarchy on 6.18.58-cosmo. Linux booted three times with the new MD1 node. The kernel executable, command line, initramfs, overlay partition and Android boot slot were left intact. The owner subsequently booted Android and confirmed LTE signal on the activated SIM. This is an experimental single-device build.

Recovery paths below are examples. The private directories and original images are specific to the reference phone. The published scripts use descriptive directory names and retain the reference hash checks. They will not work on a fresh installation. Keep your own backup locations private.

## Right toolbar

Open the existing Quick Settings widget. Tap **Cover display** to toggle it. Hold the tile or tap its arrow for **Auto**, **Wake**, **Keep on** and **Turn off**. Wake starts the automatic timer again. With In Orbit running and the lid open, the tile shows **Waking…** until the controller requests its display settings and Linux sends a reply. After three seconds without that exchange, or 30 seconds without a refresh, it shows **No reply · try Wake**. The controls remain available. This checks communication only. The controller cannot confirm visible brightness. Stock firmware continues to show the requested state. Charging, manual off and the unplugged timer were checked on the reference phone.

Open **Mobile data & SIMs** (or **SIM & eSIM** without the LTE service) and tap Physical SIM or eSIM for an offline check. Opening the menu reads local status and never powers up MD1. Results stay in the panel until refreshed or the shell restarts. Both physical SIM readiness and read-only eUICC inventory were verified. These checks do not confirm carrier service.

The reference install maps config/omarchy/plugins/cosmo.toggles to ~/.config/omarchy/plugins/cosmo.toggles and installs cosmo-toggles and cosmo-device-status from config/omarchy into ~/.local/bin as executables. It reuses the existing shell.json widget placement and theme. It requires the cover daemon and CLI. Offline checks require noninteractive access to the installed root-owned radio wrapper. The original panel and toggle script are backed up on this unit under ~/.config/omarchy/backups/firmware-EXAMPLE. Restore those two files and run `omarchy-restart-shell` to revert the UI.

## Controls on the phone

| Command | Effect |
| --- | --- |
| `cosmarchy-cover` | Current policy, requested state, charging, age of the last complete controller frame and In Orbit link status |
| `cosmarchy-cover auto` | While open, stay lit when charging. On battery, light for 30 seconds on opening, waking or unplugging |
| `cosmarchy-cover toggle` | Switch off or return to automatic mode |
| `cosmarchy-cover on` or `cosmarchy-cover off` | Override until the next lid cycle, resume or service restart |
| `cosmarchy-port` | Read the current USB role, adapter selection, requested route and HDMI connector state |
| `sudo cosmarchy-radio sim` | Start MD1 offline, check physical SIM readiness and shut down |
| `sudo cosmarchy-radio esim` | Read the embedded chip and count profiles by class and state offline, then shut down |

With the lid open the service listens for KEY_PROG1 on mtk-pmic-keys and KEY_PROG3 on gpio-keys. While charging, use the same button next to the cover screen for both presses. The owner confirmed that pressing the first button again wakes the cat. Linux recorded KEY_PROG1 for wake, off and wake in sequence. During the two-button test the second press produced no Linux event and the GPIO11 interrupt count stayed at zero. Use Wake in the toolbar if needed. On battery it wakes the screen and restarts the timeout, or cancels a manual Keep on request. The daemon ignores key repeat and release events. A simultaneous toolbar status poll preserves the press. Fingerprint scanning is separate and unsupported. The previous daemon and menu are backed up in a private backup directory on this phone. The daemon owns ttyS1 exclusively. It sends a timer refresh every 20 seconds while the open-lid display is requested. Closed-lid wake and system sleep hooks remain separate. A full battery counts as charging when a supply is online. The service does not measure emitted light.

With the lid open, the owner observed the cover go dark about 30 seconds after unplugging and light up again on reconnect. The journal recorded 29.93 seconds from the battery transition request to off, then a new on request 9.63 seconds later. USB networking reconnected and the cover daemon had zero automatic restarts. With external power connected, the owner observed the cover go dark after about 30 seconds with the lid closed and wake on reopening. The existing /etc/systemd/logind.conf.d/30-lid-external-power.conf sets HandleLidSwitchExternalPower=ignore. The kernel suspend count stayed at zero during this test. The right port enumerated a four-port hub. The downstream stick and HDMI output remain unverified. The STM32 now runs In Orbit, documented in firmware/codi. The first build appeared upside down. Both pixel axes were reversed and the corrected astronaut cat build was flashed. A clean rebuild reproduced the 24,004-byte binary and its SHA-256 below.

The link check applies only while In Orbit is requested on with the lid open. Off and closed-lid states do not require periodic traffic. The previous daemon and Quick Settings bridge are saved in a private backup directory as previous and previous-ui.

### Suspend and resume

The Linux cover service checks the sleep marker before starting the lid handshake and before resetting an unresponsive controller. If the system starts suspending mid-handshake, the service skips the reset. The pre-change service is stored in a private backup directory on the reference phone.

The battery lid test on 11 December passed. The kernel logged suspend entry and exit after 80 seconds in s2idle, with one success and zero failures this boot. The panel guard reported both bias rails off. The owner saw both screens return. Wi-Fi reconnected, the USB gadget returned in device mode, and the same cover process resumed Auto with fresh controller replies. Both offline SIM checks then passed using the cached LK table, with all six calibration checksums unchanged after each run. The short test cannot establish overnight power consumption.

Keep the reference sleep policy in services/device/etc/systemd/sleep.conf.d. The kernel initially showed deep selected, but systemd applies MemorySleepMode=s2idle at suspend. The existing phone configuration warns of hangs on deep resume. We left it unchanged and did not test deep. The neighboring logind.conf.d files mirror the actual power button handling, lock delay and external-power lid policy. Compare with any distribution-provided settings before restoring them.

After this cycle the Wi-Fi sleep hook was updated to restore Wi-Fi only if it was enabled before sleep and the hook successfully turned it off. The old hook always enabled Wi-Fi on resume. Isolated tests passed on the Mac and phone for enabled, disabled, unknown and error states. In a second physical s2idle cycle lasting 94 seconds, the owner and NetworkManager both confirmed Wi-Fi stayed disabled. Both screens returned, the restore marker was absent, and the same cover process reported a responsive In Orbit link. The kernel reported two successes and zero failures for the boot. Wi-Fi was then restored to its enabled pretest state and reconnected. The enabled branch of the new hook has only been tested in isolation. The original is in a private backup directory.

To test sleep, save work, unplug power and close the lid for at least 45 seconds. Reopen, reconnect power and allow one refresh cycle. Run `sudo bash services/device/check-reference.sh --after-sleep`. The extra checks cover the whole boot. Compare the suspend count with the previous reading and inspect `sudo journalctl -b -u systemd-suspend -u cosmo-cover` and `sudo journalctl -b -k -g 'PM: suspend|sleep-guard'` for the specific cycle. Confirm both displays visually.

## Modem results

Initial bring-up bound the driver to 10014000.modem, verified the live bootloader table and shared memory, and exposed WWAN AT, the CCCI file service and ccmni0. The installed inventory path now skips the network stage. It requires the HS2 handshake, checks that allow_net and cldma_early are disabled and refuses a visible ccmni interface. Both physical and embedded SIM checks passed in this configuration. The previous helpers are in a private backup directory. Both SIM checks verified flight mode. A physical SIM reported READY. The eUICC returned a 32-digit EID and its profile list. Identifiers and profile details are excluded. After the third Linux boot, the SIM check used live LK data and the next eSIM check used the RAM copy. Both passed. A separate SIM check received SIGTERM after confirming flight mode. It shut down cleanly and a retry through the Quick Settings helper returned Ready. After each check MD1 was idle and the six original calibration partition checksums matched. No profile was changed. Nothing automatically powers the modem on at login.

The first start overwrites the live LK table. Before powering up, offline.py keeps the validated table in a private directory on /run, temporarily exposing it to the module firmware loader on subsequent starts. The driver revalidates it. The cache is never reused across boots. Use the provided wrapper for the first start. MediaTek returns a bare logical channel number. The transport batches fragmented serial writes, normalizes the reply for lpac and limits the helper to chip information and profile inventory.

The offline helper refuses to start when MD1 is loaded but its state cannot be read. It accepts a physical SIM status only after a successful command. The eSIM bridge validates each command against the lpac serial format, including the channel range and hexadecimal payload length. The updated pair passed both inventory checks in flight mode. The replaced helpers are in a private backup directory on this phone.

### One supervised radio observation

On 11 December the owner authorized one observation with an unactivated physical SIM. The isolated helper verified the AT-only configuration and flight mode before briefly enabling radio reception and registration. Both CEREG and CREG went from 2 (searching) to 3 (registration denied). CSQ changed from unknown to 11 and then 12. This confirms a signal reading. It does not identify the network or establish why registration failed. There was no APN setup, Linux cellular interface, data session request, call, text or eSIM change. Those inventory actions remain offline.

The five-second wait for the final flight-mode response timed out. The separate shutdown path ran and the kernel logged a requested power-off. The observation unit exited with an error after 32.7 seconds total. MD1 returned to idle, both data flags were disabled, the AT port disappeared and all six calibration checksums matched. A subsequent normal offline physical SIM check independently confirmed flight mode, SIM readiness, unchanged calibration and idle shutdown. This was a separate modem start. The original transition to flight mode remains unconfirmed.

Keep the lid open during diagnostics. The helper inhibits sleep and refuses a busy modem. It is incompatible with a concurrent ModemManager session. Two-way voice audio, texts, IMS, emergency calling and profile provisioning remain unverified. Do not rely on this build for phone service.

## Experimental mobile data

On 12 December an activated Lucky Mobile physical SIM registered on the home network under Linux. CEREG and CREG changed from 2 to 1. The modem assigned an IPv4 address. The only route in a separate network namespace led to 1.1.1.1 through ccmni0. Ping received a reply and a TCP handshake on port 443 succeeded. Flight mode was confirmed, MD1 returned to idle and six calibration hashes matched.

Two preceding attempts with the network stage disabled returned registration denied, including one with the same APN. Both flight-mode commands timed out before hardware shutdown. The working trial started the network stage **after HS2 and before registration**. This is a reproducible sequence to investigate, with no established cause for the earlier rejections.

### Using the switch

1. Use an activated physical Lucky Mobile SIM. This build sets the [Lucky Mobile APN](https://www.luckymobile.ca/support/phone/access-point-name) to `connect` in a temporary Linux modem working copy. No eSIM profile is selected or modified.
2. Open **Mobile data & SIMs** from the right toolbar. Tap **Turn on mobile data**, then confirm within eight seconds. Apps may use paid data. The panel reports the raw CSQ reading and total interface bytes for this session in decimal MB. Your carrier’s accounting can differ.
3. Turn data off before running either offline check. The systemd unit also conflicts with sleep and does not start at boot. After sleep or a connection drop, start a fresh session manually.

The desktop route uses metric 1050, behind the reference Wi-Fi route at 600. DNS stays with the existing desktop resolver. A virtual-link test on the Cosmo verified route selection, fallback, Wi-Fi recovery and teardown on a simulated roaming indication. The service requires home registration and stops on observed registration loss. This does not guarantee protection from roaming charges. A follow-up live test passed a DNS query and HTTPS HEAD in the isolated namespace. With the desktop service running, Wi-Fi initially had priority. Disabling Wi-Fi moved the IPv4 route to ccmni0. The desktop resolved example.org and received HTTP 200 over HTTPS. The interface counted 8,081 bytes at the sample point. This is not a billing total. Restoring Wi-Fi returned traffic to wlan0 while the cellular service was still active. The session then shut down with flight mode verified and six unchanged calibration checksums. Long sessions and other carriers remain untested.

### Reference integration

The cellular helper and updated offline helper live beside `cosmo-lte` in the private MD1 directory. They share the modem lock, volatile boot metadata, SIM readiness checks and shutdown path. The static unit in `services/device/etc/systemd/system` runs the desktop mode. Install the matching `cosmo-device-status` and `cosmo.toggles/Panel.qml` together. The reference user already has permission to start and stop the unit. Opening the panel requires no elevated permissions.

Use `sudo bash services/device/tests/route-cellular.sh` on the configured reference system for the virtual-link test. It does not access the modem. A separate probe for live DNS and HTTPS uses paid data and requires explicit consent. Run only with the desktop session off, the lid open and the modem idle.

```sh
sudo systemd-run --quiet --wait --collect --pipe --unit=cosmarchy-cellular-probe \
  -p RuntimeDirectory=cosmarchy-cellular-probe \
  systemd-inhibit --what=sleep --mode=block --why=LTE-test \
  /usr/bin/python3 -I -B /var/lib/cosmarchy/md1/cellular.py probe
```

### Sleep ordering

Run `sudo bash services/device/tests/sleep-cellular.sh` on the reference phone. The test checks the installed service’s ordering and conflict with sleep and verifies that systemd suspend follows the sleep target. It then exercises the installed connection code using a fake modem and virtual interfaces in private network namespaces. A temporary inert target stands in for sleep. The test checks both directions of the dependency graph and compares monotonic timestamps to ensure the worker and its post-stop command finish before the target activates. The real machine stays awake.

On the reference Cosmo this passed during network search and after connection. An earlier test using a dynamically created service in place of a preloaded target allowed that service to start before teardown. Only the preloaded target test verified the dependency graph. The following live check requested sleep from an active LTE session.

On 12 December, Linux brought down LTE, confirmed flight mode and completed the calibration checks before systemd entered suspend. The configured left USB Ethernet gadget kept MTU3 busy and two kernel suspend attempts failed with error -16. Temporarily disconnecting the gadget in software allowed s2idle to complete. The new `cosmo-gadget-sleep` hook automates that step only for a configured g_ether link in device mode. It restores the link after wake if the role and function still match. Host mode and inactive links are left alone.

The manual retry and the installed hook both passed. In both cases the modem stayed off on resume, Wi-Fi returned and the cover reported the selected companion. The final wake IRQ mapped to the USB-C controller. These were brief sleep cycles with the cable attached. A subsequent isolated LTE probe passed DNS and HTTPS and both offline inventory operations succeeded. The 43 baseline checks passed. The extended audit passed 48 of 49 checks on that boot because the kernel retained the two earlier failed attempts.

On a fresh boot, the LTE service was inactive and MD1 was unloaded. The first session validated the live bootloader table, reached the connected state, confirmed flight mode and returned MD1 to idle before suspend. The system slept for 38 seconds in s2idle. It resumed with Wi-Fi preferred, the USB link restored, the cover synchronized and paid data off. The post-sleep audit passed all 49 checks with one successful suspend and zero failures on this boot. The temporary USB boot override was consumed. The ordinary gadget disconnect service remains enabled for future boots.

### Interrupted sessions

The desktop unit runs an additional cleanup command after its worker exits. The worker creates a private marker after acquiring the SIM lock and checking that MD1 is idle. Only a matching systemd invocation can use the marker. Cleanup reacquires the SIM lock, checks for other modem managers, powers down an abandoned MD1 session, removes its temporary firmware link and verifies the six calibration hashes. The working copy and marker are in the unit’s temporary runtime directory. No automatic redial occurs.

A disposable systemd test on the Cosmo forced a simulated worker to exit with status 42. The post-stop process saw the matching marker, exercised the shutdown path against a simulated modem and verified the data flag was cleared. This test did not interrupt the hardware radio. To repeat, place a copy of `services/device/tests/crash-cellular.py` beside disposable copies of `cellular.py`, `offline.py` and `cosmo-lte` in a private root-owned directory. Run from there as root.

```sh
test_unit=cosmo-crash-test-$$
systemd-run --unit="$test_unit" --wait --collect --pipe \
  -p SuccessExitStatus=42 -p RuntimeDirectory="$test_unit" \
  -p "ExecStopPost=/usr/bin/python3 -I -B $PWD/crash-cellular.py stop" \
  /usr/bin/python3 -I -B "$PWD/crash-cellular.py" start
```

Run `sudo bash services/device/check-reference.sh` after shutdown. It accepts the named recovery directories or one unambiguous original directory per bundle and verifies the pinned hashes. Never post raw modem logs, calibration files or identifiers.

## Controller status and recovery

The stock application is V1.1.1.16 with resources R1.1.1.14, confirmed twice from the active Linux service. The earlier V1.1.1.14 application is excluded. The Mac has the matching pair in private storage, checked against the sizes and MD5s in [Planet’s update list](https://fota.planetcom.co.uk/stm32flash/cosmo_stm32_firmware_versions.txt). The same pair passed hash checks in root-only storage at /var/lib/cosmarchy/cover/reference-stock/stock on the phone. A receive-only controller reset reached IAP 1.0.0 and returned to the stock application. A later receiver-paced restore of the internal application succeeded after two fast transfers stopped at blocks 71 and 981. Stock reported both matching versions twice before the In Orbit trial. See firmware/codi/README.md for the offline file verifier and hardware gates.

The installed Linux service handles optional animation requests, reports versions and retains the stock battery protocol. The prior charging-aware service is backed up in a private backup directory. The earlier /var/lib/cosmarchy/cover/previous predates the charging controls. The animated STM32 application linked at 0x08080000 and passed host replay on the Mac and Linux CPU. The live controller reports Cosmarchy-dev. The development firmware reports resource=none because it does not use the external resource bank. That bank was left intact.

The Linux service and existing Quick Settings helper recognize the development controller’s watchdog fallback. Their prior copies are in a private backup directory as previous and previous-ui. The current build sends display-off when idle and has an eight-second nominal independent watchdog. The original trial image rebuilt identically twice. Physical watchdog reset, deep sleep and electrical tests remain unverified.

### Application rollback on this unit only

The verified private bundle is /var/lib/cosmarchy/cover/reference-trial. The trial image SHA-256 is `d1af6c95f76e56c6491e2ad8cba93e1d8b9dc8a19891fec1d9ff2c650ba803d1`. The bootloader reported successful programming of 24,004 bytes and Linux received live replies after both startup checks. No hardware readback hash is available.

The original rollback procedure depends on a private, root-owned recovery bundle and the matching stock pair. A restore rewrites the internal controller application. An interrupted transfer can leave the cover and right port unavailable. The private deployment command is omitted. A started job or a lost SSH connection cannot confirm success. Verify both stock versions after recovery.

## Right port

The deployed Linux service monitors the FUSB301A hdmi attribute and reports `route_requested` in `cosmarchy-cover status`. It sends command 144 with type 0 on HDMI selection, rechecks the adapter after 100 ms and asks the kernel for a hotplug cycle. The keyboard light shares this rail and may blink briefly. USB selection sends type 2 followed by type 1 without a rail cycle. The service resynchronizes on reset and observed resume. It does not send while the sleep flag is present. A successful serial write records the requested route only. It cannot confirm USB enumeration or a monitor connection.

The left gadget stayed connected in device mode during the service test. The phone passed the mocked routing and timing tests. The first right-port test on this phone detected a four-port high-speed USB hub. Linux switched to host, then returned to device mode on removal. SSH reconnected and In Orbit remained responsive. No downstream mass storage device appeared during that attempt. HDMI output remains untested. Previous versions are in private backups.

### Accessory check

The two ports share one USB controller. Plugging a keyboard or mouse into the right port can temporarily disconnect a left-port SSH session. The read-only observer runs as the desktop user. It opens no input devices and prints neither peripheral identifiers nor raw monitor data.

Start with the right port empty and the left port connected in device mode. Run the following as the logged-in desktop user. Use `--watch storage` for a USB stick or `--watch hdmi` for a Planet adapter connected to a monitor.

```sh
systemd-run --user --unit=cosmarchy-port-check --collect /usr/local/bin/cosmarchy-port --watch usb --seconds 120
```

Attach one accessory, verify that input, storage detection or video works and leave it attached for at least ten seconds. Eject any mounted storage through Files (Super + Shift + F) and wait for completion before unplugging. Allow the gadget to reconnect. Read the result with `journalctl --user -u cosmarchy-port-check -b --no-pager`. The observer requires three consecutive matching samples for both attachment and return to device mode. USB needs host mode and a bound HID interface. Storage needs a bound mass-storage interface and a nonempty block device beneath it in sysfs. A hub alone does not pass. The observer does not mount or eject anything. HDMI needs a connected, enabled connector with the expected route and complete EDID blocks that pass checksum validation. Neither result proves visible video or input delivery. With an empty port, the reference device reported idle and a six-second negative control timed out as expected.

## Read-only verification

On the reference phone with the lid open and no diagnostics running, run `sudo bash services/device/check-reference.sh` from the checkout. It checks the kernel, boot slot and overlay hashes, MD1 module and idle state, service health, power tuning and In Orbit status. It also checks the installed radio helpers, private original and candidate images, stock controller pair, restore receipt and rollback scripts against the reference build. It reads the cover service socket without waking the display. No recovery code runs during this check. It exits nonzero if any check fails. The hashes are specific to this build. A mismatch on another build is a reason to compare versions before proceeding. This check cannot measure brightness, verify a subscription or read back the controller flash.

## Boot evidence and recovery

| Item | SHA-256 |
| --- | --- |
| Original 32 MiB DEBIAN_KDE slot | `0293787165ae6b819efb99ee8f19c1fe68dc92d20e0850af556c8453f84d818d` |
| Flashed and read back after reboot | `c7fff997dfb9058d4489188650d9e94b3d556aee11cf539c8a6b7febc362211f` |
| Original stock dtbo, checked again after reboot | `532e60608ff3516b712400ef178a80d3842c95709a06ab7ba12522f750283d5a` |
| MD1 module | `443a93c9a0aa7941fc032ad63b188aa2e6c07d667ee8e8dd99ccef71a1d94449` |

The reference phone retains root-only /var/lib/cosmarchy/boot-test/previous.img and candidate.img. The previous cover daemon is /var/lib/cosmarchy/cover/previous. Both Linux slot images and the original service archive also live in private local storage on the development Mac. No private image belongs in Git. If the cover service regresses, restore the previous executable to /usr/local/sbin/cosmo-cover with mode 0755 and restart cosmo-cover. The original Linux slot is the rollback target for this unit only. Verify its hash, slot identity and size before using a trusted recovery environment. A boot-slot restore alone does not roll back service files. Recovery from an unbootable phone has not been rehearsed.

USB networking is disabled at normal startup on this setup. For maintenance, connect the left port, stop the gadget disconnect service on the phone and configure the USB link with a private /24 subnet that does not overlap your network. Leave the gateway empty. Use the [Mac helper](../services/usb-gadget/fix-and-ssh.sh) with your own USB interface, host and phone addresses and SSH user.

## Source and build

- [cosmo-linux618](https://github.com/atzandrew/cosmo-linux618/tree/9061f5583d5167af12fe541eef8074bf90a8a61b) provides the kernel delta and stock overlay checker. Linux 6.18.58 tar.xz SHA-256 is `069b19f9032c4dac8149ae4b6520c35debca0f42a9f6d52ee55ba6ca9b818013`.
- [Yang's preparation branch](https://github.com/yangzepa/cosmo-linux618/tree/8cb09849fd805256edc995884190a6cb102b6387) supplies the MD1 node and calibration copier. [Modem source](https://github.com/yangzepa/cosmo-linux618/tree/cc03e07b5be3d1e756fa98dbf076eeb9add35590) supplies cosmo-md1, cosmo-lte, the AW6302 helper and ccci-fsd. Keep the original license files. The generic cosmo-lte daemon is imported as a library. Do not start it directly with its network defaults.
- On ARM64 Debian 12 with GCC 12.2, copy the pinned kernel/delta contents into the extracted Linux source. Copy firmware/md1/reference.config to .config. Run `make ARCH=arm64 LOCALVERSION= olddefconfig`, compare .config to the reference, then `make ARCH=arm64 LOCALVERSION= -j6 Image.gz modules`. Run `bash firmware/md1/build.sh /absolute/path/to/linux-6.18.58`. The deployed kernel executable was kept intact. Only the modules use the rebuild. GCC embeds absolute debug paths, so build.sh maps temporary module directories to /md1 and /compat and the kernel tree to /linux-6.18.58. The packaged sources reproduced the original MD1 and all three firewall module hashes in a fresh temporary directory. WWAN machine code and module layout matched the installed build.
- To reproduce the candidate, run `python3 firmware/md1/pack.py previous.img stock.dtbo /path/to/linux/include /path/to/cosmo-linux618 candidate.img` with cc, dtc, fdtget, fdtput and fdtoverlay. It accepts only the reference hashes, writes a new file and refuses changes outside the MD1 node and required header fields. The bootloader sink, live AUXADC, power keys and all three stock overlay entries were verified. No general flash command is provided. With DTC 1.8.1 the source archive reproduced all 32 MiB of the live Linux slot byte for byte from the original backup and stock overlay. The original image remains required for this reconstruction.
- Build ccci-fsd with `cargo build --locked --release` in its source directory using Rust 1.91 on ARM64. The [lpac 2.3.0](https://github.com/estkme-group/lpac/releases/tag/v2.3.0) Linux aarch64 ZIP SHA-256 was `9ace028ca3139d37d474743e125e976eda54b5c1de53354c743f80223f1356f5`. The phone stores lpac, ccci-fsd, cosmo-md1.ko, cosmo-lte, aw6302.py, offline.py and transport.py in root-only /var/lib/cosmarchy/md1. The CLI lives in /usr/local/bin. Calibration stays exclusively on device in /var/lib/ccci-fs created by cosmo-nvram-extract. Never copy another unit's files.
- The original kernel omitted xt_hl, xt_limit and ip6t_rt. These modules were built from the matching stock source, tested with the existing UFW policy inside a separate network namespace, and installed in the kernel's extra/cosmarchy directory. After reboot UFW was active with the SSH rule loaded. No firewall policy was relaxed.
- services/device mirrors selected reference files. Review before deploying. The power tuning oneshot used to run before multi-user.target while waiting for a daemon that starts afterward. fix-boot.sh moves its enablement to graphical.target. The dependency check and manual start passed. The power fix and final cover service also passed a Linux restart together. A power-off cold start remains untested. The console password hint was removed. No credentials were changed.

## In Orbit companion update

The NT36672 reference phone now runs the two-character application built from the In Orbit renderer. The 26,076-byte image has SHA-256
`b81600f0dd1633c771bcf657a1e1e2307f181ff0e97cfb9e5cbf69d3f0d2e48f`. The
private directory `/var/lib/cosmarchy/cover/reference-companions` holds the
candidate, the previous upright cat image, a copy of the stock restore receipt,
the supervised helper and backups of the replaced Linux controls. The earlier
recovery bundle remains unchanged. Keep these private files on the device.

Both full-image simulations passed (26 candidate blocks and 1,164 stock blocks).
The internal application transfer used receiver pacing, acknowledged all
26 blocks and reported successful programming. Both post-boot polls returned
`selectable=1` and `applied=cat`. No hardware flash readback was performed.
Linux boot and external CODI resources were outside the transfer.

Home selected Cosmorca through its IPC handler. The controller confirmed
`applied=cosmorca`. Selecting Astro Cat through the toolbar bridge while off
left the panel request off until Auto resumed. The controller then confirmed
Astro Cat. The final choice was Cosmorca in Auto, retained after shell reload.
The controller reports its selected character over UART. Physical brightness
and touch response require a visual check. The reference smoke test now checks
the live selection, both image backups, and the cover control and service hashes.

## Phone and cover controls

Open **Quick Settings → Phone**. Tap **Start phone** to put the physical SIM online. This is a separate mode from mobile data. Stop either one before starting the other. Enter a number with the keyboard or keypad, then tap **Call** and confirm. The Lucky key only fills the number. **Off** stops the phone service. A registered phone can receive calls while Linux is awake. Suspending shuts it down.

Phone supports experimental handset routing. Close the lid and listen at the slits beside CODI at the Enter-key end. Speak toward the Esc end. A single sustained touch no longer requests hangup during an active call on the guarded release. Emergency calling is unavailable. Wake on incoming calls remains unverified. Do not rely on this build for telephone service.

The initial outgoing test to Lucky Mobile’s automated line on 12 December went from ready to dialing to active for three seconds and then ended. The worker returned to flight mode, six calibration hashes matched and MD1 reached idle. No speech was captured or played. This test did not establish VoLTE or two-way audio.

A second test connected to the automated line for about nine seconds. Both directions of Hostless_Speech were running. MD1 acknowledged speech on and off. After hangup the four modem mixer routes were off, both PCM streams and the speech port were closed, and the six calibration hashes still matched. No call audio was recorded. Neither the acknowledgements nor the PCM state establish audible two-way speech.

In a later manual call the tester confirmed clear audio at the outside earpiece. Both streams ran and the receiver, earpiece and built-in microphone showed powered routes. This does not confirm what a remote listener hears. Two earlier attempts received a local end request during dialing. The source of those requests was not recorded.

After the manual call the service exited with a runtime error. Speech turned off, the routes closed and calibration checks passed. The cause is unknown. The updated worker separates unsolicited NO CARRIER from query responses, allows time for network re-registration after hangup, and reports exception locations without message text. Startup and shutdown passed after the change. Remote hangup still needs a live retest.

The worker uses Python dbus to block logind lid suspend and sleep during dialing, ringing and connected calls. The desktop still locks. A simulated call on the device acquired and released the inhibitor. An unplugged closed-lid call remains untested. This does not wake a sleeping phone for incoming calls.

The [upstream speech implementation](https://github.com/atzandrew/cosmo-linux618/blob/cc03e07b5be3d1e756fa98dbf076eeb9add35590/rootfs/usr/local/sbin/cosmo-voice) supplies the protocol and route settings. Cosmarchy follows the Phone worker’s call state. Only an active call connects the handset. The worker takes a temporary mixer snapshot, suspends the internal PipeWire sink, selects the Enter-end receiver and AIN0 microphone, starts both directions on card cosmo device 7 at 8 kHz, and waits for the speech acknowledgement. This requires libasound, amixer, pactl, runuser and Python gpiod v2. The route is fixed to the handset. A busy codec or failed speech setup stops the call. On teardown, the helper closes the streams, releases the receiver, restores saved controls and resumes the sink. The systemd cleanup hook can replay the snapshot after interruption.

The right toolbar uses the user executable `cosmo-phone` and the systemd template `cosmarchy-phone@.service`. The worker `phone.py` and its required `voice.py` live beside the updated cellular helper in the root-only MD1 directory. Phone mode keeps the network interface down in a private namespace. The UI sends digits on standard input and a per-user local socket. The user-readable runtime status includes phase, elapsed time and a caller field. During incoming ringing, the worker reads the number from the modem call list and checks for privacy indications. The outer display shows this number publicly when the cover advertises caller ID support. Private and missing numbers have distinct fallbacks. Once ringing ends, the worker clears the caller field. There is no contact lookup or call history. Live incoming calls supplied caller ID. The desktop watches for creation and replacement of the runtime status even with the toolbar closed. A real call opened the incoming panel and both audio streams started on answer. A short-lived token binds each cover gesture to the displayed state. The listener only accepts answer and end from the cover.

### In Orbit call screen

The initial call overlay flash replaced only the internal CODI application with the 27,512-byte build `d7a58088c2e856cf56c56c49c17d5949edeec117a9e013978783c850dff0f9c3`. The bootloader acknowledged 27 blocks and reported successful programming. Both startup checks returned a responsive link, the selected companion and call support. The updated device audit also checks the caller ID build and live capability. There was no flash readback.

The subsequent caller ID application was 28,176 bytes with SHA-256 `30e57b3bc8e9ceaf0697ada40bc742e41217fc0c1034a4b2f5941094582593b0`. The bootloader acknowledged all 28 blocks. Both startup checks reported `callerid=1` and the 55 device checks passed. These checks verify the archived image and controller behavior without flash readback.

Double-tap to answer an incoming call. Hold continuously for 1.2 seconds to decline while ringing. To hang up once connected, tap, lift briefly and hold the same spot for 1.2 seconds. Lift your finger between actions. A short tap alone has no effect. The screen returns to its usual policy when the call ends or the host stops refreshing it.

With the lid closed and external power connected, a simulated incoming call on the physical cover produced Answer, then End 32 seconds later. The second incoming simulation produced Decline. The modem stayed off throughout. Live incoming calls connected on the activated physical SIM. Confirming speech intelligibility in both directions and remote hangup remains outstanding. To rehearse with the phone and data services off, use the following from the checkout on the matching reference device.

```sh
sudo systemd-run --collect --unit=cosmarchy-call-demo \
  -p RuntimeDirectory=cosmarchy-phone-demo -p RuntimeDirectoryMode=0700 \
  -p RuntimeMaxSec=400s /usr/bin/python3 -I -B "$PWD/services/device/tests/cover-call-demo.py"
```
