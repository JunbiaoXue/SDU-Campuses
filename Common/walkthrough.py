# -*- coding: utf-8 -*-
"""SDU Campus Walkthrough — interactive third-/first-person explorer for SDU campus .blend files.

Quick start
===========
* Open an injected campus blend, switch the mouse into the 3D Viewport and press **F8**
  (or F3 -> "SDU: Start Walkthrough / 开始或退出校园漫游").
* If the file was opened without auto-run permission: open the Scripting workspace,
  select the text block ``sdu_walkthrough.py`` and press Run Script (Alt+P), then press F8
  while the mouse is inside the 3D Viewport.
* While walking:  WASD move · mouse look · Shift run · Ctrl stroll · Space jump ·
  V toggle first/third person · 1-9 jump to stop · Tab / T next stop (Shift+Tab previous) ·
  R return to the current stop's spawn · Q / Esc / F8 exit.

Change the global toggle key
============================
Edit ``TOGGLE_KEY`` below (any Blender key name: "F8", "F9", "F10", "O", ...) and re-run
this script (or re-inject it).  Only "F8" is additionally understood while the modal
operator is already running (the modal exit keys are Esc, Q and F8); if you change
TOGGLE_KEY, keep Esc/Q for exiting.
On macOS laptops the top-row F8 may be a media key: hold fn or use F3 operator search.

Scene custom properties understood (all optional, sensible fallbacks)
=====================================================================
walk_spawns            JSON string: [{"name": str, "pos": [x,y,z], "yaw": deg, "pitch": deg}, ...]
                       yaw 0 = north (+Y), 90 = east (+X); pitch positive = look up.
walk_default           index (int) into walk_spawns for the initial spawn (default 0)
walk_collision_object  object name (default "COL_Collision")
walk_collision_collection  collection name (default "90_Collision")
walk_eye_height        eye height in metres (default 1.70)
campus_name, campus_city   Chinese display names (HUD title)
When walk_spawns is absent / invalid the walk starts on the ground under the active camera
(or at the world origin) and looks the way the camera looked.  When no usable collision
mesh is found the world falls back to an infinite z=0 plane with no obstacles.

This file is intentionally self contained: the injection script stores its exact source in
a Text block named ``sdu_walkthrough.py`` with ``use_module = True``.  Blender's "Auto Run
Python Scripts" (or ``--enable-autoexec``) executes the body of registered text modules at
load time, which calls :func:`register`; otherwise run the text manually (see above).
Importing this module does not auto-register.  Only Blender 4.2+/5.x API is used; pure
music-free Python helpers (WalkerState, InputTracker, camera math) can be unit-tested with
plain python3 (``if HAS_BPY`` guards every bpy use).
"""

from __future__ import annotations

import json
import math
import os
import sys
import time
import traceback
import types

try:  # pragma: no cover - the pure-logic part is importable without Blender
    import bpy
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    HAS_BPY = True
except Exception:  # pragma: no cover
    bpy = None
    Vector = None
    BVHTree = None
    HAS_BPY = False


# ----------------------------------------------------------------------------------------
# Constants (tune the feel here)
# ----------------------------------------------------------------------------------------

VERSION = "1.0.0"
TOGGLE_KEY = "F8"                       # global toggle key, change here and re-run the script
OP_ID = "sdu.walk_start"
TEXT_BLOCK_NAME = "sdu_walkthrough.py"
INSTRUCTIONS_TEXT_NAME = "使用漫游说明.txt"

# movement
WALK_SPEED = 3.2                        # m/s
RUN_SPEED = 6.5                         # m/s
SLOW_SPEED = 1.6                        # m/s (Ctrl)
JUMP_SPEED = 4.2                        # m/s  -> ~0.90 m apex
GRAVITY = 9.8                           # m/s^2
PLAYER_RADIUS = 0.32                    # m, collision cylinder / camera clearance
MAX_STEP = 0.45                         # m, max ledge climb while grounded
AIR_STEP = 0.10                         # m, max ledge climb while airborne
SNAP_DOWN = 0.25                        # m, stairs/small drops stay glued
ACCEL_GROUND = 14.0                     # exponential approach rate (1/s)
DECEL_GROUND = 12.0
ACCEL_AIR = 3.5
DECEL_AIR = 0.6
HEADING_TURN_RATE = 14.0                # avatar turn smoothing rate (1/s)
PHYS_SUBSTEP = 1.0 / 60.0               # max physics substep
MAX_FRAME_DT = 0.10                     # cap for one timer tick
MAX_STATE_DT = 0.50                     # hard cap accepted by WalkerState.step
BOB_PHASE_PER_METER = 3.4               # bob cycle speed
BOB_SMOOTH_RATE = 9.0
BOB_FIRST_AMP = 0.028                   # m, first-person eye bob
BOB_THIRD_AMP = 0.016                   # m, third-person pivot bob
AVATAR_LERP = 16.0

# look
MOUSE_SENSITIVITY = 0.15                # degrees per pixel (mouse right => yaw increases)
KEY_TURN_SPEED = 120.0                  # deg/s (arrow left/right)
KEY_TILT_SPEED = 90.0                   # deg/s (arrow up/down)
THIRD_PITCH_MIN, THIRD_PITCH_MAX = -70.0, 25.0
FIRST_PITCH_MIN, FIRST_PITCH_MAX = -85.0, 85.0

# camera
EYE_HEIGHT = 1.70
THIRD_DISTANCE = 4.5
THIRD_PIVOT_FRACTION = 0.78             # camera aims at feet + eye * this
THIRD_MIN_DISTANCE = 0.18
THIRD_CAM_MARGIN = 0.25                 # keep this far in front of a wall
THIRD_FLOOR_CLEARANCE = 0.22
THIRD_SQUEEZE_DISTANCE = 0.85           # hide avatar when camera is squeezed closer
THIRD_UNSQUEEZE_DISTANCE = 1.10
CAMERA_SMOOTH = 14.0
LENS_THIRD = 24.0
LENS_FIRST = 19.0
RING_SAMPLES = 8

# HUD font candidates (first existing/loadable CJK-capable font wins)
CJK_FONT_CANDIDATES = [
    "/System/Library/Fonts/Hiragino Sans GB.ttc",
    "/System/Library/Fonts/PingFang.ttc",
    "/System/Library/Fonts/STHeiti Medium.ttc",
    "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
    "/Library/Fonts/Arial Unicode.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    "C:/Windows/Fonts/msyh.ttc",
    "C:/Windows/Fonts/simhei.ttf",
]

# ----------------------------------------------------------------------------------------
# Small pure helpers
# ----------------------------------------------------------------------------------------


def clamp(value, lo, hi):
    if value < lo:
        return lo
    if value > hi:
        return hi
    return value


def wrap_deg(angle):
    """Wrap an angle in degrees to the interval (-180, 180]."""
    a = (float(angle) + 180.0) % 360.0 - 180.0
    if a == -180.0:
        a = 180.0
    return a


def angle_delta(target, current):
    """Shortest signed rotation from current to target, in degrees."""
    return wrap_deg(float(target) - float(current))


def view_dir(yaw_deg, pitch_deg):
    """Unit look direction. yaw 0 = +Y, 90 = +X; pitch positive = up."""
    y = math.radians(yaw_deg)
    p = math.radians(pitch_deg)
    cp = math.cos(p)
    return (math.sin(y) * cp, math.cos(y) * cp, math.sin(p))


def camera_euler_xyz(yaw_deg, pitch_deg):
    """Blender XYZ Euler (radians) so that a camera's -Z axis points along view_dir()."""
    return (math.radians(90.0 + pitch_deg), 0.0, math.radians(-yaw_deg))


def yaw_pitch_from_forward(fx, fy, fz):
    """Inverse of view_dir(): recover (yaw, pitch) in degrees from a direction vector."""
    n = math.sqrt(fx * fx + fy * fy + fz * fz)
    if n < 1e-12:
        return 0.0, 0.0
    fx, fy, fz = fx / n, fy / n, fz / n
    fz = clamp(fz, -1.0, 1.0)
    pitch = math.degrees(math.asin(fz))
    if abs(fx) + abs(fy) < 1e-10:
        yaw = 0.0
    else:
        yaw = math.degrees(math.atan2(fx, fy))
    return wrap_deg(yaw), pitch


def third_person_pose(feet_xyz, yaw_deg, pitch_deg, eye_height=EYE_HEIGHT,
                      distance=THIRD_DISTANCE, pivot_fraction=THIRD_PIVOT_FRACTION):
    """Pure third-person camera pose: returns (cam_pos, pivot) before any collision fix.

    The camera sits ``distance`` behind the look direction from a pivot at
    feet_z + eye_height * pivot_fraction (upper chest / head).
    """
    x, y, z = feet_xyz
    pivot = (x, y, z + eye_height * pivot_fraction)
    d = view_dir(yaw_deg, pitch_deg)
    cam = (pivot[0] - d[0] * distance, pivot[1] - d[1] * distance, pivot[2] - d[2] * distance)
    return cam, pivot


def first_person_pose(feet_xyz, yaw_deg, pitch_deg, eye_height=EYE_HEIGHT, bob_dz=0.0):
    """Pure first-person pose: returns (cam_pos, euler_xyz_radians)."""
    x, y, z = feet_xyz
    return (x, y, z + eye_height + bob_dz), camera_euler_xyz(yaw_deg, pitch_deg)


def circle_points(x, y, radius, count=RING_SAMPLES):
    """Sample points of a horizontal circle (used for the player clearance ring)."""
    out = []
    for i in range(count):
        a = math.tau * i / count
        out.append((x + math.cos(a) * radius, y + math.sin(a) * radius))
    return out


# ----------------------------------------------------------------------------------------
# Input snapshot & key tracking (pure)
# ----------------------------------------------------------------------------------------


class InputState:
    """One frame of intent. ``jump`` is an edge flag (consumed by WalkerState.step)."""

    __slots__ = ("forward", "strafe", "run", "slow", "jump", "turn", "tilt")

    def __init__(self, forward=0.0, strafe=0.0, run=False, slow=False, jump=False,
                 turn=0.0, tilt=0.0):
        self.forward = float(forward)
        self.strafe = float(strafe)
        self.run = bool(run)
        self.slow = bool(slow)
        self.jump = bool(jump)
        self.turn = float(turn)
        self.tilt = float(tilt)

    def __repr__(self):  # pragma: no cover - debugging aid
        return ("InputState(forward=%r, strafe=%r, run=%r, slow=%r, jump=%r, turn=%r, tilt=%r)"
                % (self.forward, self.strafe, self.run, self.slow, self.jump, self.turn, self.tilt))


DIGIT_TO_INDEX = {
    "ONE": 0, "TWO": 1, "THREE": 2, "FOUR": 3, "FIVE": 4,
    "SIX": 5, "SEVEN": 6, "EIGHT": 7, "NINE": 8,
}
EXIT_KEYS = ("ESC", "Q", "F8")
MOVE_KEYS = ("W", "S", "A", "D", "UP", "DOWN", "LEFT", "RIGHT",
             "LEFT_SHIFT", "RIGHT_SHIFT", "LEFT_CTRL", "RIGHT_CTRL")


