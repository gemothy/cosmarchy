#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
tmp=$(mktemp -d)
trap 'rm -f "$tmp/atlas"; rmdir "$tmp"' EXIT
cc -Wall -Wextra -Werror -std=c11 -O2 atlas.c -o "$tmp/atlas"
for name in cat cosmorca; do
    rows=4
    if [[ $name == cosmorca ]]; then rows=11; fi
    "$tmp/atlas" "$name" | ffmpeg -v error -y -f rawvideo -pixel_format rgba -video_size 192x192 -i - \
        -vf tile=12x"$rows" -frames:v 1 "../../config/omarchy/plugins/cosmo.home/$name.png"
done
