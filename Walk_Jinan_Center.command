#!/bin/bash
# Double-click on macOS: opens the Shandong University Jinan Central Campus file in Blender,
# auto-executes the embedded walkthrough script for this launch only, and starts exploring.
HERE="$(cd "$(dirname "$0")" && pwd)"
exec "$HERE/Common/launch_walk.sh" "$HERE/Shandong_University_Jinan_Center_Campus.blend" --autostart
