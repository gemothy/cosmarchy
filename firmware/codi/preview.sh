#!/bin/sh
set -eu
cd "$(dirname "$0")"
tmp=$(mktemp -d)
trap 'rm -f "$tmp/demo"; rmdir "$tmp"' EXIT
cc -Wall -Wextra -Werror -std=c11 -O2 demo.c codi.c -o "$tmp/demo"
"$tmp/demo" "$@" | ffmpeg -v error -y -f rawvideo -pix_fmt rgb565le -video_size 536x240 -framerate 24 -i - -vf 'scale=1072:480:flags=neighbor' -c:v libx264 -crf 14 -pix_fmt yuv420p -movflags +faststart ../codi.mp4
