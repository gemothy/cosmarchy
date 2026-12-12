#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
tmp=$(mktemp -d)
trap 'rm -f "$tmp"/{supervisor,route,calls,replay,normal,portrait,normal.raw,portrait.raw}; rmdir "$tmp"' EXIT
cc -O2 -Wall -Wextra -Werror -fsanitize=address,undefined -Itests tests/supervisor.c -o "$tmp/supervisor"
"$tmp/supervisor"
"$tmp/supervisor" watchdog
cc -O2 -Wall -Wextra -Werror -fsanitize=address,undefined -Itests tests/route.c -o "$tmp/route"
"$tmp/route"
cc -O2 -Wall -Wextra -Werror -fsanitize=address,undefined -DCODI_PORTRAIT -Itests -I. tests/replay.c codi.c -o "$tmp/replay"
cc -O2 -Wall -Wextra -Werror -fsanitize=address,undefined -DCODI_PORTRAIT -Itests -I. tests/calls.c codi.c -o "$tmp/calls"
"$tmp/calls"
python3 -B tests/test_transport.py
python3 -B tests/test_iap.py
python3 tests/frames.py | "$tmp/replay"
for mode in normal portrait; do
    flags=(-UCODI_PORTRAIT)
    if [[ $mode == portrait ]]; then flags=(-DCODI_PORTRAIT); fi
    cc -O2 -Wall -Wextra -Werror -fsanitize=address,undefined "${flags[@]}" codi.c demo.c -o "$tmp/$mode"
    "$tmp/$mode" > "$tmp/$mode.raw"
    "$tmp/$mode" cat >> "$tmp/$mode.raw"
done
python3 - "$tmp" <<'PY'
import sys
from pathlib import Path
root=Path(sys.argv[1])
with (root/'normal.raw').open('rb') as flat, (root/'portrait.raw').open('rb') as native:
    for t in range(576):
        a=memoryview(flat.read(257280)).cast('H')
        b=memoryview(native.read(257280)).cast('H')
        if len(a)!=128640 or len(b)!=128640:
            raise RuntimeError('short frame')
        for y in range(240):
            if a[536*y:536*y+536]!=b[239-y::240]:
                raise RuntimeError((t,y))
    print('576 rotated frames match')
PY
