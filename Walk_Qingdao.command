#!/bin/bash
# Double-click on macOS: opens the Shandong University Qingdao Campus file in Blender,
# auto-executes the embedded walkthrough script for this launch only, and starts exploring.
HERE="$(cd "$(dirname "$0")" && pwd)"
exec "$HERE/Common/launch_walk.sh" "$HERE/Shandong_University_Qingdao_Campus.blend" --autostart
