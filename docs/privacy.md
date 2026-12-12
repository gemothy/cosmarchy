# Privacy mode

In the right toolbar, tap **Privacy mode**, then tap again within 5.5 seconds to confirm. Wait for **Radios blocked**. If the tile says **Check radios**, a block is incomplete or unverified. Open the toolbar again after a transition to refresh it. Tap twice to restore ordinary wireless use. The block applies only to this Linux boot.

Turning it on interrupts calls and cellular data. It stops the Wi-Fi and Bluetooth services, blocks available radio switches, restricts ordinary writes to /dev/rfkill and prevents the normal cellular, GPS and radio services from starting. The phone's experimental GPS adapter is normally absent. If it is loaded, the helper closes its access gate and reports an incomplete block. No radio module is forcibly unloaded. USB, wired networking and the external caller ID setting remain unchanged.

Restoring brings back the prior Wi-Fi and Bluetooth settings. Start Phone or cellular data explicitly if needed. The controller keeps the temporary state in /run, outside the user session. The sleep hook respects that marker. The guard checks state every three seconds and reapplies software blocks. If the guard stops, the UI should report an incomplete block. This is a Linux software policy. The reference desktop has broad sudo and Docker rights. Software with those privileges, modified kernels, firmware and other operating systems can bypass it. It cannot prove radio silence or prevent tracking via other networks.

The NetworkManager default requests a new random local address per Wi-Fi connection and random scan addresses. A profile with an explicit setting can override the default. Reconnection can affect captive portals, address reservations or MAC allowlists. Two reconnects showed different local unicast addresses on the reference phone. Scan traffic has not been verified over the air. Account logins and other identifiers can still link sessions.

The radio units, Polkit rule, NetworkManager policy and sleep hook are in services/device. Include the matching offline modem helper, GNSS probe, cosmo-toggles and panel. Full storage encryption requires separate preparation. See the [encryption plan](encryption-plan.md).

See [NetworkManager wireless settings](https://networkmanager.dev/docs/api/latest/settings-802-11-wireless.html), [NetworkManager configuration](https://networkmanager.dev/docs/api/latest/NetworkManager.conf.html) and [Linux rfkill](https://docs.kernel.org/driver-api/rfkill.html).
