# Desktop setup on the reference unit

What is running now on the Cosmo, and the file that makes each piece work. Userspace only: the kernel is the stock `6.18.58-cosmo` from the `DEBIAN_KDE` slot and was not rebuilt.

## Boot

- Boot cmdline in the `DEBIAN_KDE` image: removed `systemd.unit=multi-user.target` and `systemd.mask=greetd.service`. Default target is `graphical.target`. The header's cmdline is the 512-byte field at offset 64.
- `boot` and `dtbo` stay stock.

## Display

- `DSI-1`, 1080x2160, `transform = 1`, scale 2.5. Transform 3 showed the panel upside down.
- `config/hypr/monitors.patch` to `~/.config/hypr/monitors.lua`.
- `config/sddm/hyprland.lua` to `/usr/share/sddm/hyprland.lua` (greeter).

## Keyboard

- Model `planetcosmo`, layout `jp`, English layer only. The kana group was dropped at the owner's request.
- Install:
  - `config/xkb/planet_vndr/cosmo` to `/usr/share/X11/xkb/symbols/planet_vndr/cosmo` and `/etc/xkb/symbols/planet_vndr/cosmo`.
  - Insert `config/xkb/evdev-rules.txt` into `/usr/share/X11/xkb/rules/evdev`.
  - `config/hypr/input.lua` to `~/.config/hypr/input.lua`.
- Check: `xkbcli compile-keymap --model planetcosmo --layout jp` exits 0, and `<LALT>` (the planet key) is `Super_L` on every level.
- The planet key is Super. It is the ring-icon key left of the space bar.
- Console keymap is left as `us` on purpose.
- Fixes applied to the gemian symbols: kana group removed, `F86Audio*` to `XF86Audio*`, `Cyrillic_SCHCHA` to `Cyrillic_SHCHA`.

## Touchscreen

- Panel is `nt36672a-ts`. Hyprland lists it as a touch device. The `hl.device` block in `config/hypr/input.lua` reloaded without error on the device, but no tap has been tested and the output binding is unverified.

## Wi-Fi (MediaTek CONSYS)

- `services/wifi/cosmo-bringup-remote.sh` as root: loads `btif`, `wmt_drv`, `wmt_chrdev_wifi`, `wlan_drv_gen3`, copies firmware from the vendor partition and NVRAM from nvdata (read-only mounts), then `echo 1 > /dev/wmtWifi`.
- `services/wifi/cosmo-wifi-join.sh <SSID> <PSK>` joins with NetworkManager.
- NVRAM copies are never committed. They hold radio calibration.
- Boot-time replay of the bring-up is a systemd oneshot (`cosmo-wifi.service`) under `services/device/etc/systemd/system/`.

## Remote access

- USB gadget: `services/usb-gadget/fix-and-ssh.sh <USB-interface> <Mac-IPv4> <Cosmo-IPv4> <SSH-user>` on the Mac. Use distinct addresses in the same /24 subnet. The helper expects an already verified host key for the phone IP and uses public-key SSH on port 48222. Set `COSMO_SSH_PORT=22` for an older setup. See [USB maintenance access](../services/usb-gadget/ssh/README.md). The Mac's Ethernet Gadget service must have no router, or it becomes the default route and kills Wi-Fi.
- Tailscale: static `tailscale` 1.106.4 arm64 in `/usr/local/sbin`, since pacman's sandbox fails on this kernel (no Landlock). `DisableSandbox` must sit under `[options]` in `/etc/pacman.conf`.
- SSH is key-only.

## Omarchy

- Install: `cd /opt/omarchy-arm && ./install.sh -y --profile generic-aarch64`. Needed: the sudo keepalive patched to `sudo -n`, and the root filesystem grown to the full partition.
- Remove `/etc/sudoers.d/99-cosmo-install` (NOPASSWD) once setup is done.
- Do not run `omarchy-update` on this box. It is the stock updater and will overwrite the ARM and Cosmo files.
- Browser: stock `omarchy-launch-browser` runs `$browser --help` to detect Firefox. The default desktop entry execs that same launcher, so it recursed forever and no window opened. `config/omarchy/launch-browser.patch` fixes that. Set `xdg-settings set default-web-browser chromium.desktop`.
- Agents: default agent is OpenCode (`~/.config/omarchy/defaults/agent`). `Super+Shift+Ctrl+A` is `omarchy-agent --pick`, which opens the default agent. Other agents: `c` (OpenCode), `cx` (Claude Code), `cy` (Codex), `claude`.
- Antigravity (`agy`) exits at start with "not logged into Antigravity". It needs a Google login and has no local-model option.
- OpenCode on the DGX Spark: `config/opencode/opencode.json`, OpenAI-compatible base URL on port 8001. Fill the placeholders in `~/.config/opencode/opencode.json` on the device. The key is never committed.

## Not done

- Touch tap test.
- Reboot test of the Wi-Fi unit and the keymap after cold boot.
- Modem, GPS, camera, NFC and fingerprint are unsupported (see README).
