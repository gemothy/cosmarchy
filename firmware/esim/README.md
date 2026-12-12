# eSIM setup on the reference Cosmo

The existing eSIM tile reads the inventory in flight mode. **Add eSIM** opens a separate GTK window. Use Wi-Fi, turn Phone and mobile data off, then enter the full activation code, choose **Enter details** for separate SM-DP+ address and matching ID, or select a PNG/JPEG QR image. **Scan QR** appears only if a compatible V4L2 feed is detected. The reference CAMSV node outputs raw Bayer frames and needs conversion before a live scan. The code and optional numeric PIN are masked. Check the server against the carrier's instructions. Only **Download & install** contacts it. Avoid pasting one-time codes into a desktop with clipboard history enabled.

The download is experimental and can consume a single-use carrier code. No carrier download, live camera scan or profile switch has been verified. A successful installation must add one disabled operational profile and leave every former profile's class and state intact. A notification is attempted for that transaction only. A different notification host or a failed acknowledgement leaves a pending notification. Check inventory after an uncertain outcome. Do not retry automatically. Existing calls and data still use the physical SIM. This build does not enable, delete or change the default profile.

## Build and trust boundary

Use [lpac 2.3.0](https://github.com/estkme-group/lpac/tree/c2fcf5e4b21c712d54e35a11da2ad9ad134fb821) with its original license notices. The preparation script extracts just that commit and applies the Cosmarchy changes in a new directory. Build on aarch64 Linux with GCC, CMake, make and libcurl development headers.

```sh
python3 -B firmware/esim/prepare.py /path/to/lpac /tmp/lpac-cosmarchy
cmake -S /tmp/lpac-cosmarchy -B /tmp/lpac-cosmarchy/build -DLPAC_WITH_APDU_PCSC=OFF -DCMAKE_BUILD_TYPE=Release -DCMAKE_INTERPROCEDURAL_OPTIMIZATION=OFF
cmake --build /tmp/lpac-cosmarchy/build -j3
```

The reference installation keeps the original inventory-only binary. Place the new build/output/lpac as lpac-private (0700), activation.py and install.py (0600) in the root-only /var/lib/cosmarchy/md1 directory beside the updated offline.py and transport.py. Install a second root-owned copy of activation.py in /usr/local/lib/cosmarchy (0644), the executable cosmarchy-esim-install in /usr/local/bin, and config/omarchy/cosmo-esim in the desktop user's ~/.local/bin. The panel uses the existing Omarchy plugin. Dependencies include Python GObject with GTK 3, ZBar, v4l2-ctl, sudo, systemd and the working [MD1 setup](../../docs/firmware.md). The reference user can already run the wrapper via sudo -n. No sudo policy changes ship here.

The installer reads standard input. Neither PIN nor activation code is passed in arguments or environment variables. It requires a reviewed DNS hostname, public IPv4, a system-trusted certificate for the hostname and an HTTPS connection to the same pinned address. There are no redirects, proxy forwarding or TLS exceptions. It rejects unsupported SM-DP+ OID constraints. Some carriers may require unsupported certificates or activation formats. The helper suppresses raw responses, disables core dumps and uses temporary memory for lpac output. Avoid debugging with real credentials.

## Evidence

On the NT36672 reference unit the two binaries returned matching read-only profile lists. A synthetic QR image exercised the PIN prompt and carrier review in an offscreen window. A blank install request failed before access to MD1. The post-installation inventory check returned to idle with the same count. Synthetic tests cover parser limits, private destinations, the review step, changes to existing profile state, missing receipts and interrupted installs. These are not evidence of live carrier provisioning.
