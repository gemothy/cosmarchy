# USB maintenance access

The reference installation uses OpenSSH on TCP 48222, IPv4, public keys only. Root login is disabled. The port change alone provides little protection. The interface filter and authentication rules enforce access. Caller ID, the local password and sudo permissions are separate settings.

The reference files in this directory are examples for a Cosmo using usb0, OpenSSH, systemd, nftables and UFW. They are outside the automatic device manifest. Check the interface name and have local console access before changing SSH. Verify a separate key-only session and the trusted host key first.

- The sshd configuration snippet belongs in /etc/ssh/sshd_config.d. Confirm that the main configuration includes the directory. Check all effective ports and authentication settings with `sshd -T`.
- The firewall file belongs at /etc/ssh/usb-only.nft. Its dedicated table drops new and existing traffic to TCP 48222 arriving anywhere except usb0, including via overlay networks. It does not flush other tables. UFW must also allow that port specifically on usb0. Remove broad exceptions for old SSH ports once a new session works.
- The systemd drop-in belongs at /etc/systemd/system/sshd.service.d/usb-only.conf. It loads the filter before starting sshd. The daemon can show a wildcard IPv4 listener even though the firewall enforces the USB restriction. Do not flush nftables while the service is running. If the firewall is replaced, ensure the filter is present before enabling SSH again.
- Validate using `sshd -t`, `nft -c -f /etc/ssh/usb-only.nft` and `systemd-analyze verify sshd.service`. Keep rollback available until you have verified the USB route, opened a new key-only session, confirmed other interfaces are blocked and checked that port 22 has no listener.

The normal startup policy disconnects the USB gadget. Enable USB maintenance on the device when needed. The Mac helper uses an already trusted key indexed by phone IP. Do not accept an unexpected replacement host key. Never put private keys, subscriber data or recovery bundles in this repository.