class InputTracker:
    """Platform-neutral keyboard state for the walkthrough modal.

    The Blender modal operator forwards keyboard events here and calls :meth:`snapshot`
    once per timer tick.  This makes key semantics (repeat filtering, jump edges,
    teleport digits, Shift/Ctrl modifiers) unit-testable without Blender.
    Actions returned by :meth:`on_key` on a PRESS: 'exit', 'view', 'reset', 'next',
    'prev', ('goto', index).  Movement / arrows / modifiers only alter snapshot state.
    """

    def __init__(self):
        self.down = set()
        self.shift = False
        self.ctrl = False
        self.jump_queued = False

    def clear(self):
        self.down.clear()
        self.shift = False
        self.ctrl = False
        self.jump_queued = False

    def on_key(self, etype, value, shift=False, ctrl=False, is_repeat=False):
        actions = []
        # modifier keys report their own state through event.shift / event.ctrl
        self.shift = bool(shift)
        self.ctrl = bool(ctrl)
        if value == "PRESS":
            if etype in EXIT_KEYS:
                return ["exit"]
            if is_repeat or etype in self.down:
                return actions
            self.down.add(etype)
            if etype == "V":
                actions.append("view")
            elif etype == "R":
                actions.append("reset")
            elif etype == "TAB":
                actions.append("prev" if shift else "next")
            elif etype == "T":
                actions.append("next")
            elif etype == "SPACE":
                self.jump_queued = True
            elif etype in DIGIT_TO_INDEX:
                actions.append(("goto", DIGIT_TO_INDEX[etype]))
        elif value == "RELEASE":
            self.down.discard(etype)
        return actions

    def snapshot(self):
        d = self.down
        forward = (1.0 if "W" in d else 0.0) - (1.0 if "S" in d else 0.0)
        strafe = (1.0 if "D" in d else 0.0) - (1.0 if "A" in d else 0.0)
        turn = (1.0 if "RIGHT" in d else 0.0) - (1.0 if "LEFT" in d else 0.0)
        tilt = (1.0 if "UP" in d else 0.0) - (1.0 if "DOWN" in d else 0.0)
        run = bool(self.shift or ("LEFT_SHIFT" in d) or ("RIGHT_SHIFT" in d))
        slow = bool(self.ctrl or ("LEFT_CTRL" in d) or ("RIGHT_CTRL" in d))
        jump = bool(self.jump_queued)
        self.jump_queued = False
        return InputState(forward, strafe, run, slow, jump, turn, tilt)


# ----------------------------------------------------------------------------------------
# Flat probe (fallback when there is no collision mesh; also a testing helper base)
# ----------------------------------------------------------------------------------------


class FlatProbe:
    """Infinite z=0 ground plane, optional rectangular XY bounds (no obstacles)."""

    def __init__(self, bounds=None):
        # bounds: (min_x, min_y, max_x, max_y) applied to the player CENTRE
        self.bounds = bounds

    def floor_at(self, x, y):
        return 0.0

    def can_occupy(self, x, y, feet_z, grounded):
        b = self.bounds
        if b is not None and not (b[0] <= x <= b[2] and b[1] <= y <= b[3]):
            return False
        return True

    def clamp_xy(self, x, y):
        b = self.bounds
        if b is None:
            return float(x), float(y)
        return clamp(float(x), b[0], b[2]), clamp(float(y), b[1], b[3])

    def ray_distance(self, origin, direction, max_dist):
        return None


# ----------------------------------------------------------------------------------------
# WalkerState — the complete movement / look / jump model (pure Python, unit-testable)
# ----------------------------------------------------------------------------------------


class WalkerState:
    """Feet-anchored first-/third-person character state.

    Coordinates: metres, Z up, feet at (x, y, z).  ``yaw`` 0 = north (+Y), 90 = east (+X);
    ``pitch`` positive = look up (degrees).  ``heading`` is the avatar's facing angle in
    the same convention (only visually relevant in third person, where it follows the
    horizontal input direction smoothly and is kept while standing still).

    A probe object must provide:
        floor_at(x, y) -> float       highest supporting surface z at XY (0 when none)
        can_occupy(x, y, feet_z, grounded) -> bool   cylinder (radius PLAYER_RADIUS) fits
        clamp_xy(x, y) -> (x, y)      keep inside the playable bounds
    """

    def __init__(self, x=0.0, y=0.0, z=0.0, yaw=0.0, pitch=0.0, mode="third",
                 spawn_index=0, eye_height=EYE_HEIGHT):
        self.x = float(x)
        self.y = float(y)
        self.z = float(z)
        self.yaw = wrap_deg(yaw)
        self.mode = "first" if mode == "first" else "third"
        self.pitch = clamp(float(pitch), *self.pitch_limits())
        self.heading = self.yaw
        self.vx = 0.0
        self.vy = 0.0
        self.vz = 0.0
        self.on_ground = True
        self.support_z = float(z)
        self.spawn_index = int(spawn_index)
        self.eye_height = float(eye_height)
        self.bob_phase = 0.0
        self.bob_weight = 0.0
        self.last_safe = (float(x), float(y), float(z))

    # -- look / mode ---------------------------------------------------------------------
    def pitch_limits(self):
        if self.mode == "first":
            return (FIRST_PITCH_MIN, FIRST_PITCH_MAX)
        return (THIRD_PITCH_MIN, THIRD_PITCH_MAX)

    def look(self, dx_px, dy_px, sensitivity=MOUSE_SENSITIVITY):
        """Add mouse look. dx_px > 0 = mouse right, dy_px > 0 = mouse up."""
        self.yaw = wrap_deg(self.yaw + float(dx_px) * sensitivity)
        self.pitch = clamp(self.pitch + float(dy_px) * sensitivity, *self.pitch_limits())
        if self.mode == "first":
            self.heading = self.yaw
        return self

    def toggle_mode(self):
        self.mode = "first" if self.mode == "third" else "third"
        self.pitch = clamp(self.pitch, *self.pitch_limits())
        self.heading = self.yaw
        return self.mode

    # -- placement -----------------------------------------------------------------------
    def place(self, x, y, z, yaw=None, pitch=None, probe=None):
        """Teleport the feet; zero velocities and re-evaluate ground contact."""
        x, y, z = float(x), float(y), float(z)
        if probe is not None:
            x, y = probe.clamp_xy(x, y)
            floor = float(probe.floor_at(x, y))
        else:
            floor = 0.0
        z = max(z, floor)
        self.x, self.y, self.z = x, y, z
        self.vx = self.vy = self.vz = 0.0
        if yaw is not None:
            self.yaw = wrap_deg(yaw)
        if pitch is not None:
            self.pitch = float(pitch)
        self.pitch = clamp(self.pitch, *self.pitch_limits())
        self.heading = self.yaw
        self.support_z = floor
        self.on_ground = (self.z - floor) <= 0.08
        if self.on_ground:
            self.z = floor
        self.bob_phase = 0.0
        self.bob_weight = 0.0
        self.last_safe = (self.x, self.y, self.z if self.on_ground else floor)
        return self

    # -- simulation ----------------------------------------------------------------------
    def step(self, dt, inp, probe):
        """Advance by dt seconds.  Safe to call with arbitrary dt (sub-stepped, capped)."""
        if inp is None:
            return self
        dt = float(dt)
        if dt <= 0.0:
            return self
        if dt > MAX_STATE_DT:
            dt = MAX_STATE_DT
        # arrow-key look
        if inp.turn:
            self.yaw = wrap_deg(self.yaw + float(inp.turn) * KEY_TURN_SPEED * dt)
        if inp.tilt:
            self.pitch = clamp(self.pitch + float(inp.tilt) * KEY_TILT_SPEED * dt,
                               *self.pitch_limits())
        n = max(1, int(math.ceil(dt / PHYS_SUBSTEP - 1e-9)))
        h = dt / n
        for i in range(n):
            self._substep(h, inp, probe, jump_ok=(i == 0))
        if self.mode == "first":
            self.heading = self.yaw
        return self

    def _substep(self, h, inp, probe, jump_ok=True):
        # ---- desired horizontal velocity relative to the camera yaw --------------------
        f = float(inp.forward)
        s = float(inp.strafe)
        yr = math.radians(self.yaw)
        sy, cy = math.sin(yr), math.cos(yr)
        wx = sy * f + cy * s
        wy = cy * f - sy * s
        wl = math.hypot(wx, wy)
        if wl > 1e-9:
            wx /= wl
            wy /= wl
        else:
            wx = wy = 0.0
        slow = bool(inp.slow)
        run = bool(inp.run) and not slow
        speed = SLOW_SPEED if slow else (RUN_SPEED if run else WALK_SPEED)
        if wl > 1e-9:
            rate = ACCEL_GROUND if self.on_ground else ACCEL_AIR
            tvx, tvy = wx * speed, wy * speed
        else:
            rate = DECEL_GROUND if self.on_ground else DECEL_AIR
            tvx = tvy = 0.0
        k = 1.0 - math.exp(-rate * h)
        self.vx += (tvx - self.vx) * k
        self.vy += (tvy - self.vy) * k

        # avatar facing follows the *input* direction smoothly in third person
        if self.mode != "first" and wl > 1e-9:
            desired = math.degrees(math.atan2(wx, wy))
            d = angle_delta(desired, self.heading)
            self.heading = wrap_deg(self.heading + d * (1.0 - math.exp(-HEADING_TURN_RATE * h)))

        # ---- horizontal move with axis-separated sliding -------------------------------
        tx, ty = probe.clamp_xy(self.x + self.vx * h, self.y + self.vy * h)
        if probe.can_occupy(tx, ty, self.z, self.on_ground):
            self.x, self.y = tx, ty
        else:
            x_ok, x_y = probe.clamp_xy(self.x + self.vx * h, self.y)
            y_x, y_ok = probe.clamp_xy(self.x, self.y + self.vy * h)
            moved = False
            if abs(x_ok - self.x) > 1e-9 and probe.can_occupy(x_ok, x_y, self.z, self.on_ground):
                self.x, self.y = x_ok, x_y
                self.vy = 0.0
                moved = True
            elif abs(y_ok - self.y) > 1e-9 and probe.can_occupy(y_x, y_ok, self.z, self.on_ground):
                self.x, self.y = y_x, y_ok
                self.vx = 0.0
                moved = True
            if not moved:
                self.vx = 0.0
                self.vy = 0.0

        # ---- vertical: jump, gravity, supporting height field --------------------------
        if jump_ok and bool(inp.jump) and self.on_ground:
            self.vz = JUMP_SPEED
            self.on_ground = False
        if self.on_ground:
            floor = float(probe.floor_at(self.x, self.y))
            if floor >= self.z - SNAP_DOWN:
                self.z = floor
                self.support_z = floor
                self.vz = 0.0
            else:
                # walked off a ledge
                self.on_ground = False
                self.support_z = floor
                self.vz = 0.0
        if not self.on_ground:
            self.vz -= GRAVITY * h
            self.z += self.vz * h
            floor = float(probe.floor_at(self.x, self.y))
            self.support_z = floor
            if self.z <= floor and self.vz <= 0.0:
                self.z = floor
                self.vz = 0.0
                self.on_ground = True

        # ---- head-bob phase + safe-point bookkeeping -----------------------------------
        hs = math.hypot(self.vx, self.vy)
        moving_ground = self.on_ground and hs > 0.25
        if moving_ground:
            self.bob_phase = (self.bob_phase + hs * h * BOB_PHASE_PER_METER) % math.tau
        target = 1.0 if moving_ground else 0.0
        self.bob_weight += (target - self.bob_weight) * (1.0 - math.exp(-BOB_SMOOTH_RATE * h))
        if self.bob_weight < 1e-4:
            self.bob_weight = 0.0
        if self.on_ground:
            self.last_safe = (self.x, self.y, self.z)


# ----------------------------------------------------------------------------------------
# Spawn data sanitising (pure)
# ----------------------------------------------------------------------------------------


