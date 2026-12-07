#!/usr/bin/env bash
set -eu
cp -R "$(dirname "$0")/files/." .
ffmpeg -v error -y -f lavfi -i "testsrc2=size=640x360:rate=30" -frames:v 600 -pix_fmt yuv420p clip_silent.mp4
