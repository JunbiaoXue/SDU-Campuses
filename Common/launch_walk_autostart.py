# -*- coding: utf-8 -*-
"""Optional helper used by ``launch_walk.sh --autostart``.

Runs inside Blender after the injected .blend has loaded with ``--enable-autoexec``.
After a short delay (so the UI is ready), invokes ``sdu.walk_start`` in the first 3D
Viewport.  If the text module was not registered (e.g. auto-run blocked), it only prints
instructions; nothing is modified and nothing is saved.
"""

import bpy


def _start_walkthrough():
    try:
        wm = bpy.context.window_manager
        if wm is None or not list(wm.windows):
            return 0.5  # window not ready yet; retry shortly
        if getattr(bpy.types, "SDU_OT_walk_start", None) is None:
            print("[launch_walk] sdu_walkthrough.py is not registered. In the Scripting workspace "
                  "run the text 'sdu_walkthrough.py', then press F8 in the 3D Viewport.")
            return None
        for win in wm.windows:
            screen = getattr(win, "screen", None)
            if screen is None:
                continue
            for area in screen.areas:
                if area.type != 'VIEW_3D':
                    continue
                region = next((r for r in area.regions if r.type == 'WINDOW'), None)
                if region is None:
                    continue
                try:
                    with bpy.context.temp_override(window=win, area=area, region=region):
                        bpy.ops.sdu.walk_start('INVOKE_DEFAULT')
                except Exception as exc:  # pragma: no cover - GUI-only path
                    print("[launch_walk] could not auto-start walkthrough:", repr(exc))
                    print("[launch_walk] press F8 inside the 3D Viewport instead.")
                return None
        print("[launch_walk] no 3D Viewport found; press F8 inside one after opening Layout.")
    except Exception as exc:  # pragma: no cover
        print("[launch_walk] autostart error:", repr(exc))
    return None


if __name__ == "__main__":
    bpy.app.timers.register(_start_walkthrough, first_interval=1.2)