def sanitize_spawns(raw):
    """Parse walk_spawns (JSON string, list or dict) into clean spawn dicts.

    Returns a list of {"name": str, "pos": (x, y, z), "yaw": float, "pitch": float}.
    Invalid entries are skipped; the result can be empty (caller falls back).
    """
    data = raw
    if isinstance(data, str):
        if not data.strip():
            return []
        try:
            data = json.loads(data)
        except Exception:
            return []
    elif hasattr(data, "to_list"):  # IDPropertyArray
        try:
            data = data.to_list()
        except Exception:
            return []
    if isinstance(data, dict):
        data = data.get("spawns", [])
    if not isinstance(data, (list, tuple)):
        return []
    out = []
    for i, item in enumerate(data):
        if not isinstance(item, dict):
            continue
        pos = item.get("pos")
        if pos is None:
            pos = item.get("position")
        if hasattr(pos, "to_list"):
            pos = pos.to_list()
        if not isinstance(pos, (list, tuple)) or len(pos) < 2:
            continue
        try:
            x = float(pos[0])
            y = float(pos[1])
            z = float(pos[2]) if len(pos) > 2 else 0.0
        except Exception:
            continue
        if not (math.isfinite(x) and math.isfinite(y) and math.isfinite(z)):
            continue
        try:
            yaw = float(item.get("yaw", 0.0) or 0.0)
            pitch = float(item.get("pitch", 0.0) or 0.0)
        except Exception:
            yaw, pitch = 0.0, 0.0
        if not math.isfinite(yaw):
            yaw = 0.0
        if not math.isfinite(pitch):
            pitch = 0.0
        name = str(item.get("name") or "").strip() or ("景点 %d" % (i + 1))
        out.append({"name": name, "pos": (x, y, z), "yaw": wrap_deg(yaw),
                    "pitch": clamp(pitch, -85.0, 85.0)})
    return out


def safe_eye_height(value, default=EYE_HEIGHT):
    try:
        v = float(value)
    except Exception:
        return float(default)
    if not math.isfinite(v) or v < 0.6 or v > 4.0:
        return float(default)
    return v


# ========================================================================================
#                               BLENDER-SIDE IMPLEMENTATION
# ========================================================================================

