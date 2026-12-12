#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
cc -O2 -Wall -Wextra -Werror live.c codi.c -o live
python3 live.py | ffmpeg -loglevel error -f rawvideo -pix_fmt rgb565le -video_size 536x240 -framerate 24 -i - -vf 'scale=1072:480:flags=neighbor' -c:v libx264 -preset ultrafast -threads 2 -crf 14 -pix_fmt yuv420p -f mp4 -movflags frag_keyframe+empty_moov pipe:1
