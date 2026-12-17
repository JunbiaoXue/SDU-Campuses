#!/bin/bash
# Launch Blender with an injected SDU campus walkthrough .blend.
#
# Usage:
#   ./launch_walk.sh path/to/campus_walk.blend [--autostart]
#
#   --autostart   after the window opens, automatically enter the walkthrough
#                 (otherwise: press F8 in the 3D Viewport, or F3 operator search).
#
# Environment:
#   BLENDER=/path/to/blender   override the Blender executable
#                              (default: /Applications/Blender.app/Contents/MacOS/Blender,
#                               then `blender` from PATH).
#
# Notes:
#   * --enable-autoexec only applies to this launch: it lets Blender run the embedded
#     `sdu_walkthrough.py` text module (marked use_module / Register) at file load, which
#     registers the operator and the F8 key.  It does not change your preferences.
#   * Nothing is written to the .blend by this launcher.  Camera/avatar changes made during
#     a walkthrough are runtime-only and restored when you exit (Esc / Q / F8); only press
#     Ctrl+S after leaving the walkthrough.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

usage() {
  sed -n '2,20p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
}

AUTOSTART=0
BLEND=""
for arg in "$@"; do
  case "$arg" in
    --autostart) AUTOSTART=1 ;;
    -h|--help) usage; exit 0 ;;
    --) ;;
    -*) echo "Unknown option: $arg" >&2; usage >&2; exit 2 ;;
    *)
      if [ -n "$BLEND" ]; then echo "Only one .blend may be given." >&2; exit 2; fi
      BLEND="$arg"
      ;;
  esac
done

if [ -z "$BLEND" ]; then
  echo "Missing .blend path." >&2
  usage >&2
  exit 2
fi

BLENDER="${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}"
if [ ! -x "$BLENDER" ]; then
  BLENDER="$(command -v blender || true)"
fi
if [ -z "$BLENDER" ] || [ ! -x "$BLENDER" ]; then
  echo "Blender executable not found. Set BLENDER=/path/to/blender." >&2
  exit 127
fi

# Resolve the .blend to an absolute path before Blender changes anything.
if [ ! -f "$BLEND" ]; then
  echo "Blend file not found: $BLEND" >&2
  exit 2
fi
BLEND="$(cd "$(dirname "$BLEND")" && pwd)/$(basename "$BLEND")"

echo "[launch_walk] $BLENDER"
echo "[launch_walk] $BLEND"
if [ "$AUTOSTART" = "1" ]; then
  echo "[launch_walk] auto-execute on + auto-start walkthrough after ~1.2 s ..."
  "$BLENDER" --enable-autoexec "$BLEND" --python "$HERE/launch_walk_autostart.py"
else
  echo "[launch_walk] auto-execute on -- press F8 inside the 3D Viewport (or F3 -> SDU: Start Walkthrough)."
  "$BLENDER" --enable-autoexec "$BLEND"
fi