if HAS_BPY:  # noqa: C901 - long but linear

    # ------------------------------------------------------------------------------------
    # Collision world: height-field raycasts against a BVH built from raw mesh data
    # ------------------------------------------------------------------------------------

    def find_collision_object(scene):
        """Locate the collision mesh using scene props, tolerating hidden/excluded data."""
        obj_name = str(scene.get("walk_collision_object") or "COL_Collision")
        coll_name = str(scene.get("walk_collision_collection") or "90_Collision")
        obj = bpy.data.objects.get(obj_name)
        if obj is not None and obj.type == 'MESH':
            return obj
        coll = bpy.data.collections.get(coll_name)
        if coll is not None:
            meshes = [o for o in coll.objects if o.type == 'MESH']
            for o in meshes:
                if o.name == obj_name:
                    return o
            if meshes:
                # the convention says single object; prefer the one with the most geometry
                return max(meshes, key=lambda o: len(o.data.vertices) if o.data else 0)
        # last resort: any mesh object whose name matches the conventional name
        for o in bpy.data.objects:
            if o.type == 'MESH' and o.name.split(".")[0] == obj_name:
                return o
        return None

    class CollisionWorld:
        """BVH height-field probe built from the raw mesh (works while hidden/excluded).

        * ``floor_at(x, y)``: top-most surface under XY, raycast from above; 0.0 if no hit.
        * ``can_occupy``: centre + 8 ring samples at PLAYER_RADIUS must all be <=
          feet_z + (MAX_STEP if grounded else AIR_STEP).  This makes buildings / water
          prisms (top 4.0) block the whole cylinder, while 0.3 m curbs can be climbed.
        * bounds: collision mesh XY bounding box inset by PLAYER_RADIUS + 2 cm.
        """

        def __init__(self, bvh=None, bounds=None, top_z=0.0, source_name=""):
            self.bvh = bvh
            self.bounds = bounds
            self.source_name = source_name
            self._ray_top = max(500.0, float(top_z) + 50.0)
            self._ray_len = self._ray_top + 5000.0
            self._down = Vector((0.0, 0.0, -1.0))

        @classmethod
        def from_scene(cls, scene):
            obj = find_collision_object(scene)
            if obj is None or obj.type != 'MESH' or obj.data is None:
                return FlatProbe()
            world = cls.from_mesh_object(obj)
            if world.bvh is None:
                # empty / unusable collision mesh -> behave exactly like the flat fallback
                return FlatProbe()
            return world

        @classmethod
        def from_mesh_object(cls, obj):
            mesh = obj.data
            if mesh is None or len(mesh.polygons) == 0:
                return cls()
            try:
                mesh.calc_loop_triangles()
            except Exception:
                pass
            tris = [tuple(t.vertices) for t in getattr(mesh, "loop_triangles", [])]
            if not tris:
                return cls()
            mw = obj.matrix_world
            ident = (abs(mw[0][0] - 1.0) + abs(mw[1][1] - 1.0) + abs(mw[2][2] - 1.0)
                     + abs(mw[0][1]) + abs(mw[0][2]) + abs(mw[1][0]) + abs(mw[1][2])
                     + abs(mw[2][0]) + abs(mw[2][1])) < 1e-7
            verts = []
            min_x = min_y = min_z = float("inf")
            max_x = max_y = max_z = float("-inf")
            if ident:
                for v in mesh.vertices:
                    co = v.co
                    x, y, z = co.x, co.y, co.z
                    verts.append((x, y, z))
                    if x < min_x: min_x = x
                    if x > max_x: max_x = x
                    if y < min_y: min_y = y
                    if y > max_y: max_y = y
                    if z < min_z: min_z = z
                    if z > max_z: max_z = z
            else:
                for v in mesh.vertices:
                    co = mw @ v.co
                    x, y, z = co.x, co.y, co.z
                    verts.append((x, y, z))
                    if x < min_x: min_x = x
                    if x > max_x: max_x = x
                    if y < min_y: min_y = y
                    if y > max_y: max_y = y
                    if z < min_z: min_z = z
                    if z > max_z: max_z = z
            if not verts:
                return cls()
            bvh = BVHTree.FromPolygons(verts, tris, all_triangles=True, epsilon=0.0)
            inset = PLAYER_RADIUS + 0.02
            bounds = None
            if (max_x - min_x) > 2.0 * inset + 0.1 and (max_y - min_y) > 2.0 * inset + 0.1:
                bounds = (min_x + inset, min_y + inset, max_x - inset, max_y - inset)
            return cls(bvh=bvh, bounds=bounds, top_z=max_z, source_name=obj.name)

        # -- probe protocol ---------------------------------------------------------------
        def floor_at(self, x, y):
            if self.bvh is None:
                return 0.0
            hit = self.bvh.ray_cast(Vector((float(x), float(y), self._ray_top)), self._down,
                                    self._ray_len)
            if hit is None or hit[0] is None:
                return 0.0
            return float(hit[0].z)

        def can_occupy(self, x, y, feet_z, grounded):
            b = self.bounds
            if b is not None and not (b[0] <= x <= b[2] and b[1] <= y <= b[3]):
                return False
            limit = feet_z + (MAX_STEP if grounded else AIR_STEP) + 1e-4
            if self.floor_at(x, y) > limit:
                return False
            for px, py in circle_points(x, y, PLAYER_RADIUS, RING_SAMPLES):
                if self.floor_at(px, py) > limit:
                    return False
            return True

        def clamp_xy(self, x, y):
            b = self.bounds
            if b is None:
                return float(x), float(y)
            return clamp(float(x), b[0], b[2]), clamp(float(y), b[1], b[3])

        def ray_distance(self, origin, direction, max_dist):
            """Distance to the first collision surface along a ray, or None."""
            if self.bvh is None:
                return None
            d = Vector(direction)
            if d.length < 1e-9:
                return None
            d.normalize()
            hit = self.bvh.ray_cast(Vector(origin), d, float(max_dist))
            if hit is None or hit[0] is None:
                return None
            return float(hit[3])

    # ------------------------------------------------------------------------------------
    # Low-poly explorer avatar (procedural; built at walk start, removed at exit)
    # ------------------------------------------------------------------------------------

    _BEVEL_FAILED = False
    _AVATAR_PALETTE = [
        # key,       hex,       emission, roughness, metallic
        ("ochre",      "#D9772F", 0.0, 0.72, 0.0),
        ("ochre_dark", "#9C5025", 0.0, 0.75, 0.0),
        ("ivory",      "#F0E0C0", 0.0, 0.80, 0.0),
        ("teal",       "#2C847A", 0.0, 0.72, 0.0),
        ("teal_deep",  "#1B5B56", 0.0, 0.75, 0.0),
        ("charcoal",   "#2B3036", 0.0, 0.65, 0.0),
        ("trousers",   "#364652", 0.0, 0.80, 0.0),
        ("boots",      "#50372A", 0.0, 0.60, 0.0),
        ("skin",       "#E7B48B", 0.0, 0.55, 0.0),
        ("lens",       "#7AD7CE", 0.35, 0.15, 0.15),
        ("glow",       "#FFB45C", 2.2, 0.50, 0.0),
    ]

    def _srgb_to_linear(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    def _hex_to_rgba(h):
        h = h.lstrip("#")
        r, g, b = (int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
        return (_srgb_to_linear(r), _srgb_to_linear(g), _srgb_to_linear(b), 1.0)

    def _new_avatar_material(key, hex_color, emission, roughness, metallic):
        mat = bpy.data.materials.new("SDU_Walk_%s" % key)
        mat.use_nodes = True
        col = _hex_to_rgba(hex_color)
        try:
            mat.diffuse_color = col
        except Exception:
            pass
        try:
            nt = mat.node_tree
            bsdf = nt.nodes.get("Principled BSDF") if nt else None
            if bsdf is not None:
                def set_input(name, value):
                    sock = bsdf.inputs.get(name)
                    if sock is not None:
                        try:
                            sock.default_value = value
                        except Exception:
                            pass
                set_input("Base Color", col)
                set_input("Roughness", float(roughness))
                set_input("Metallic", float(metallic))
                if emission > 0.0:
                    ec = bsdf.inputs.get("Emission Color") or bsdf.inputs.get("Emission")
                    if ec is not None:
                        try:
                            ec.default_value = col
                        except Exception:
                            pass
                    es = bsdf.inputs.get("Emission Strength")
                    if es is not None:
                        try:
                            es.default_value = float(emission)
                        except Exception:
                            pass
        except Exception:
            traceback.print_exc()
        return mat

    class _Builder:
        """Accumulates simple primitives into one mesh (multiple materials per object)."""

        def __init__(self):
            self.verts = []
            self.faces = []
            self.face_mat = []
            self.face_smooth = []
            self.mat_names = []
            self._mat_index = {}

        def _mat(self, name):
            idx = self._mat_index.get(name)
            if idx is None:
                idx = len(self.mat_names)
                self.mat_names.append(name)
                self._mat_index[name] = idx
            return idx

        def _append(self, verts, faces, mat, smooth=False):
            base = len(self.verts)
            mi = self._mat(mat)
            self.verts.extend((float(x), float(y), float(z)) for (x, y, z) in verts)
            for f in faces:
                self.faces.append(tuple(base + i for i in f))
                self.face_mat.append(mi)
                self.face_smooth.append(bool(smooth))

        # -- primitives -------------------------------------------------------------------
        def add_box(self, center, size, mat, bevel=0.0):
            global _BEVEL_FAILED
            cx, cy, cz = center
            sx, sy, sz = (max(1e-5, float(v)) for v in size)
            got = None
            if bevel and bevel > 1e-6 and not _BEVEL_FAILED:
                try:
                    import bmesh
                    bm = bmesh.new()
                    bmesh.ops.create_cube(bm, size=1.0)
                    for v in bm.verts:
                        v.co.x *= sx
                        v.co.y *= sy
                        v.co.z *= sz
                    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=float(bevel),
                                    offset_type='OFFSET', segments=1, profile=0.5,
                                    affect='EDGES', clamp_overlap=True)
                    bm.verts.index_update()
                    idx = {v: i for i, v in enumerate(bm.verts)}
                    vs = [(v.co.x, v.co.y, v.co.z) for v in bm.verts]
                    fs = [tuple(idx[v] for v in f.verts) for f in bm.faces]
                    bm.free()
                    got = (vs, fs)
                except Exception:
                    _BEVEL_FAILED = True
                    try:
                        print("[SDU Walk] box bevels unavailable, using plain boxes")
                    except Exception:
                        pass
            if got is None:
                hx, hy, hz = sx * 0.5, sy * 0.5, sz * 0.5
                vs = [(-hx, -hy, -hz), (hx, -hy, -hz), (-hx, hy, -hz), (hx, hy, -hz),
                      (-hx, -hy, hz), (hx, -hy, hz), (-hx, hy, hz), (hx, hy, hz)]
                fs = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3),
                      (0, 4, 6, 2), (1, 3, 7, 5)]
                got = (vs, fs)
            vs, fs = got
            self._append([(v[0] + cx, v[1] + cy, v[2] + cz) for v in vs], fs, mat, False)

        def add_cyl(self, center, radius, depth, mat, segments=12, r2=None, axis="Z",
                    smooth=True, caps=True):
            n = int(segments)
            r1 = float(radius)
            rt = r1 if r2 is None else float(r2)
            verts = []
            for i in range(n):
                a = math.tau * i / n
                verts.append((r1 * math.cos(a), r1 * math.sin(a), -depth * 0.5))
            for i in range(n):
                a = math.tau * i / n
                verts.append((rt * math.cos(a), rt * math.sin(a), depth * 0.5))
            faces = []
            for i in range(n):
                j = (i + 1) % n
                faces.append((i, j, n + j, n + i))
            if caps:
                if rt > 1e-6:
                    faces.append(tuple(range(n, 2 * n)))
                if r1 > 1e-6:
                    faces.append(tuple(reversed(range(n))))

            def xf(x, y, z):
                if axis == "X":
                    return (z, y, -x)
                if axis == "Y":
                    return (x, z, -y)
                return (x, y, z)

            cx, cy, cz = center
            self._append([(xf(x, y, z)[0] + cx, xf(x, y, z)[1] + cy, xf(x, y, z)[2] + cz)
                          for (x, y, z) in verts], faces, mat, smooth)

        def add_sphere(self, center, radius, mat, u=12, v=8, smooth=True, scale=(1, 1, 1)):
            u = max(3, int(u))
            v = max(2, int(v))
            r = float(radius)
            sx, sy, sz = scale
            verts = [(0.0, 0.0, r * sz)]
            for j in range(1, v):
                phi = math.pi * j / v
                z = r * math.cos(phi)
                rr = r * math.sin(phi)
                for i in range(u):
                    th = math.tau * i / u
                    verts.append((rr * math.cos(th) * sx, rr * math.sin(th) * sy, z * sz))
            bottom = len(verts)
            verts.append((0.0, 0.0, -r * sz))
            faces = []
            ring_start = 1

            def rid(j, i):
                return ring_start + (j - 1) * u + (i % u)

            for i in range(u):
                faces.append((0, rid(1, i), rid(1, i + 1)))
            for j in range(1, v - 1):
                for i in range(u):
                    faces.append((rid(j, i), rid(j + 1, i), rid(j + 1, i + 1), rid(j, i + 1)))
            for i in range(u):
                faces.append((bottom, rid(v - 1, i + 1), rid(v - 1, i)))
            cx, cy, cz = center
            self._append([(x + cx, y + cy, z + cz) for (x, y, z) in verts], faces, mat, smooth)

        def add_ring(self, center, r_inner, r_outer, mat, segments=40, z=0.0):
            n = int(segments)
            verts = []
            for i in range(n):
                a = math.tau * i / n
                verts.append((r_inner * math.cos(a), r_inner * math.sin(a), z))
            for i in range(n):
                a = math.tau * i / n
                verts.append((r_outer * math.cos(a), r_outer * math.sin(a), z))
            faces = []
            for i in range(n):
                j = (i + 1) % n
                faces.append((i, n + i, n + j, j))  # normal +Z
            cx, cy, cz = center
            self._append([(x + cx, y + cy, zz + cz) for (x, y, zz) in verts], faces, mat, False)

        def add_poly(self, verts, mat, smooth=False):
            self._append(verts, [tuple(range(len(verts)))], mat, smooth)

    def _builder_to_object(name, builder, materials, collection, parent=None, location=None):
        mesh = bpy.data.meshes.new(name + "_mesh")
        mesh.from_pydata(builder.verts, [], builder.faces)
        for mn in builder.mat_names:
            mesh.materials.append(materials[mn])
        mesh.update()
        try:
            for poly, mi, sm in zip(mesh.polygons, builder.face_mat, builder.face_smooth):
                poly.material_index = mi
                poly.use_smooth = sm
        except Exception:
            traceback.print_exc()
        obj = bpy.data.objects.new(name, mesh)
        collection.objects.link(obj)
        if parent is not None:
            obj.parent = parent
        if location is not None:
            obj.location = location
        return obj, mesh

    class Avatar:
        """Handle to the runtime avatar (created or pre-existing)."""

        def __init__(self):
            self.root = None
            self.head = None
            self.backpack = None
            self.ring = None
            self.limbs = {}
            self.objects = []
            self.created = False
            self.collection = None
            self.meshes = []
            self.materials = []
            self.saved = {}
            self.scale = 1.0

    def _find_existing_avatar():
        existing = bpy.data.objects.get("SDU_Explorer")
        if existing is None:
            return None
        av = Avatar()
        av.root = existing
        av.created = False
        objs = [existing]
        stack = list(existing.children)
        while stack:
            c = stack.pop()
            objs.append(c)
            stack.extend(list(c.children))
        ring = bpy.data.objects.get("SDU_Explorer_Ring")
        for o in objs:
            nm = o.name
            if nm.startswith("SDU_Explorer_"):
                suffix = nm[len("SDU_Explorer_"):].split(".")[0]
                if suffix in ("ArmL", "ArmR", "LegL", "LegR"):
                    av.limbs[suffix] = o
                elif suffix == "Head":
                    av.head = o
                elif suffix == "Backpack":
                    av.backpack = o
                elif suffix == "Ring":
                    av.ring = o
        if ring is not None and ring not in objs:
            objs.append(ring)
            av.ring = ring
        av.objects = objs
        for o in objs:
            try:
                av.saved[o] = {"matrix": o.matrix_basis.copy(), "hide": bool(o.hide_get()),
                               "mode": o.rotation_mode}
            except Exception:
                pass
        return av

    def create_explorer_avatar(scene, eye_height=EYE_HEIGHT):
        """Build the low-poly 'SDU Explorer' (~1.74 m tall) into a temp collection.

        Objects: SDU_Explorer (root torso mesh, origin at the feet) with children
        SDU_Explorer_Head / _Backpack / _ArmL / _ArmR / _LegL / _LegR, plus
        SDU_Explorer_Ring (ground ring + direction chevron).  All meshes/materials are
        newly created and tracked for cleanup.
        """
        mats = {}
        for key, hx, em, rough, metal in _AVATAR_PALETTE:
            mats[key] = _new_avatar_material(key, hx, em, rough, metal)
        coll = bpy.data.collections.new("SDU_Walkthrough_Runtime")
        scene.collection.children.link(coll)
        av = Avatar()
        av.created = True
        av.collection = coll
        av.materials = list(mats.values())
        objs = []
        meshes = []
        try:
            s = clamp(float(eye_height) / EYE_HEIGHT, 0.80, 1.30)
            av.scale = s

            # ---- torso / belt / scarf / chest straps -----------------------------------
            b = _Builder()
            b.add_box((0.0, 0.0, 1.13), (0.40, 0.24, 0.50), "ochre", 0.045)
            b.add_box((0.0, 0.0, 0.915), (0.42, 0.26, 0.065), "charcoal", 0.02)
            b.add_cyl((0.0, 0.0, 1.40), 0.152, 0.075, "ivory", segments=14, smooth=True)
            b.add_box((0.075, 0.127, 1.30), (0.075, 0.03, 0.22), "ivory", 0.012)
            b.add_box((0.10, 0.132, 1.21), (0.045, 0.026, 0.28), "teal_deep", 0.008)
            b.add_box((-0.10, 0.132, 1.21), (0.045, 0.026, 0.28), "teal_deep", 0.008)
            root, mesh = _builder_to_object("SDU_Explorer", b, mats, coll)
            objs.append(root); meshes.append(mesh)
            av.root = root

            # ---- head: sphere + goggles + smile + ranger hat ---------------------------
            hb = _Builder()
            hb.add_sphere((0.0, 0.0, 0.12), 0.15, "skin", u=14, v=9, smooth=True,
                          scale=(0.96, 1.0, 1.04))
            hb.add_box((0.0, 0.0, 0.168), (0.325, 0.335, 0.052), "charcoal", 0.026)
            hb.add_box((0.0, 0.164, 0.168), (0.19, 0.04, 0.074), "lens", 0.024)
            hb.add_box((0.0, 0.139, 0.05), (0.052, 0.022, 0.013), "charcoal", 0.006)
            hb.add_cyl((0.0, 0.0, 0.214), 0.25, 0.026, "ochre_dark", segments=18, smooth=True)
            hb.add_cyl((0.0, 0.0, 0.287), 0.17, 0.105, "ochre", segments=18, smooth=True, r2=0.148)
            hb.add_cyl((0.0, 0.0, 0.244), 0.172, 0.032, "charcoal", segments=18, smooth=True)
            head, mesh = _builder_to_object("SDU_Explorer_Head", hb, mats, coll,
                                            parent=root, location=(0.0, 0.0, 1.40))
            objs.append(head); meshes.append(mesh); av.head = head

            # ---- backpack: pack + pocket + bedroll + straps ----------------------------
            pb = _Builder()
            pb.add_box((0.0, -0.08, 0.0), (0.30, 0.18, 0.36), "teal", 0.04)
            pb.add_box((0.0, -0.178, -0.035), (0.19, 0.06, 0.155), "teal_deep", 0.022)
            pb.add_cyl((0.0, -0.085, 0.205), 0.066, 0.34, "ochre", segments=12, smooth=True,
                       axis="X")
            pb.add_box((0.10, -0.085, 0.205), (0.034, 0.15, 0.15), "charcoal", 0.01)
            pb.add_box((-0.10, -0.085, 0.205), (0.034, 0.15, 0.15), "charcoal", 0.01)
            pack, mesh = _builder_to_object("SDU_Explorer_Backpack", pb, mats, coll,
                                            parent=root, location=(0.0, -0.13, 1.14))
            objs.append(pack); meshes.append(mesh); av.backpack = pack

            # ---- arms (pivot at shoulder) ----------------------------------------------
            def make_arm(name, side_x):
                ab = _Builder()
                ab.add_box((0.0, 0.0, -0.17), (0.115, 0.13, 0.30), "ochre", 0.032)
                ab.add_box((0.0, 0.0, -0.33), (0.122, 0.138, 0.058), "ivory", 0.02)
                ab.add_sphere((0.0, 0.0, -0.397), 0.06, "skin", u=10, v=6, smooth=True)
                o, m = _builder_to_object(name, ab, mats, coll, parent=root,
                                          location=(side_x, 0.0, 1.335))
                return o, m

            arm_r, m = make_arm("SDU_Explorer_ArmR", 0.255)
            objs.append(arm_r); meshes.append(m); av.limbs["ArmR"] = arm_r
            arm_l, m = make_arm("SDU_Explorer_ArmL", -0.255)
            objs.append(arm_l); meshes.append(m); av.limbs["ArmL"] = arm_l

            # ---- legs (pivot at hip; geometry hangs to z=0) -----------------------------
            def make_leg(name, side_x):
                lb = _Builder()
                lb.add_box((0.0, 0.0, -0.35), (0.145, 0.16, 0.70), "trousers", 0.036)
                lb.add_box((0.0, 0.02, -0.725), (0.150, 0.175, 0.06), "ivory", 0.015)
                lb.add_box((0.0, 0.04, -0.79), (0.155, 0.262, 0.14), "boots", 0.032)
                o, m = _builder_to_object(name, lb, mats, coll, parent=root,
                                          location=(side_x, 0.0, 0.86))
                return o, m

            leg_r, m = make_leg("SDU_Explorer_LegR", 0.105)
            objs.append(leg_r); meshes.append(m); av.limbs["LegR"] = leg_r
            leg_l, m = make_leg("SDU_Explorer_LegL", -0.105)
            objs.append(leg_l); meshes.append(m); av.limbs["LegL"] = leg_l

            # ---- ground ring + forward chevron (not parented: sits on the ground) ------
            rb = _Builder()
            rb.add_ring((0.0, 0.0, 0.0), 0.40, 0.49, "glow", segments=48, z=0.0)
            rb.add_poly([(0.0, 0.60, 0.004), (-0.095, 0.475, 0.004), (0.095, 0.475, 0.004)],
                        "ivory")
            ring, mesh = _builder_to_object("SDU_Explorer_Ring", rb, mats, coll)
            ring.scale = (s, s, 1.0)
            objs.append(ring); meshes.append(mesh); av.ring = ring

            root.scale = (s, s, s)
            av.objects = objs
            av.meshes = meshes
            av.scale = s
            return av
        except Exception:
            # partial cleanup so a failed creation leaves nothing behind
            for o in objs:
                try:
                    bpy.data.objects.remove(o, do_unlink=True)
                except Exception:
                    pass
            for m in meshes:
                try:
                    if m.users == 0:
                        bpy.data.meshes.remove(m)
                except Exception:
                    pass
            for mat in av.materials:
                try:
                    if mat.users == 0:
                        bpy.data.materials.remove(mat)
                except Exception:
                    pass
            try:
                bpy.data.collections.remove(coll)
            except Exception:
                pass
            raise

    # ------------------------------------------------------------------------------------
    # WalkRuntime — ties state, collision, camera, avatar and spawns together
    # ------------------------------------------------------------------------------------

    class WalkRuntime:
        """One walkthrough session's Blender-side state (no modal / event handling here).

        The modal operator creates a WalkRuntime, feeds it InputState each timer tick and
        calls :meth:`cleanup` on exit.  Headless tests drive this class directly.
        """

        def __init__(self, scene, make_avatar=True):
            self.scene = scene
            self.notes = []
            self._cleaned = False
            self._err_counts = {}
            self._cam_actual = None
            self._cam_squeezed = False
            self._avatar_shown = None
            self._avatar = None
            self._avatar_error = None
            self._avatar_shown_force = True
            self._created_cam = None
            self._cam_state = None
            self._prev_scene_camera = None
            self.cam = None
            self._ticks = 0
            self.toast_text = ""
            self.toast_kind = "arrive"
            self.toast_until = 0.0
            self.avatar_reused = False

            try:
                self.campus_name = str(scene.get("campus_name") or "").strip()
                self.campus_city = str(scene.get("campus_city") or "").strip()
            except Exception:
                self.campus_name = ""
                self.campus_city = ""
            self.eye_height = safe_eye_height(scene.get("walk_eye_height", EYE_HEIGHT))

            # collision world ---------------------------------------------------------
            try:
                self.probe = CollisionWorld.from_scene(scene)
            except Exception:
                traceback.print_exc()
                self.probe = FlatProbe()
                self.notes.append("碰撞对象读取失败，已回退到 z=0 平面")

            # spawns ------------------------------------------------------------------
            raw = scene.get("walk_spawns")
            spawns = sanitize_spawns(raw)
            if not spawns:
                spawns = self._fallback_spawns(scene)
                if raw not in (None, ""):
                    self.notes.append("walk_spawns 无法解析，已使用回退出生点")
            cleaned = []
            for sp in spawns:
                x, y = self.probe.clamp_xy(float(sp["pos"][0]), float(sp["pos"][1]))
                floor = float(self.probe.floor_at(x, y))
                z = max(float(sp["pos"][2]), floor)
                cleaned.append({"name": sp["name"], "pos": (float(x), float(y), float(z)),
                                "yaw": float(sp["yaw"]), "pitch": float(sp["pitch"])})
            self.spawns = cleaned
            di_raw = scene.get("walk_default", 0)
            try:
                di = int(di_raw)
            except Exception:
                di = 0
            if di < 0 or di >= len(self.spawns):
                self.notes.append("walk_default=%r 越界，已回退到 0" % (di_raw,))
                di = 0
            self.default_index = di

            # camera ------------------------------------------------------------------
            self._setup_camera(scene)

            # state at the default spawn ------------------------------------------------
            sp = self.spawns[self.default_index]
            self.state = WalkerState(mode="third", spawn_index=self.default_index,
                                     eye_height=self.eye_height)
            self.state.place(sp["pos"][0], sp["pos"][1], sp["pos"][2],
                             sp["yaw"], sp["pitch"], self.probe)
            self.state.spawn_index = self.default_index
            self.toast_text = sp["name"]
            self.toast_kind = "welcome"
            self.toast_until = time.monotonic() + 2.8

            # avatar --------------------------------------------------------------------
            if make_avatar:
                self._setup_avatar(scene)

            # first sync (camera snap, avatar pose & visibility) --------------------------
            self._sync_visuals(0.0, snap=True)
            print("[SDU Walk] runtime ready: camera=%s, collision=%s (%s), spawns=%d (default %d), avatar=%s"
                  % (getattr(self.cam, "name", "?"), getattr(self.probe, "source_name", "") or "flat-plane",
                     "BVH" if getattr(self.probe, "bvh", None) is not None else "fallback",
                     len(self.spawns), self.default_index,
                     (self._avatar.root.name if self._avatar and self._avatar.root else "none")))
            for note in self.notes:
                print("[SDU Walk] note:", note)

        # -- construction helpers ---------------------------------------------------------
        def _fallback_spawns(self, scene):
            cam = scene.camera
            if cam is not None:
                try:
                    vl = bpy.context.view_layer
                    if vl is not None:
                        vl.update()
                    mw = cam.matrix_world.copy()
                    pos = mw.translation
                    q = mw.to_quaternion()
                    fwd = q @ Vector((0.0, 0.0, -1.0))
                    yaw, pitch = yaw_pitch_from_forward(fwd.x, fwd.y, fwd.z)
                    x, y = self.probe.clamp_xy(float(pos.x), float(pos.y))
                    z = float(self.probe.floor_at(x, y))
                    return [{"name": "当前位置", "pos": (x, y, z), "yaw": yaw,
                             "pitch": max(-70.0, min(25.0, pitch))}]
                except Exception:
                    traceback.print_exc()
            return [{"name": "默认出生点",
                     "pos": (0.0, 0.0, float(self.probe.floor_at(0.0, 0.0))),
                     "yaw": 0.0, "pitch": 0.0}]

        def _setup_camera(self, scene):
            cam = scene.camera
            if cam is not None and cam.type == 'CAMERA':
                self.cam = cam
                data = cam.data
                self._cam_state = {"obj": cam, "data": data,
                                   "matrix": cam.matrix_basis.copy(),
                                   "mode": cam.rotation_mode,
                                   "lens": float(data.lens), "type": data.type,
                                   "clip_start": float(data.clip_start),
                                   "clip_end": float(data.clip_end)}
            else:
                self._prev_scene_camera = cam
                data = bpy.data.cameras.new("SDU_Walk_Camera")
                cam = bpy.data.objects.new("SDU_Walk_Camera", data)
                scene.collection.objects.link(cam)
                scene.camera = cam
                self.cam = cam
                self._created_cam = cam
            try:
                cam.rotation_mode = 'XYZ'
            except Exception:
                traceback.print_exc()
            try:
                data = cam.data
                data.type = 'PERSP'
                data.lens = LENS_THIRD
                if self._cam_state is None:
                    data.sensor_width = 36.0
                    data.sensor_fit = 'AUTO'
                    data.clip_start = 0.05
                    data.clip_end = 3000.0
                else:
                    data.clip_start = min(float(data.clip_start), 0.08)
                    data.clip_end = max(float(data.clip_end), 1500.0)
            except Exception:
                traceback.print_exc()

        def _setup_avatar(self, scene):
            try:
                existing = _find_existing_avatar()
            except Exception:
                traceback.print_exc()
                existing = None
            if existing is not None:
                self._avatar = existing
                self.avatar_reused = True
                print("[SDU Walk] 复用已有 SDU_Explorer 对象（退出时还原其变换与可见性）")
                return
            try:
                self._avatar = create_explorer_avatar(scene, self.eye_height)
            except Exception:
                traceback.print_exc()
                self._avatar = None
                self._avatar_error = "avatar creation failed"
                self.notes.append("角色创建失败，漫游仍可继续（无可见角色）")

        # -- input / actions --------------------------------------------------------------
        def look(self, dx_px, dy_px):
            return self.state.look(dx_px, dy_px)

        def toggle_view(self):
            self.state.toggle_mode()
            self._cam_actual = None
            self._cam_squeezed = False
            self._avatar_shown = None
            self._sync_visuals(0.0, snap=True)
            return self.state.mode

        def teleport(self, index, announce=True):
            try:
                index = int(index)
            except Exception:
                return False
            if index < 0 or index >= len(self.spawns):
                return False
            sp = self.spawns[index]
            x, y = self.probe.clamp_xy(sp["pos"][0], sp["pos"][1])
            self.state.place(x, y, sp["pos"][2], sp["yaw"], sp["pitch"], self.probe)
            self.state.spawn_index = index
            self._cam_actual = None
            self._cam_squeezed = False
            self._avatar_shown = None
            self._sync_visuals(0.0, snap=True)
            if announce:
                self.toast_text = sp["name"]
                self.toast_kind = "arrive"
                self.toast_until = time.monotonic() + 2.4
            return True

        def reset(self):
            idx = self.state.spawn_index
            if not isinstance(idx, int) or idx < 0 or idx >= len(self.spawns):
                idx = self.default_index
            ok = self.teleport(idx, announce=False)
            if ok:
                self.toast_text = self.spawns[idx]["name"]
                self.toast_kind = "reset"
                self.toast_until = time.monotonic() + 2.0
            return ok

        def cycle_spawn(self, step=1):
            n = len(self.spawns)
            if n <= 0:
                return None
            idx = (int(self.state.spawn_index) + int(step)) % n
            self.teleport(idx)
            return idx

        # -- per-frame update ---------------------------------------------------------------
        def update(self, dt, inp=None):
            if self._cleaned:
                return
            try:
                dt = float(dt or 0.0)
            except Exception:
                dt = 0.0
            if dt < 0.0:
                dt = 0.0
            if dt > MAX_FRAME_DT:
                dt = MAX_FRAME_DT
            if inp is None:
                inp = InputState()
            try:
                self.state.step(dt, inp, self.probe)
            except Exception:
                self._note_error("step")
            self._sync_visuals(dt, snap=False)
            self._ticks += 1

        def _note_error(self, key):
            n = self._err_counts.get(key, 0) + 1
            self._err_counts[key] = n
            if n <= 2:
                traceback.print_exc()

        def _sync_visuals(self, dt, snap=False):
            try:
                self._sync_camera(dt, snap=snap)
            except Exception:
                self._note_error("camera")
            try:
                self._sync_avatar(dt, snap=snap)
            except Exception:
                self._note_error("avatar")
            try:
                self._apply_avatar_visibility(force=bool(snap))
            except Exception:
                self._note_error("visibility")

        def _sync_camera(self, dt, snap=False):
            cam = self.cam
            if cam is None:
                return
            st = self.state
            eye = self.eye_height
            data = cam.data
            if st.mode == "first":
                bob = math.sin(st.bob_phase * 2.0) * BOB_FIRST_AMP * st.bob_weight
                pos = (st.x, st.y, st.z + eye + bob)
                cam.location = pos
                cam.rotation_mode = 'XYZ'
                cam.rotation_euler = camera_euler_xyz(st.yaw, st.pitch)
                self._cam_actual = pos
                self._cam_squeezed = False
                if abs(float(data.lens) - LENS_FIRST) > 1e-4:
                    data.lens = LENS_FIRST
                return

            bob = math.sin(st.bob_phase * 2.0) * BOB_THIRD_AMP * st.bob_weight
            pivot = (st.x, st.y, st.z + eye * THIRD_PIVOT_FRACTION + bob)
            vd = view_dir(st.yaw, st.pitch)
            back = (-vd[0], -vd[1], -vd[2])
            allowed = THIRD_DISTANCE
            try:
                hit = self.probe.ray_distance(pivot, back, THIRD_DISTANCE + 0.05)
            except Exception:
                hit = None
            if hit is not None and hit < THIRD_DISTANCE:
                allowed = max(THIRD_MIN_DISTANCE, float(hit) - THIRD_CAM_MARGIN)
                if allowed > THIRD_DISTANCE:
                    allowed = THIRD_DISTANCE
            desired = [pivot[0] + back[0] * allowed, pivot[1] + back[1] * allowed,
                       pivot[2] + back[2] * allowed]
            hard = allowed < THIRD_DISTANCE - 1e-6
            floor = float(self.probe.floor_at(desired[0], desired[1])) + THIRD_FLOOR_CLEARANCE
            if desired[2] < floor:
                desired[2] = floor
                hard = True

            if self._cam_squeezed:
                self._cam_squeezed = allowed < THIRD_UNSQUEEZE_DISTANCE
            else:
                self._cam_squeezed = allowed < THIRD_SQUEEZE_DISTANCE

            if snap or self._cam_actual is None or hard:
                actual = (desired[0], desired[1], desired[2])
            else:
                k = 1.0 - math.exp(-CAMERA_SMOOTH * max(float(dt), 0.0))
                ca = self._cam_actual
                actual = (ca[0] + (desired[0] - ca[0]) * k,
                          ca[1] + (desired[1] - ca[1]) * k,
                          ca[2] + (desired[2] - ca[2]) * k)
            f2 = float(self.probe.floor_at(actual[0], actual[1])) + THIRD_FLOOR_CLEARANCE * 0.75
            if actual[2] < f2:
                actual = (actual[0], actual[1], f2)
            self._cam_actual = actual
            cam.location = actual
            cam.rotation_mode = 'XYZ'
            dv = Vector((pivot[0] - actual[0], pivot[1] - actual[1], pivot[2] - actual[2]))
            if dv.length > 1e-6:
                cam.rotation_euler = dv.to_track_quat('-Z', 'Y').to_euler('XYZ')
            if abs(float(data.lens) - LENS_THIRD) > 1e-4:
                data.lens = LENS_THIRD

        def _sync_avatar(self, dt, snap=False):
            av = self._avatar
            if av is None or av.root is None:
                return
            st = self.state
            k = 1.0 if (snap or dt <= 0.0) else (1.0 - math.exp(-AVATAR_LERP * float(dt)))
            bobz = abs(math.sin(st.bob_phase)) * 0.020 * st.bob_weight if st.on_ground else 0.0
            av.root.location = (st.x, st.y, st.z + bobz)
            if av.root.rotation_mode != 'XYZ':
                av.root.rotation_mode = 'XYZ'
            av.root.rotation_euler = (0.0, 0.0, math.radians(-st.heading))

            speed = math.hypot(st.vx, st.vy)
            if st.on_ground:
                amp = clamp(speed / WALK_SPEED, 0.0, 1.0) * st.bob_weight
                swing = math.sin(st.bob_phase) * 0.62 * amp
                targets = {"LegR": swing, "LegL": -swing,
                           "ArmR": -swing * 0.70, "ArmL": swing * 0.70}
            else:
                targets = {"LegR": 0.34, "LegL": -0.26, "ArmR": 0.40, "ArmL": 0.40}
            for key, target in targets.items():
                obj = av.limbs.get(key)
                if obj is None:
                    continue
                try:
                    if obj.rotation_mode != 'XYZ':
                        obj.rotation_mode = 'XYZ'
                    rot = obj.rotation_euler
                    nx = rot.x + (target - rot.x) * k
                    rot.x = nx
                    obj.rotation_euler = rot
                except Exception:
                    pass
            ring = av.ring
            if ring is not None:
                try:
                    ring.location = (st.x, st.y, float(st.support_z) + 0.02)
                    if ring.rotation_mode != 'XYZ':
                        ring.rotation_mode = 'XYZ'
                    ring.rotation_euler = (0.0, 0.0, math.radians(-st.heading))
                except Exception:
                    pass

        def _apply_avatar_visibility(self, force=False):
            av = self._avatar
            if av is None:
                return
            want = (self.state.mode == "third") and (not self._cam_squeezed)
            if (not force) and self._avatar_shown == want:
                return
            self._avatar_shown = want
            for obj in av.objects:
                try:
                    obj.hide_set(not want)
                except Exception:
                    pass

        # -- cleanup --------------------------------------------------------------------------
        def _cleanup_avatar(self):
            av = self._avatar
            self._avatar = None
            if av is None:
                return
            if av.created:
                for obj in av.objects:
                    try:
                        bpy.data.objects.remove(obj, do_unlink=True)
                    except Exception:
                        pass
                for mesh in av.meshes:
                    try:
                        if mesh.users == 0:
                            bpy.data.meshes.remove(mesh)
                    except Exception:
                        pass
                for mat in av.materials:
                    try:
                        if mat.users == 0:
                            bpy.data.materials.remove(mat)
                    except Exception:
                        pass
                if av.collection is not None:
                    try:
                        bpy.data.collections.remove(av.collection)
                    except Exception:
                        pass
            else:
                for obj, info in av.saved.items():
                    try:
                        obj.rotation_mode = info["mode"]
                    except Exception:
                        pass
                    try:
                        if info.get("matrix") is not None:
                            obj.matrix_basis = info["matrix"]
                    except Exception:
                        pass
                    try:
                        obj.hide_set(bool(info["hide"]))
                    except Exception:
                        pass

        def _restore_camera(self):
            info = self._cam_state
            if self._created_cam is not None:
                c = self._created_cam
                self._created_cam = None
                data = getattr(c, "data", None)
                try:
                    self.scene.camera = self._prev_scene_camera
                except Exception:
                    pass
                try:
                    bpy.data.objects.remove(c, do_unlink=True)
                except Exception:
                    traceback.print_exc()
                try:
                    if data is not None and data.users == 0:
                        bpy.data.cameras.remove(data)
                except Exception:
                    pass
            elif info is not None:
                try:
                    self.scene.camera = info["obj"]
                except Exception:
                    pass
                obj = info["obj"]
                data = info["data"]
                try:
                    obj.rotation_mode = info["mode"]
                    obj.matrix_basis = info["matrix"]
                except Exception:
                    traceback.print_exc()
                try:
                    data.lens = info["lens"]
                    data.type = info["type"]
                    data.clip_start = info["clip_start"]
                    data.clip_end = info["clip_end"]
                except Exception:
                    traceback.print_exc()
            self.cam = None

        def cleanup(self):
            if self._cleaned:
                return
            self._cleaned = True
            try:
                self._cleanup_avatar()
            except Exception:
                traceback.print_exc()
            try:
                self._restore_camera()
            except Exception:
                traceback.print_exc()

    # ------------------------------------------------------------------------------------
    # HUD drawing (blf only — no gpu shaders, every failure is swallowed)
    # ------------------------------------------------------------------------------------

    def _draw_text(fid, x, y, text, size, color, shadow=True):
        if not text:
            return
        blf.size(fid, float(size))
        if shadow:
            blf.color(fid, 0.015, 0.02, 0.03, 1.0)
            blf.position(fid, x + 1.2, y - 1.2, 0.0)
            blf.draw(fid, text)
        blf.color(fid, float(color[0]), float(color[1]), float(color[2]), 1.0)
        blf.position(fid, x, y, 0.0)
        blf.draw(fid, text)

    def _draw_walk_hud(hud):
        """POST_PIXEL draw callback for an active session.  Never raises."""
        try:
            if not hud.get("active"):
                return
            try:
                win = getattr(bpy.context, "window", None)
                if win is not None and win.as_pointer() != hud.get("window_ptr"):
                    return
            except Exception:
                pass
            region = getattr(bpy.context, "region", None)
            try:
                w = float(region.width)
                h = float(region.height)
            except Exception:
                w, h = 900.0, 600.0
            if w < 40.0 or h < 40.0:
                return
            fid = int(hud.get("font", 0) or 0)
            s = float(hud.get("scale", 1.0) or 1.0)
            if not math.isfinite(s) or s <= 0.2:
                s = 1.0
            ivory = (0.97, 0.92, 0.80)
            amber = (1.0, 0.72, 0.42)
            pale = (0.86, 0.87, 0.85)
            dim = (0.74, 0.77, 0.80)

            if h > 150.0:
                x = 18.0 * s
                y = h - 26.0 * s
                _draw_text(fid, x, y, hud.get("brand", ""), 19.0 * s, ivory)
                y -= 25.0 * s
                _draw_text(fid, x, y, hud.get("sub", ""), 13.0 * s, amber)
                y -= 23.0 * s
                _draw_text(fid, x, y, hud.get("hint1", ""), 12.0 * s, pale)
                y -= 19.0 * s
                _draw_text(fid, x, y, hud.get("hint2", ""), 12.0 * s, dim)

            place = hud.get("place", "")
            if place:
                blf.size(fid, 15.0 * s)
                pw = blf.dimensions(fid, place)[0]
                _draw_text(fid, max(10.0, (w - pw) * 0.5), 26.0 * s, place, 15.0 * s, ivory)
            toast = hud.get("toast", "")
            if toast:
                blf.size(fid, 23.0 * s)
                tw = blf.dimensions(fid, toast)[0]
                _draw_text(fid, max(10.0, (w - tw) * 0.5), 72.0 * s, toast, 23.0 * s, amber)
        except Exception:
            pass  # HUD errors must never disturb walking

    def _draw_idle_hint():
        """Bottom-left 'press F8' hint shown for injected files while no session is running."""
        try:
            if _ACTIVE is not None:
                return
            scene = getattr(bpy.context, "scene", None)
            if scene is None:
                return
            try:
                if not bool(scene.get("walkthrough_installed")):
                    return
            except Exception:
                return
            region = getattr(bpy.context, "region", None)
            try:
                w = float(region.width)
                h = float(region.height)
            except Exception:
                return
            if w < 120.0 or h < 80.0:
                return
            reg = _get_registry()
            use_cjk = bool(getattr(reg, "font_loaded", False))
            fid = int(getattr(reg, "font_id", 0) or 0)
            try:
                scale = float(bpy.context.preferences.system.ui_scale)
            except Exception:
                scale = 1.0
            if not math.isfinite(scale) or scale < 0.8 or scale > 3.0:
                scale = 1.0
            if use_cjk:
                line1 = "F8  开始校园漫游  ·  第三人称 / 第一人称"
                line2 = "或按 F3 搜索  “SDU: Start Walkthrough”"
            else:
                line1 = "F8  Start Campus Walk  ·  Third / First Person"
                line2 = "or press F3 and search  SDU: Start Walkthrough"
            x = 16.0 * scale
            _draw_text(fid, x, 16.0 * scale, line2, 11.0 * scale, (0.74, 0.77, 0.80))
            _draw_text(fid, x, 34.0 * scale, line1, 14.0 * scale, (0.97, 0.92, 0.80))
        except Exception:
            pass

    # ------------------------------------------------------------------------------------
    # Registration (operator, keymap, font, idle hint) — persistent session registry
    # ------------------------------------------------------------------------------------

    _REGISTRY_NAME = "_sdu_walkthrough_registry"
    _ACTIVE = None  # the running SDU_OT_walk_start instance, if any
    _CLASSES = []

    def _get_registry():
        reg = sys.modules.get(_REGISTRY_NAME)
        if reg is None:
            reg = types.ModuleType(_REGISTRY_NAME)
            reg.hint_handle = None
            reg.active = None
            reg.font_id = 0
            reg.font_loaded = False
            reg.font_path = ""
            reg.classes = []
            sys.modules[_REGISTRY_NAME] = reg
        return reg

    def _candidate_keyconfigs():
        out = []
        try:
            wm = bpy.context.window_manager
            if wm is None:
                return out
            for nm in ("addon", "user"):
                kc = getattr(wm.keyconfigs, nm, None)
                if kc is not None and kc not in out:
                    out.append(kc)
        except Exception:
            pass
        return out

    def _remove_keymap_items():
        for kc in _candidate_keyconfigs():
            try:
                for km in kc.keymaps:
                    for kmi in list(km.keymap_items):
                        if kmi.idname == OP_ID:
                            try:
                                km.keymap_items.remove(kmi)
                            except Exception:
                                pass
            except Exception:
                pass

    def _register_keymap_items():
        cands = _candidate_keyconfigs()
        if not cands:
            return False
        kc = None
        for c in cands:
            if getattr(c, "name", "").endswith("addon"):
                kc = c
                break
        if kc is None:
            kc = cands[0]
        km = kc.keymaps.new(name="3D View", space_type='VIEW_3D')
        kmi = km.keymap_items.new(idname=OP_ID, type=TOGGLE_KEY, value='PRESS')
        try:
            kmi.active = True
        except Exception:
            pass
        return True

    def _load_hud_font(reg):
        """Load a CJK-capable system font through blf once per interpreter; else ASCII HUD."""
        if getattr(reg, "font_loaded", False):
            return True
        paths = []
        env = os.environ.get("SDU_WALK_FONT", "").strip()
        if env:
            paths.append(env)
        paths.extend(CJK_FONT_CANDIDATES)
        for p in paths:
            try:
                if not os.path.exists(p):
                    continue
                fid = blf.load(p)
                if fid is not None and int(fid) > 0:
                    reg.font_id = int(fid)
                    reg.font_loaded = True
                    reg.font_path = p
                    print("[SDU Walk] HUD font: %s (id %d)" % (p, int(fid)))
                    return True
            except Exception:
                continue
        reg.font_id = 0
        reg.font_loaded = False
        print("[SDU Walk] 未找到中文字体，HUD 使用英文 (no CJK system font found; HUD falls back to English)")
        return False

    def _operator_window_alive(op):
        try:
            win = op._window
            wm = bpy.context.window_manager
            if win is None or wm is None:
                return False
            return any(win == w for w in wm.windows)
        except Exception:
            return False

    def register():
        """Register the operator, F8 keymap and idle hint.  Safe to call repeatedly."""
        if not HAS_BPY:
            return False
        reg = _get_registry()
        active = getattr(reg, "active", None)
        if active is not None:
            if _operator_window_alive(active):
                print("[SDU Walk] 漫游正在运行；请先按 Esc / Q / F8 退出，再重新注册脚本。")
                return False
            # stale session left over from a closed window / previous file: clean it up
            try:
                active._finish(from_register=True)
            except Exception:
                pass
            reg.active = None
            try:
                if getattr(active, "_draw_handle", None) is not None:
                    bpy.types.SpaceView3D.draw_handler_remove(active._draw_handle, 'WINDOW')
            except Exception:
                pass
            try:
                if getattr(active, "_timer", None) is not None and getattr(active, "_wm", None) is not None:
                    active._wm.event_timer_remove(active._timer)
            except Exception:
                pass

        # remove the idle hint registered by the previous execution of this script
        if getattr(reg, "hint_handle", None) is not None:
            try:
                bpy.types.SpaceView3D.draw_handler_remove(reg.hint_handle, 'WINDOW')
            except Exception:
                pass
            reg.hint_handle = None

        _remove_keymap_items()

        for cls in _CLASSES:
            old = getattr(bpy.types, cls.__name__, None)
            if old is not None:
                if old is cls:
                    continue
                try:
                    bpy.utils.unregister_class(old)
                except Exception:
                    pass
            try:
                bpy.utils.register_class(cls)
            except Exception:
                traceback.print_exc()
        reg.classes = list(_CLASSES)

        try:
            _register_keymap_items()
        except Exception:
            traceback.print_exc()
            print("[SDU Walk] F8 keymap registration failed; use F3 operator search instead.")

        try:
            _load_hud_font(reg)
        except Exception:
            traceback.print_exc()

        try:
            reg.hint_handle = bpy.types.SpaceView3D.draw_handler_add(
                _draw_idle_hint, (), 'WINDOW', 'POST_PIXEL')
        except Exception:
            traceback.print_exc()
            reg.hint_handle = None

        print("[SDU Walk] registered (v%s): press %s in the 3D Viewport to start; "
              "or F3 -> 'SDU: Start Walkthrough / 开始或退出校园漫游'." % (VERSION, TOGGLE_KEY))
        try:
            for w in bpy.context.window_manager.windows:
                for a in w.screen.areas:
                    if a.type == 'VIEW_3D':
                        a.tag_redraw()
        except Exception:
            pass
        return True

    def unregister():
        """Stop any active session, remove keymap / idle hint and unregister the operator."""
        if not HAS_BPY:
            return False
        reg = _get_registry()
        active = getattr(reg, "active", None)
        if active is not None:
            try:
                active._finish()
            except Exception:
                pass
            reg.active = None
        if getattr(reg, "hint_handle", None) is not None:
            try:
                bpy.types.SpaceView3D.draw_handler_remove(reg.hint_handle, 'WINDOW')
            except Exception:
                pass
            reg.hint_handle = None
        _remove_keymap_items()
        for cls in list(getattr(reg, "classes", []) or []) + list(_CLASSES):
            old = getattr(bpy.types, cls.__name__, None)
            if old is not None:
                try:
                    bpy.utils.unregister_class(old)
                except Exception:
                    pass
        reg.classes = []
        print("[SDU Walk] unregistered.")
        return True

    import blf  # noqa: E402  (only needed on the Blender path; imported after HAS_BPY check)

    # ------------------------------------------------------------------------------------
    # Modal operator
    # ------------------------------------------------------------------------------------

    class SDU_OT_walk_start(bpy.types.Operator):
        """Start / stop the SDU campus walkthrough (third- or first-person explorer).

        Press F8 in the 3D Viewport.  While walking, mouse look is captured; press
        Esc, Q or F8 to exit and restore the camera, cursor and viewport.
        """
        bl_idname = OP_ID
        bl_label = "SDU: Start Walkthrough / 开始或退出校园漫游"
        bl_description = ("开始 / 退出山东大学校园交互漫游（第三人称探索员 / 第一人称；"
                          "WASD 移动、鼠标环顾、Shift 奔跑、Space 跳跃、V 切换视角、1-9/Tab 传送）")
        bl_options = {'REGISTER'}

        @classmethod
        def poll(cls, context):
            try:
                if context.window is not None:
                    return True
                wm = getattr(context, "window_manager", None)
                return bool(wm is not None and getattr(wm, "windows", None))
            except Exception:
                return False

        # -- helpers ----------------------------------------------------------------------
        def _warp_center(self):
            try:
                win = self._window
                win.cursor_warp(int(win.width) // 2, int(win.height) // 2)
            except Exception:
                pass

        def request_exit(self):
            self._exit_requested = True

        def _after_action(self):
            self._refresh_hud()
            try:
                self._area.tag_redraw()
            except Exception:
                pass

        def _refresh_hud(self):
            try:
                rt = self._runtime
                st = rt.state
                hud = self._hud
                cjk = self._use_cjk
                if cjk:
                    campus = rt.campus_name or "山东大学"
                    if rt.campus_city and rt.campus_city not in campus:
                        campus = campus + " · " + rt.campus_city
                    hud["brand"] = "SDU CAMPUS WALK  ·  " + campus
                else:
                    hud["brand"] = "SDU CAMPUS WALK"
                if cjk:
                    mode = "第一人称" if st.mode == "first" else "第三人称"
                else:
                    mode = "First Person" if st.mode == "first" else "Third Person"
                speed = math.hypot(st.vx, st.vy)
                if not st.on_ground:
                    motion = "腾空" if cjk else "Airborne"
                elif speed < 0.2:
                    motion = "站立" if cjk else "Standing"
                elif speed > (WALK_SPEED + RUN_SPEED) * 0.5:
                    motion = "奔跑" if cjk else "Running"
                else:
                    motion = "步行" if cjk else "Walking"
                sub = mode + "  ·  " + motion
                if speed > 0.2:
                    sub += "  ·  %.1f m/s" % speed
                hud["sub"] = sub
                if cjk:
                    hud["hint1"] = ("WASD 移动  ·  鼠标 环顾  ·  Shift 奔跑  ·  Space 跳跃  ·  "
                                    "V 第一/第三人称")
                    hud["hint2"] = ("1–9 传送  ·  Tab / T 下一景点  ·  R 回到景点  ·  "
                                    "Q / Esc / " + TOGGLE_KEY + " 退出")
                else:
                    hud["hint1"] = ("WASD Move  ·  Mouse Look  ·  Shift Run  ·  Space Jump  ·  "
                                    "V View")
                    hud["hint2"] = ("1-9 Teleport  ·  Tab / T Next Stop  ·  R Reset  ·  "
                                    "Q / Esc / " + TOGGLE_KEY + " Exit")
                idx = int(st.spawn_index)
                count = len(rt.spawns)
                if idx < 0 or idx >= count:
                    idx = 0
                name = rt.spawns[idx]["name"] if count else "-"
                if cjk:
                    hud["place"] = "地点 %d/%d  ·  %s" % (idx + 1, count, name)
                else:
                    shown = name if name.isascii() else ("Stop %d" % (idx + 1))
                    hud["place"] = "Stop %d/%d  ·  %s" % (idx + 1, count, shown)
                # transient toast
                toast = ""
                if rt.toast_text and time.monotonic() < rt.toast_until:
                    shown = rt.toast_text if (cjk or rt.toast_text.isascii()) else ("Stop %d" % (idx + 1))
                    if cjk:
                        verbs = {"arrive": "到达", "reset": "回到", "welcome": "欢迎来到"}
                        toast = verbs.get(rt.toast_kind, "到达") + "  ·  " + shown
                    else:
                        verbs = {"arrive": "Arrived at", "reset": "Back at", "welcome": "Welcome to"}
                        toast = verbs.get(rt.toast_kind, "Arrived at") + "  ·  " + shown
                hud["toast"] = toast
            except Exception:
                # never let HUD text generation break input handling
                traceback.print_exc()

        def _print_controls(self):
            rt = self._runtime
            print("")
            print("=" * 72)
            print(" SDU CAMPUS WALK %s  —  校园漫游已开始 (F8 / Esc / Q 退出)" % VERSION)
            print("=" * 72)
            print("  移动: W A S D   |  环顾: 鼠标 (或方向键)   |  奔跑: Shift   |  慢走: Ctrl")
            print("  跳跃: Space     |  切换视角: V (第三人称 / 第一人称)")
            print("  传送: 1-9 对应前 9 个 spawn；Tab / T 下一个景点；Shift+Tab 上一个")
            print("  复位: R 回到当前景点出生点   |   退出: Esc / Q / %s" % TOGGLE_KEY)
            print("  景点: %d 个，默认 #%d；当前: #%d %s"
                  % (len(rt.spawns), rt.default_index + 1, rt.state.spawn_index + 1,
                     rt.spawns[rt.state.spawn_index]["name"]))
            for i, sp in enumerate(rt.spawns):
                print("    %s %s  %s  (yaw %.0f, pitch %.0f)"
                      % ("*" if i == rt.state.spawn_index else " ", ("%d." % (i + 1)).ljust(3),
                         sp["name"], sp["yaw"], sp["pitch"]))
            print("  HUD: 左上角操作提示，底部显示当前景点；%s"
                  % ("中文 HUD 字体已加载" if self._use_cjk else "ASCII HUD (no CJK font)"))
            if rt.notes:
                for n in rt.notes:
                    print("  note:", n)
            print("=" * 72)
            print("")

        # -- operator entry points --------------------------------------------------------
        def _begin(self, context):
            """Shared start logic for invoke().  Returns True when the modal session is up."""
            global _ACTIVE
            wm = context.window_manager
            window = getattr(context, "window", None)
            if window is None and wm is not None:
                # e.g. invoked from a bpy.app.timers callback / autostart: no context.window
                try:
                    wins = list(wm.windows)
                    window = wins[0] if wins else None
                except Exception:
                    window = None
            if window is None or wm is None:
                self.report({'ERROR'}, "No window context / 无法启动：需要 Blender 窗口")
                return False
            reg = _get_registry()

            # Toggle behaviour: if a session is alive, ask it to finish instead of stacking.
            active = getattr(reg, "active", None)
            if active is not None:
                if _operator_window_alive(active):
                    active.request_exit()
                    return False
                try:
                    active._finish(from_register=True)
                except Exception:
                    pass
                reg.active = None

            # Resolve a 3D Viewport (fall back to any VIEW_3D area of the window).
            area = getattr(context, "area", None)
            if area is None or getattr(area, "type", None) != 'VIEW_3D':
                area = None
                try:
                    for a in window.screen.areas:
                        if a.type == 'VIEW_3D':
                            area = a
                            break
                except Exception:
                    area = None
            if area is None:
                self.report({'ERROR'}, "需要一个 3D 视图 (3D Viewport) 才能开始漫游 / open a 3D View")
                return False
            region = None
            try:
                for r in area.regions:
                    if r.type == 'WINDOW':
                        region = r
                        break
            except Exception:
                region = None
            space = None
            try:
                sp = area.spaces.active
                if sp is not None and sp.type == 'VIEW_3D':
                    space = sp
                else:
                    for s in area.spaces:
                        if s.type == 'VIEW_3D':
                            space = s
                            break
            except Exception:
                space = None
            rv3d = getattr(space, "region_3d", None) if space is not None else None
            scene = getattr(window, "scene", None) or context.scene
            if scene is None:
                self.report({'ERROR'}, "No active scene / 没有活动场景")
                return False

            # initialise every attribute _finish() may touch BEFORE doing fallible work
            self._window = window
            self._wm = wm
            self._area = area
            self._region = region
            self._space = space
            self._rv3d = rv3d
            self._prev_perspective = None
            self._prev_space_camera = None
            self._timer = None
            self._draw_handle = None
            self._finished = False
            self._exit_requested = False
            self._runtime = None
            self._tracker = InputTracker()
            self._last_tick = time.monotonic()
            self._use_cjk = False
            self._hud = None
            # Capture view state BEFORE WalkRuntime, which may have to create a temporary
            # camera when the scene has none (and thus change scene/space camera pointers).
            try:
                if space is not None:
                    self._prev_space_camera = getattr(space, "camera", None)
                if rv3d is not None:
                    self._prev_perspective = rv3d.view_perspective
            except Exception:
                self._prev_space_camera = None
                self._prev_perspective = None

            try:
                self._runtime = WalkRuntime(scene)
            except Exception:
                traceback.print_exc()
                self.report({'ERROR'}, "漫游初始化失败，详见控制台 / walkthrough init failed")
                self._finish()
                return False

            reg = _get_registry()
            self._use_cjk = bool(getattr(reg, "font_loaded", False))
            try:
                ui_scale = float(context.preferences.system.ui_scale)
            except Exception:
                ui_scale = 1.0
            if not math.isfinite(ui_scale) or ui_scale < 0.7 or ui_scale > 3.0:
                ui_scale = 1.0
            self._hud = {
                "active": True,
                "window_ptr": int(window.as_pointer()),
                "font": int(getattr(reg, "font_id", 0) or 0),
                "use_cjk": self._use_cjk,
                "scale": ui_scale,
                "brand": "", "sub": "", "hint1": "", "hint2": "", "place": "", "toast": "",
            }
            try:
                self._draw_handle = bpy.types.SpaceView3D.draw_handler_add(
                    _draw_walk_hud, (self._hud,), 'WINDOW', 'POST_PIXEL')
            except Exception:
                traceback.print_exc()
                self._draw_handle = None
            try:
                self._timer = wm.event_timer_add(1.0 / 60.0, window=window)
            except Exception:
                traceback.print_exc()
                self._timer = None
            if self._draw_handle is None or self._timer is None:
                self.report({'ERROR'}, "无法创建 HUD/计时器 / could not start walkthrough timer")
                self._finish()
                return False

            # switch the viewport to the driven camera, capture the cursor
            try:
                if self._space is not None:
                    # an explicit space camera would override scene.camera in camera view
                    try:
                        self._space.camera = self._runtime.cam
                    except Exception:
                        traceback.print_exc()
                if self._rv3d is not None and self._prev_perspective is not None:
                    self._rv3d.view_perspective = 'CAMERA'
            except Exception:
                traceback.print_exc()
            # Blender 5.2 dropped 'HIDE' from the cursor enum: 'NONE' hides the cursor.
            # Try the modern value first and fall back for older/newer enum variants.
            for _cursor_kind in ("NONE", "HIDE"):
                try:
                    window.cursor_modal_set(_cursor_kind)
                    break
                except Exception:
                    continue
            self._warp_center()

            self._tracker.clear()
            self._refresh_hud()
            self._last_tick = time.monotonic()
            _ACTIVE = self
            reg.active = self
            self._print_controls()
            try:
                self._area.tag_redraw()
            except Exception:
                pass
            self.report({'INFO'}, "校园漫游已开始 — WASD 移动 · 鼠标环顾 · V 切换视角 · Esc/Q/F8 退出")
            return True

        def invoke(self, context, event):
            if getattr(context.window_manager, "windows", None) is None:
                return {'CANCELLED'}
            if not self._begin(context):
                return {'CANCELLED'}
            return {'RUNNING_MODAL'}

        def execute(self, context):
            # Modal sessions must be started via invoke (F8, operator search, or
            # bpy.ops.sdu.walk_start('INVOKE_DEFAULT')).  A plain Python call is not enough.
            self.report({'INFO'}, "请按 F8，或在 3D 视图操作搜索里运行：SDU: Start Walkthrough / 开始或退出校园漫游")
            return {'CANCELLED'}

        def modal(self, context, event):
            if self._finished:
                return {'FINISHED'}
            try:
                if self._exit_requested:
                    self._finish()
                    return {'FINISHED'}
                etype = event.type
                if etype == 'TIMER':
                    if self._timer is not None and event.timer == self._timer:
                        if not self._tick():
                            self._finish()
                            return {'CANCELLED'}
                    return {'RUNNING_MODAL'}
                if etype == 'MOUSEMOVE':
                    self._on_mouse(event)
                    return {'RUNNING_MODAL'}
                if etype in ('WINDOW_DEACTIVATE', 'WINDOW_ACTIVATE'):
                    self._tracker.clear()
                    if etype == 'WINDOW_ACTIVATE':
                        self._warp_center()
                    return {'RUNNING_MODAL'}
                value = getattr(event, "value", "")
                if value in ('PRESS', 'RELEASE'):
                    actions = self._tracker.on_key(
                        etype, value,
                        shift=bool(getattr(event, 'shift', False)),
                        ctrl=bool(getattr(event, 'ctrl', False)),
                        is_repeat=bool(getattr(event, 'is_repeat', False)))
                    for act in actions:
                        if act == 'exit':
                            self._finish()
                            return {'FINISHED'}
                        elif act == 'view':
                            self._runtime.toggle_view()
                            self._after_action()
                        elif act == 'reset':
                            self._runtime.reset()
                            self._after_action()
                        elif act == 'next':
                            self._runtime.cycle_spawn(1)
                            self._after_action()
                        elif act == 'prev':
                            self._runtime.cycle_spawn(-1)
                            self._after_action()
                        elif isinstance(act, tuple) and act and act[0] == 'goto':
                            idx = int(act[1])
                            if 0 <= idx < len(self._runtime.spawns):
                                self._runtime.teleport(idx)
                                self._after_action()
                            else:
                                print("[SDU Walk] 本场景只有 %d 个景点，忽略数字键 %d"
                                      % (len(self._runtime.spawns), idx + 1))
                return {'RUNNING_MODAL'}
            except Exception:
                traceback.print_exc()
                try:
                    self._finish()
                except Exception:
                    pass
                return {'CANCELLED'}

        def cancel(self, context):
            try:
                self._finish()
            except Exception:
                pass

        def _on_mouse(self, event):
            try:
                win = self._window
                cx = int(win.width) // 2
                cy = int(win.height) // 2
                dx = int(event.mouse_x) - cx
                dy = int(event.mouse_y) - cy
                if dx or dy:
                    self._runtime.look(dx, dy)
                    try:
                        win.cursor_warp(cx, cy)
                    except Exception:
                        pass
            except Exception:
                traceback.print_exc()

        def _tick(self):
            """One timer tick.  Returns False when the session should end."""
            area = self._area
            window = self._window
            try:
                if area.type != 'VIEW_3D':
                    return False
                if window.screen is None:
                    return False
                if window.scene is not self._runtime.scene:
                    return False
                _w = window.width
            except Exception:
                return False
            now = time.monotonic()
            dt = now - self._last_tick
            self._last_tick = now
            if dt < 0.0:
                dt = 0.0
            if dt > MAX_FRAME_DT:
                dt = MAX_FRAME_DT
            inp = self._tracker.snapshot()
            self._runtime.update(dt, inp)
            self._refresh_hud()
            try:
                area.tag_redraw()
            except Exception:
                pass
            return True

        def _finish(self, from_register=False):
            global _ACTIVE
            if getattr(self, "_finished", False):
                return
            self._finished = True
            # HUD off first
            try:
                if self._hud is not None:
                    self._hud["active"] = False
            except Exception:
                pass
            try:
                if self._draw_handle is not None:
                    bpy.types.SpaceView3D.draw_handler_remove(self._draw_handle, 'WINDOW')
            except Exception:
                pass
            self._draw_handle = None
            try:
                if self._timer is not None and self._wm is not None:
                    self._wm.event_timer_remove(self._timer)
            except Exception:
                pass
            self._timer = None
            try:
                self._window.cursor_modal_restore()
            except Exception:
                pass
            try:
                if self._rv3d is not None and self._prev_perspective:
                    self._rv3d.view_perspective = self._prev_perspective
            except Exception:
                pass
            try:
                if self._space is not None:
                    # may legitimately be None (scene had no camera before); restore regardless
                    self._space.camera = self._prev_space_camera
            except Exception:
                pass
            try:
                if self._runtime is not None:
                    self._runtime.cleanup()
            except Exception:
                traceback.print_exc()
            try:
                self._area.tag_redraw()
            except Exception:
                pass
            try:
                reg = _get_registry()
                if getattr(reg, "active", None) is self:
                    reg.active = None
                if _ACTIVE is self:
                    _ACTIVE = None
            except Exception:
                pass
            if not from_register:
                try:
                    print("[SDU Walk] exit: camera/cursor/view restored, temporary avatar removed.")
                except Exception:
                    pass

    _CLASSES = [SDU_OT_walk_start]

else:  # not running inside Blender — stub registration so the file is import-safe

    def register():
        print("[SDU Walk] register() requires Blender (bpy not available).")
        return False

    def unregister():
        return False


if __name__ == "__main__":
    register()
