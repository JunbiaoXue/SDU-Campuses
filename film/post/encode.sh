#!/bin/bash
# Encode the two SDU campus films from composed/ JPEG frames + audio/score.wav.
# Usage: ./encode.sh [qingdao] [jinan]   (default: both)
set -euo pipefail
POST_DIR="$(cd "$(dirname "$0")" && pwd)"
FILM_DIR="$(dirname "$POST_DIR")"
CITIES=("$@")
if [ ${#CITIES[@]} -eq 0 ]; then CITIES=(qingdao jinan); fi
for CITY in "${CITIES[@]}"; do
  case "$CITY" in
    qingdao) LABEL="向海而书"; TITLE="向海而书 · 山东大学青岛校区校园电影"; OUT_NAME="SDU_Qingdao_Campus_Film_1080p.mp4";;
    jinan)   LABEL="钟鸣泉城"; TITLE="钟鸣泉城 · 山东大学济南中心校区校园电影"; OUT_NAME="SDU_Jinan_Campus_Film_1080p.mp4";;
    *) echo "unknown city: $CITY (qingdao|jinan)" >&2; exit 2;;
  esac
  SRC="$FILM_DIR/$CITY/composed/%05d.jpg"
  AUDIO="$FILM_DIR/$CITY/audio/score.wav"
  OUT="$FILM_DIR/$CITY/$OUT_NAME"
  if [ ! -f "$FILM_DIR/$CITY/composed/00000.jpg" ] || [ ! -f "$FILM_DIR/$CITY/composed/01079.jpg" ]; then
    echo "composed frames missing for $CITY (expected 00000.jpg … 01079.jpg)" >&2; exit 2
  fi
  if [ ! -f "$AUDIO" ]; then echo "score.wav missing for $CITY: $AUDIO" >&2; exit 2; fi
  echo "== encoding $CITY ($LABEL) -> $OUT"
  ffmpeg -y -hide_banner -loglevel warning \
    -framerate 24 -start_number 0 -i "$SRC" -i "$AUDIO" \
    -map 0:v:0 -map 1:a:0 \
    -vf "format=rgb24,scale=1920:1080:flags=lanczos:in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p,setparams=range=limited:color_primaries=bt709:color_trc=bt709:colorspace=bt709" \
    -c:v libx264 -preset slow -crf 16 -profile:v high -level 4.2 -pix_fmt yuv420p -color_range tv \
    -x264-params "keyint=48:min-keyint=24:scenecut=40:bframes=3:ref=4" \
    -color_primaries bt709 -color_trc bt709 -colorspace bt709 \
    -c:a aac -b:a 256k -ar 48000 -ac 2 \
    -t 45.0 -movflags +faststart \
    -metadata title="$TITLE" \
    -metadata artist="Shandong University Campus Films / DeepSeek Harness" \
    -metadata comment="An original cinematic diorama film. Model, grade, titles and score made with code in 2026." \
    "$OUT"
  echo "WROTE $OUT"
done
