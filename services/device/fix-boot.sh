#!/bin/bash
# Move the existing oneshot after multi-user.target while keeping its path trigger.
set -euo pipefail
cd /etc/systemd/system
unit=omarchy-powerprofiles-tune.service
before=multi-user.target.wants/$unit
after=graphical.target.wants/$unit
test "$(readlink "$before")" = "$PWD/$unit"
test ! -e "$after" && test ! -L "$after" || exit 1
test -L paths.target.wants/omarchy-powerprofiles-tune.path
mv "$before" "$after"
rollback() { mv "$after" "$before"; systemctl daemon-reload; }
trap rollback ERR
systemctl daemon-reload
result=$(systemd-analyze verify graphical.target 2>&1)
if grep -qi 'ordering cycle' <<<"$result"; then
    echo 'Unresolved ordering cycle' >&2
    false
fi
systemctl start "$unit"
systemctl show "$unit" -p Result
trap - ERR
