#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for the SDU campus walkthrough.

Two layers
----------
1. Pure-logic tests (plain python3): ``python3 test_walkthrough.py``
   Matrix/camera math, InputTracker, WalkerState (walk/run/strafe/jump/collision/slide/
   step-up/bounds/heading/place) against a small pure height-field probe.
2. Blender integration tests: ``Blender -b --factory-startup --python test_walkthrough.py -- --blender``
   Builds a minimal campus scene (ground + 3 buildings + water prism + low platform + 10 spawns,
   collision mesh hidden in 90_Collision), then exercises CollisionWorld, spawn parsing,
   WalkRuntime (avatar creation/cleanup, camera poses & lens, movement, teleport, reset,
   view toggle, jump, water/wall blocking, camera collision, fallbacks) and registration.
   Use ``--scene-out PATH`` to write the generated base scene (optionally with --inject).

``--autoexec-check`` is used by run_tests.sh on an injected .blend opened with
``--enable-autoexec``: verifies auto-registration happened.

Exit code: 0 on success.  Prints ``ALL PURE TESTS PASSED`` / ``ALL BLENDER TESTS PASSED``.
"""

import json
import math
import os
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

try:
    import bpy  # noqa: F401
    HAS_BPY = True
except Exception:
    HAS_BPY = False


# ========================================================================================
# Test framework
# ========================================================================================

class TestFail(AssertionError):
    pass


def check(cond, msg):
    if not cond:
        raise TestFail(msg)


def close(a, b, tol=1e-6):
    return abs(float(a) - float(b)) <= tol


def close3(a, b, tol=1e-5):
    return all(abs(float(x) - float(y)) <= tol for x, y in zip(a, b))


def approx(a, b, tol, msg=""):
    check(abs(float(a) - float(b)) <= tol,
          "%s expected %.5f +/- %.5f, got %.5f" % (msg or "value", b, tol, a))


class Counter:
    def __init__(self, label):
        self.label = label
        self.n = 0

    def run(self, name, fn):
        try:
            fn()
        except Exception as exc:
            print("[%s] FAIL %s: %s: %s" % (self.label, name, type(exc).__name__, exc))
            traceback.print_exc()
            raise
        self.n += 1
        print("[%s] ok   %s" % (self.label, name))


# ========================================================================================
# Pure helpers
# ========================================================================================

def euler_xyz_matrix(rx, ry, rz):
    """3x3 rotation matrix R = Rz(rz) * Ry(ry) * Rx(rx) (Blender XYZ Euler)."""
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)
    Rx = [[1, 0, 0], [0, cx, -sx], [0, sx, cx]]
    Ry = [[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]]
    Rz = [[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]]

    def mm(a, b):
        return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
    return mm(Rz, mm(Ry, Rx))


def matvec(m, v):
    return tuple(sum(m[i][k] * v[k] for k in range(3)) for i in range(3))


class TestProbe:
    """Pure height-field probe used by the WalkerState tests (mirrors CollisionWorld)."""

    def __init__(self, rects, bounds=(-15.0, -12.0, 15.0, 12.0)):
        # rects: [(x0, y0, x1, y1, top), ...]
        self.rects = list(rects)
        self.bounds = bounds

    def floor_at(self, x, y):
        top = 0.0
        for (x0, y0, x1, y1, h) in self.rects:
            if x0 <= x <= x1 and y0 <= y <= y1 and h > top:
                top = h
        return top

    def can_occupy(self, x, y, feet_z, grounded):
        if self.bounds is not None:
            b = self.bounds
            if not (b[0] <= x <= b[2] and b[1] <= y <= b[3]):
                return False
        limit = feet_z + (WALK_MOD.MAX_STEP if grounded else WALK_MOD.AIR_STEP) + 1e-4
        if self.floor_at(x, y) > limit:
            return False
        for px, py in WALK_MOD.circle_points(x, y, WALK_MOD.PLAYER_RADIUS):
            if self.floor_at(px, py) > limit:
                return False
        return True

    def clamp_xy(self, x, y):
        if self.bounds is None:
            return float(x), float(y)
        b = self.bounds
        return min(max(float(x), b[0]), b[2]), min(max(float(y), b[1]), b[3])

    def ray_distance(self, origin, direction, max_dist):
        return None


def make_probe():
    # Main test map (pure): wall at x=+3 (top 10), water at x in [-8,-3] (top 4),
    # low step at x in [-1,1], y in [-10,-4] (top 0.3).  Open area around origin.
    return TestProbe([
        (3.0, -20.0, 10.0, 20.0, 10.0),
        (-8.0, -20.0, -3.0, 20.0, 4.0),
        (-1.0, -10.0, 1.0, -4.0, 0.3),
    ])


WALK_MOD = None


def simulate(state, seconds, inp, probe, dt=1.0 / 60.0):
    """Advance seconds with either a constant InputState or a callable (step_index, dt)->InputState."""
    n = int(round(seconds / dt))
    for i in range(n):
        cur = inp(i, dt) if callable(inp) else inp
        state.step(dt, cur, probe)
    return state


# ========================================================================================
# Pure tests
# ========================================================================================

def run_pure_tests():
    global WALK_MOD
    import walkthrough as wt
    WALK_MOD = wt
    c = Counter("pure")

    def t_camera_euler():
        for yaw, pitch in [(0, 0), (90, 0), (180, 0), (-90, 0), (45, 30), (-135, -40),
                           (270, 10), (359, 89), (17, -70)]:
            rx, ry, rz = wt.camera_euler_xyz(yaw, pitch)
            R = euler_xyz_matrix(rx, ry, rz)
            fwd = matvec(R, (0.0, 0.0, -1.0))
            up = matvec(R, (0.0, 1.0, 0.0))
            exp = wt.view_dir(yaw, pitch)
            check(close3(fwd, exp, 1e-9), "camera forward mismatch yaw=%s pitch=%s: %r vs %r"
                  % (yaw, pitch, fwd, exp))
            check(up[2] > 0.0 or pitch > 89.5, "camera up flipped for yaw=%s pitch=%s: %r"
                  % (yaw, pitch, up))
        # cardinal directions: yaw 0 = +Y north, 90 = +X east, 180 = -Y, -90 = -X
        assert close3(wt.view_dir(0, 0), (0, 1, 0))
        assert close3(wt.view_dir(90, 0), (1, 0, 0))
        assert close3(wt.view_dir(180, 0), (0, -1, 0))
        assert close3(wt.view_dir(-90, 0), (-1, 0, 0))
        assert close3(wt.view_dir(0, 90), (0, 0, 1))
        # inverse conversion
        for yaw, pitch in [(0, 0), (33, 12), (-120, -45), (250, 20), (90, 0)]:
            got = wt.yaw_pitch_from_forward(*wt.view_dir(yaw, pitch))
            approx(wt.angle_delta(got[0], yaw), 0.0, 1e-6, "yaw inverse")
            approx(got[1], pitch, 1e-6, "pitch inverse")
        got = wt.yaw_pitch_from_forward(0, 0, -1)
        approx(got[1], -90.0, 1e-6, "straight-down pitch")

    def t_third_person_pose():
        cam, pivot = wt.third_person_pose((10.0, 5.0, 0.0), 0.0, 0.0)
        assert close3(pivot, (10.0, 5.0, 1.70 * wt.THIRD_PIVOT_FRACTION))
        assert close3(cam, (10.0, 5.0 - wt.THIRD_DISTANCE, pivot[2]))
        cam90, _ = wt.third_person_pose((0, 0, 0), 90.0, 0.0)
        assert close3(cam90, (-wt.THIRD_DISTANCE, 0.0, 1.326), 1e-3)
        cam_down, pivot = wt.third_person_pose((0, 0, 0), 0.0, -30.0)
        # looking down -> camera above the pivot and further behind
        check(cam_down[2] > pivot[2] + 1.0, "pitch<0 should lift the third-person camera")
        approx(cam_down[1], -wt.THIRD_DISTANCE * math.cos(math.radians(30)), 1e-6, "cam y")
        dist = math.sqrt(sum((cam_down[i] - pivot[i]) ** 2 for i in range(3)))
        approx(dist, wt.THIRD_DISTANCE, 1e-6, "camera orbit radius")
        cam_up, _ = wt.third_person_pose((0, 0, 0), 0.0, 20.0)
        check(cam_up[2] < 1.326, "pitch>0 puts the third-person camera lower")

    def t_first_person_pose():
        pos, eul = wt.first_person_pose((1.0, 2.0, 0.0), 0.0, 0.0)
        assert close3(pos, (1.0, 2.0, 1.70))
        assert close3(eul, (math.radians(90.0), 0.0, 0.0), 1e-9)
        pos, eul = wt.first_person_pose((1.0, 2.0, 0.5), 90.0, 15.0, eye_height=1.6, bob_dz=0.03)
        assert close3(pos, (1.0, 2.0, 2.13))
        R = euler_xyz_matrix(*eul)
        check(close3(matvec(R, (0, 0, -1)), wt.view_dir(90, 15), 1e-9), "first person view dir")

    def t_tracker_movement():
        tr = wt.InputTracker()
        assert tr.on_key("W", "PRESS") == []
        s = tr.snapshot()
        assert (s.forward, s.strafe) == (1.0, 0.0) and not s.jump
        # key repeat must not add anything (idempotent for movement)
        tr.on_key("W", "PRESS", is_repeat=True)
        s = tr.snapshot(); assert s.forward == 1.0
        tr.on_key("D", "PRESS"); tr.on_key("W", "PRESS", is_repeat=True)
        s = tr.snapshot(); assert (s.forward, s.strafe) == (1.0, 1.0)
        tr.on_key("W", "RELEASE"); s = tr.snapshot(); assert (s.forward, s.strafe) == (0.0, 1.0)
        tr.on_key("D", "RELEASE"); s = tr.snapshot(); assert (s.forward, s.strafe) == (0.0, 0.0)
        tr.on_key("S", "PRESS"); tr.on_key("A", "PRESS")
        s = tr.snapshot(); assert (s.forward, s.strafe) == (-1.0, -1.0)
        tr.clear(); s = tr.snapshot(); assert (s.forward, s.strafe) == (0.0, 0.0)

    def t_tracker_modifiers():
        tr = wt.InputTracker()
        tr.on_key("LEFT_SHIFT", "PRESS", shift=True)
        s = tr.snapshot(); check(s.run and not s.slow, "Shift should make run=True")
        tr.on_key("LEFT_SHIFT", "RELEASE", shift=False)
        s = tr.snapshot(); check(not s.run, "Shift release should clear run")
        tr.on_key("LEFT_CTRL", "PRESS", ctrl=True)
        s = tr.snapshot(); check(s.slow and not s.run, "Ctrl should make slow=True")
        tr.on_key("LEFT_CTRL", "RELEASE", ctrl=False)
        # event.shift flag also works even without tracking the modifier key itself
        tr.shift = True
        s = tr.snapshot(); check(s.run, "shift flag -> run")
        tr.shift = False; tr.clear()

    def t_tracker_jump_edge():
        tr = wt.InputTracker()
        tr.on_key("SPACE", "PRESS")
        s1 = tr.snapshot(); check(s1.jump, "Space press should queue a jump")
        s2 = tr.snapshot(); check(not s2.jump, "jump flag must be consumed once")
        tr.on_key("SPACE", "PRESS", is_repeat=True)
        check(not tr.snapshot().jump, "auto-repeat Space must not queue another jump")
        tr.on_key("SPACE", "RELEASE"); tr.on_key("SPACE", "PRESS")
        check(tr.snapshot().jump, "a fresh Space press should queue a jump again")

    def t_tracker_actions():
        tr = wt.InputTracker()
        assert tr.on_key("V", "PRESS") == ["view"]
        assert tr.on_key("V", "PRESS", is_repeat=True) == []
        tr.on_key("V", "RELEASE")
        assert tr.on_key("V", "PRESS") == ["view"]
        assert tr.on_key("R", "PRESS") == ["reset"]
        assert tr.on_key("T", "PRESS") == ["next"]
        assert tr.on_key("TAB", "PRESS") == ["next"]
        # Shift+Tab: release Tab first so the press is not filtered
        tr.on_key("TAB", "RELEASE")
        assert tr.on_key("TAB", "PRESS", shift=True) == ["prev"]
        tr.on_key("TAB", "RELEASE")
        for i, key in enumerate(["ONE", "TWO", "THREE", "FOUR", "FIVE", "SIX", "SEVEN",
                                 "EIGHT", "NINE"]):
            tr.on_key(key, "RELEASE")
            assert tr.on_key(key, "PRESS") == [("goto", i)], key
        for key in ("Q", "ESC", "F8"):
            assert tr.on_key(key, "PRESS") == ["exit"], key
            assert tr.on_key(key, "RELEASE") == [], "release must not exit"
        # unknown keys and mouse-ish keys are harmless
        assert tr.on_key("X", "PRESS") == []
        tr.on_key("X", "RELEASE")

    def t_tracker_arrows():
        tr = wt.InputTracker()
        for k in ("RIGHT", "LEFT", "UP", "DOWN"):
            tr.on_key(k, "PRESS")
        s = tr.snapshot()
        assert (s.turn, s.tilt) == (0.0, 0.0), "left+right / up+down cancel"
        tr.on_key("LEFT", "RELEASE"); s = tr.snapshot(); assert s.turn == 1.0
        tr.on_key("RIGHT", "RELEASE"); s = tr.snapshot(); assert s.turn == 0.0
        tr.on_key("UP", "RELEASE"); s = tr.snapshot(); assert s.tilt == -1.0
        tr.on_key("DOWN", "RELEASE"); s = tr.snapshot(); assert s.tilt == 0.0

    def t_walk_forward():
        p = make_probe()
        s = wt.WalkerState(0, 0, 0, yaw=0, mode="third")
        simulate(s, 1.0, wt.InputState(forward=1), p)
        check(abs(s.x) < 0.01, "walking with yaw=0 should go straight north (+Y), x=%r" % s.x)
        check(2.8 < s.y < 3.15, "1 s walk should cover ~3.0 m (got %.3f)" % s.y)
        approx(s.z, 0.0, 1e-9, "z on flat ground")
        check(s.on_ground, "should be grounded after walking")
        check(abs(s.vx) + abs(s.vy) > 2.5, "speed near 3.2 m/s after 1 s")
        check(s.bob_weight > 0.8, "bob weight should rise while walking")
        check(s.bob_phase > 0.5, "bob phase should advance while walking")
        # stopping decelerates and fades bob; heading retained
        heading_before = s.heading
        y_before_coast = s.y
        simulate(s, 0.6, wt.InputState(), p)
        coast = s.y - y_before_coast
        check(0.15 < coast < 0.40, "deceleration should add a small natural coast (%.3f m)" % coast)
        check(math.hypot(s.vx, s.vy) < 0.05, "should be stopped after 0.6 s")
        check(s.bob_weight < 0.05, "bob should fade when standing")
        approx(s.heading, heading_before, 1e-6, "heading kept while standing")

    def t_run_and_slow():
        p = make_probe()
        s = wt.WalkerState(0, 0, 0, yaw=0)
        simulate(s, 1.2, wt.InputState(forward=1, run=True), p)
        check(s.y > 5.5, "1.2 s run should cover > 5.5 m (y=%.3f)" % s.y)
        check(6.0 < math.hypot(s.vx, s.vy) < 6.6, "run top speed ~6.5 (got %.3f)" % s.vy)
        s2 = wt.WalkerState(0, 0, 0, yaw=0)
        simulate(s2, 1.2, wt.InputState(forward=1, slow=True), p)
        check(1.0 < s2.y < 1.9, "1.2 s slow walk ~1.7 m (y=%.3f)" % s2.y)
        # slow wins if both Shift and Ctrl are held
        s3 = wt.WalkerState(0, 0, 0, yaw=0)
        simulate(s3, 1.2, wt.InputState(forward=1, run=True, slow=True), p)
        check(s3.y < 2.0, "Ctrl slow-walk should take precedence over Shift run")

    def t_strafe_and_heading():
        p = make_probe()
        s = wt.WalkerState(0, 0, 0, yaw=0, mode="third")
        simulate(s, 0.7, wt.InputState(strafe=1), p)
        check(s.x > 1.2, "D should move east (+X): x=%.3f" % s.x)
        check(abs(s.y) < 0.01, "strafing should not move north")
        delta = wt.angle_delta(s.heading, 90.0)
        check(abs(delta) < 5.0, "third-person heading should turn toward +X (heading=%.2f)" % s.heading)
        approx(s.yaw, 0.0, 1e-9, "camera yaw unaffected by strafing")
        # standing still: heading retained even when the camera turns
        simulate(s, 0.3, wt.InputState(), p)
        h = s.heading
        s.look(100, 0)  # +15 deg
        simulate(s, 0.2, wt.InputState(), p)
        approx(s.heading, h, 1e-6, "standing still keeps heading when camera turns")
        # moving backward turns the avatar around smoothly
        s2 = wt.WalkerState(0, 0, 0, yaw=0, mode="third")
        simulate(s2, 0.8, wt.InputState(forward=-1), p)
        check(abs(wt.angle_delta(s2.heading, 180.0)) < 5.0, "S turns avatar to face -Y")

    def t_diagonal_not_faster():
        p = make_probe()
        a = wt.WalkerState(0, 0, 0, yaw=0)
        simulate(a, 1.0, wt.InputState(forward=1), p)
        b = wt.WalkerState(0, 0, 0, yaw=0)
        simulate(b, 1.0, wt.InputState(forward=1, strafe=1), p)
        da = math.hypot(a.x, a.y); db = math.hypot(b.x, b.y)
        check(db < da * 1.03, "diagonal speed must not exceed straight speed (%.3f vs %.3f)" % (db, da))
        check(b.x > 1.8 and b.y > 1.8, "diagonal should move equally along +X/+Y")
        check(abs(b.x - b.y) < 0.01, "45-degree diagonal should be symmetric")

    def t_look_and_pitch_limits():
        s = wt.WalkerState(0, 0, 0, yaw=0)
        s.look(100, 40)  # 15 deg right, 6 deg up
        approx(s.yaw, 15.0, 1e-9, "yaw += dx * 0.15")
        approx(s.pitch, 6.0, 1e-9, "pitch += dy * 0.15")
        s.look(0, 10000)
        approx(s.pitch, wt.THIRD_PITCH_MAX, 1e-9, "third-person pitch upper limit")
        s.look(0, -10000)
        approx(s.pitch, wt.THIRD_PITCH_MIN, 1e-9, "third-person pitch lower limit")
        s.toggle_mode(); assert s.mode == "first"
        s.look(0, 10000); approx(s.pitch, wt.FIRST_PITCH_MAX, 1e-9, "first-person pitch max")
        s.look(0, -10000); approx(s.pitch, wt.FIRST_PITCH_MIN, 1e-9, "first-person pitch min")
        s.pitch = 80.0
        s.toggle_mode(); assert s.mode == "third"
        approx(s.pitch, wt.THIRD_PITCH_MAX, 1e-9, "switching to third clamps pitch")
        s.look(1234, 0)
        check(-180.0 < s.yaw <= 180.0, "yaw should be wrapped")
        # arrow-key look through step()
        p = make_probe()
        s2 = wt.WalkerState(0, 0, 0, yaw=0)
        simulate(s2, 0.5, wt.InputState(turn=1, tilt=-1), p)
        approx(s2.yaw, 60.0, 1e-6, "arrow right turns yaw")
        approx(s2.pitch, -45.0, 1e-6, "arrow down tilts pitch")

    def t_mode_toggle_heading():
        p = make_probe()
        s = wt.WalkerState(0, 0, 0, yaw=30)
        s.toggle_mode(); assert s.mode == "first"
        approx(s.heading, 30.0, 1e-9, "first person heading = yaw")
        s.look(200, 0); approx(s.yaw, 60.0, 1e-6); approx(s.heading, 60.0, 1e-9)
        # first person strafing: heading stays equal to camera yaw
        simulate(s, 0.5, wt.InputState(strafe=1), p)
        approx(s.heading, s.yaw, 1e-9, "first person heading follows camera")
        # switch back: heading = camera yaw; third-person then strafes and turns
        s.toggle_mode(); assert s.mode == "third"
        approx(s.heading, s.yaw, 1e-9, "third person starts facing camera direction")
        # first-person forward motion follows the camera yaw
        s2 = wt.WalkerState(0, 0, 0, yaw=180, mode="first")
        simulate(s2, 1.0, wt.InputState(forward=1), p)
        check(s2.y < -2.8 and abs(s2.x) < 0.01, "first person forward = camera forward (-Y at yaw 180)")

    def t_wall_collision_slide():
        p = make_probe()
        s = wt.WalkerState(1.0, 0.0, 0.0, yaw=90)
        simulate(s, 2.0, wt.InputState(forward=1), p)
        check(2.55 < s.x <= 2.6810, "wall should stop at ~2.68 (got %.4f)" % s.x)
        check(abs(s.y) < 0.01, "straight wall push should not slide sideways")
        check(abs(s.z) < 1e-9 and s.on_ground, "z unchanged on flat ground")
        check(math.hypot(s.vx, s.vy) < 0.05, "velocity is zeroed against the wall")
        check(not p.can_occupy(s.x + 0.02, 0.0, 0.0, True), "just ahead must be blocked")
        check(abs(wt.angle_delta(s.heading, 90.0)) < 2.0, "avatar faces the wall while pushing")
        # diagonal into the wall slides along Y
        s2 = wt.WalkerState(1.0, 0.0, 0.0, yaw=45)
        simulate(s2, 2.0, wt.InputState(forward=1), p)
        check(2.55 < s2.x <= 2.6810, "diagonal slide keeps x at wall clearance (x=%.4f)" % s2.x)
        check(s2.y > 2.5, "diagonal push should slide along the wall (y=%.3f)" % s2.y)
        check(abs(s2.x - 2.68) < 0.06, "slide should hug the wall")
        # huge dt does not tunnel: substeps + elevation check
        s3 = wt.WalkerState(2.0, 0.0, 0.0, yaw=90)
        s3.step(0.4, wt.InputState(forward=1), p)
        check(s3.x <= 2.6810, "large dt must not tunnel through the wall (x=%.4f)" % s3.x)

    def t_water_blocked():
        p = make_probe()
        approx(p.floor_at(-5.0, 0.0), 4.0, 1e-9, "water prism top is 4.0")
        check(not p.can_occupy(-5.0, 0.0, 0.0, True), "cannot stand inside water prism")
        check(not p.can_occupy(-5.0, 0.0, 0.90, False), "jumping (feet 0.9) cannot enter water top 4.0")
        s = wt.WalkerState(-1.0, 0.0, 0.0, yaw=-90)
        simulate(s, 2.0, wt.InputState(forward=1), p)
        check(-2.700 <= s.x <= -2.55, "water edge blocks at x ~ -2.68 (got %.4f)" % s.x)
        check(s.z == 0.0 and s.on_ground, "player stays on the ground outside water")
        # jumping toward the water must not get in either
        s2 = wt.WalkerState(-2.40, 0.0, 0.0, yaw=-90)
        for i in range(90):
            s2.step(1.0 / 60.0, wt.InputState(forward=1, jump=(i == 0)), p)
            check(s2.x > -2.7001, "jumped into water at frame %d: x=%.4f" % (i, s2.x))
        check(s2.on_ground and s2.z == 0.0, "should land outside the water")

    def t_jump_and_land():
        p = make_probe()
        s = wt.WalkerState(0, 0, 0)
        s.step(1.0 / 60.0, wt.InputState(jump=True), p)
        check(not s.on_ground and s.vz > 3.0, "jump should leave the ground with upward velocity")
        zmax = s.z
        vz_record = []
        for i in range(120):
            s.step(1.0 / 60.0, wt.InputState(), p)
            zmax = max(zmax, s.z)
            vz_record.append(s.vz)
        check(0.85 < zmax < 0.95, "jump apex should be ~0.90 m (got %.3f)" % zmax)
        check(s.on_ground and abs(s.z) < 1e-9 and abs(s.vz) < 1e-6, "should land back at z=0")
        # mid-air jump press does nothing (no double jump)
        s2 = wt.WalkerState(0, 0, 0)
        s2.step(1.0 / 60.0, wt.InputState(jump=True), p)
        for _ in range(6):
            s2.step(1.0 / 60.0, wt.InputState(), p)
        vz_before = s2.vz
        s2.step(1.0 / 60.0, wt.InputState(jump=True), p)
        check(not s2.on_ground and s2.vz < vz_before, "jump in mid-air must not reset vz")
        approx(s2.vz, vz_before - wt.GRAVITY / 60.0, 1e-6, "mid-air jump press ignored")
        # landing on flat ground happens within ~0.9 s
        s3 = wt.WalkerState(0, 0, 0)
        s3.step(1.0 / 60.0, wt.InputState(jump=True), p)
        landed_at = None
        for i in range(100):
            s3.step(1.0 / 60.0, wt.InputState(), p)
            if s3.on_ground:
                landed_at = i + 1
                break
        check(landed_at is not None and 45 <= landed_at <= 60, "landing time ~0.86s, got %r" % landed_at)
        # jumping while running moves forward through the air
        s4 = wt.WalkerState(0, 0, 0, yaw=0)
        simulate(s4, 0.8, wt.InputState(forward=1, run=True), p)
        y_before = s4.y
        s4.step(1.0 / 60.0, wt.InputState(forward=1, run=True, jump=True), p)
        maxh = 0.0
        for _ in range(70):
            s4.step(1.0 / 60.0, wt.InputState(forward=1, run=True), p)
            maxh = max(maxh, s4.z)
        check(maxh > 0.8, "running jump should still rise ~0.9m")
        check(s4.y > y_before + 4.0, "forward momentum should carry through the jump")
        check(s4.on_ground, "running jump should land")

    def t_step_up_and_off():
        p = make_probe()
        s = wt.WalkerState(-2.0, -7.0, 0.0, yaw=90)
        simulate(s, 0.9, wt.InputState(forward=1), p)
        check(-1.0 < s.x < 1.0, "expected to reach the low platform (x=%.3f)" % s.x)
        approx(s.z, 0.3, 1e-9, "0.3 m platform should be climbed (z)")
        check(s.on_ground, "should be grounded on the platform")
        approx(p.floor_at(s.x, s.y), 0.3, 1e-9, "probe platform height")
        # keep walking: leave the platform, fall 0.3 m back to the ground
        simulate(s, 1.0, wt.InputState(forward=1), p)
        check(s.x > 1.0, "should walk off the platform east side (x=%.3f)" % s.x)
        check(s.on_ground and abs(s.z) < 1e-9, "should have landed on the ground z=0 (z=%.3f)" % s.z)
        # a 0.45 m step is allowed; anything higher is not (wall is 10 m)
        p2 = TestProbe([(1.0, -5.0, 3.0, 5.0, 0.45)], bounds=(-10, -10, 10, 10))
        t = wt.WalkerState(0.0, 0.0, 0.0, yaw=90)
        simulate(t, 0.8, wt.InputState(forward=1), p2)
        check(t.x > 1.0 or p2.can_occupy(1.1, 0.0, 0.0, True), "0.45m step should be climbable")
        tx = t.x
        for _ in range(30):
            t.step(1.0 / 60.0, wt.InputState(forward=1), p2)
        check(t.z > 0.44 or t.x > 1.0, "should climb 0.45 m step (x=%.3f z=%.3f)" % (t.x, t.z))

    def t_bounds_clamp():
        p = make_probe()
        s = wt.WalkerState(14.0, 0.0, 0.0, yaw=90)
        simulate(s, 1.0, wt.InputState(forward=1), p)
        approx(s.x, 15.0, 1e-6, "clamped to the x bound")
        check(abs(s.y) < 1e-9, "no movement on other axis")
        check(not p.can_occupy(15.001, 0.0, 0.0, True), "outside bounds must be blocked")
        s2 = wt.WalkerState(0.0, 11.5, 0.0, yaw=0)
        simulate(s2, 1.0, wt.InputState(forward=1), p)
        approx(s2.y, 12.0, 1e-6, "clamped to the y bound")

    def t_place_and_fall():
        p = make_probe()
        s = wt.WalkerState(0, 0, 0)
        s.place(-2.0, 0.0, 2.0, yaw=180.0, pitch=10.0, probe=p)
        check(not s.on_ground, "placed 2 m above ground should be airborne")
        assert close3((s.x, s.y, s.z), (-2.0, 0.0, 2.0))
        approx(s.yaw, 180.0, 1e-9); approx(s.pitch, 10.0, 1e-9); approx(s.heading, 180.0, 1e-9)
        check(s.vx == 0.0 and s.vy == 0.0 and s.vz == 0.0, "placing zeroes velocity")
        approx(p.floor_at(s.x, s.y), s.support_z, 1e-9, "support height recorded")
        simulate(s, 1.0, wt.InputState(), p)
        check(s.on_ground and abs(s.z) < 1e-9, "should fall and land at z=0")
        # placing below the floor lifts the feet to the floor
        s.place(0.5, -7.0, -1.0, yaw=0.0, pitch=0.0, probe=p)
        approx(s.z, 0.3, 1e-9, "place below the platform floor lifts feet")
        check(s.on_ground, "should be grounded immediately after lift")
        # place snaps into bounds via probe.clamp_xy
        s.place(99.0, 0.0, 0.0, probe=p)
        approx(s.x, 15.0, 1e-9, "place clamps x to bounds")
        # pitch is clamped to the current mode limit
        s2 = wt.WalkerState(0, 0, 0, yaw=0, mode="third")
        s2.place(0, 0, 0, yaw=0.0, pitch=80.0, probe=p)
        approx(s2.pitch, wt.THIRD_PITCH_MAX, 1e-9, "place clamps pitch to third-person limit")

    def t_sanitize_spawns():
        raw = json.dumps([
            {"name": "A", "pos": [1, 2, 0], "yaw": 90, "pitch": 5},
            {"name": "", "pos": [3, 4]},
            {"pos": ["x", 1, 0]},
            "garbage",
            {"name": "P", "pos": [5, 6, 0], "yaw": 270, "pitch": 200},
            "not-a-list",
        ])
        out = wt.sanitize_spawns(raw)
        check(len(out) == 3, "expected 3 valid spawns, got %d" % len(out))
        assert out[0]["name"] == "A" and close3(out[0]["pos"], (1.0, 2.0, 0.0))
        approx(out[0]["yaw"], 90.0, 1e-9); approx(out[0]["pitch"], 5.0, 1e-9)
        assert out[1]["name"] == "景点 2" and close3(out[1]["pos"], (3.0, 4.0, 0.0))
        approx(out[2]["yaw"], -90.0, 1e-9, "yaw 270 wraps to -90")
        approx(out[2]["pitch"], 85.0, 1e-9, "pitch is clamped to 85")
        assert wt.sanitize_spawns("") == []
        assert wt.sanitize_spawns("{bad json") == []
        assert wt.sanitize_spawns(None) == []
        assert wt.sanitize_spawns(json.dumps({"spawns": [{"name": "D", "pos": [0, 0, 0]}]}))[0]["name"] == "D"
        assert len(wt.sanitize_spawns(json.dumps([{"name": "nan", "pos": [float("nan"), 0, 0]}]))) == 0
        assert wt.safe_eye_height(0) == wt.EYE_HEIGHT and wt.safe_eye_height("bad") == wt.EYE_HEIGHT
        approx(wt.safe_eye_height(1.8), 1.8, 1e-9)
        approx(wt.safe_eye_height(100), wt.EYE_HEIGHT, 1e-9)

    def t_wrap_and_helpers():
        assert wt.wrap_deg(180.0) == 180.0
        assert wt.wrap_deg(-180.0) == 180.0
        approx(wt.wrap_deg(270.0), -90.0, 1e-9)
        approx(wt.wrap_deg(-270.0), 90.0, 1e-9)
        approx(wt.wrap_deg(370.0), 10.0, 1e-9)
        approx(wt.angle_delta(-170.0, 170.0), 20.0, 1e-9)
        approx(wt.angle_delta(170.0, -170.0), -20.0, 1e-9)
        pts = wt.circle_points(0, 0, 0.32, 8)
        assert len(pts) == 8 and all(abs(math.hypot(x, y) - 0.32) < 1e-9 for x, y in pts)
        # constants sanity
        assert wt.WALK_SPEED == 3.2 and wt.RUN_SPEED == 6.5 and wt.JUMP_SPEED == 4.2
        assert wt.PLAYER_RADIUS == 0.32 and wt.MAX_STEP == 0.45 and wt.GRAVITY == 9.8
        assert wt.LENS_FIRST == 19.0 and wt.LENS_THIRD == 24.0
        assert wt.TOGGLE_KEY == "F8" and wt.OP_ID == "sdu.walk_start"

    tests = [
        ("camera euler -> view direction", t_camera_euler),
        ("third-person pose math", t_third_person_pose),
        ("first-person pose math", t_first_person_pose),
        ("InputTracker movement snapshot", t_tracker_movement),
        ("InputTracker modifiers", t_tracker_modifiers),
        ("InputTracker jump edge", t_tracker_jump_edge),
        ("InputTracker action keys/digits", t_tracker_actions),
        ("InputTracker arrow keys", t_tracker_arrows),
        ("WalkerState walk + stop", t_walk_forward),
        ("WalkerState run / slow speeds", t_run_and_slow),
        ("WalkerState strafe / heading", t_strafe_and_heading),
        ("WalkerState diagonal normalised", t_diagonal_not_faster),
        ("WalkerState mouse look / pitch limits", t_look_and_pitch_limits),
        ("WalkerState view toggle / headings", t_mode_toggle_heading),
        ("WalkerState wall block + slide", t_wall_collision_slide),
        ("WalkerState water prism blocked", t_water_blocked),
        ("WalkerState jump, apex, landing", t_jump_and_land),
        ("WalkerState 0.3 m step up/off", t_step_up_and_off),
        ("WalkerState bounds clamp", t_bounds_clamp),
        ("WalkerState place/fall/snap", t_place_and_fall),
        ("sanitize_spawns", t_sanitize_spawns),
        ("wrap helpers + constants", t_wrap_and_helpers),
    ]
    for name, fn in tests:
        c.run(name, fn)
    print("ALL PURE TESTS PASSED (%d)" % c.n)


# ========================================================================================
# Blender test scene
# ========================================================================================

SPAWNS = [
    ("中心广场", (0.0, -4.0, 0.0), 15.0, 0.0),
    ("图书馆", (6.0, -1.0, 0.0), 0.0, 6.0),
    ("湖畔步道", (-15.5, -5.5, 0.0), 90.0, 0.0),
    ("体育场", (15.0, -8.0, 0.0), -60.0, 0.0),
    ("教学楼A区", (-16.0, 12.0, 0.0), 135.0, 0.0),
    ("实验楼", (12.0, 12.0, 0.0), -135.0, 0.0),
    ("北门", (0.0, 15.0, 0.0), 180.0, 0.0),
    ("南门", (0.0, -15.0, 0.0), 0.0, 0.0),
    ("东门", (24.0, 0.0, 0.0), -90.0, 0.0),
    ("西门", (-24.0, 0.0, 0.0), 90.0, 0.0),
]

# obstacle footprints in the test scene: (name, x0, y0, x1, y1, top, color, is_water)
OBSTACLES = [
    ("BuildingA", 3.5, 1.5, 8.5, 6.5, 9.0, (0.72, 0.52, 0.36), False),    # library block
    ("BuildingB", -10.0, 4.0, -4.0, 10.0, 18.0, (0.62, 0.58, 0.55), False),  # tall tower
    ("BuildingC", 0.0, -12.0, 4.0, -8.0, 7.0, (0.45, 0.56, 0.68), False),
    ("Water", -14.0, -9.0, -6.0, -2.0, 4.0, (0.20, 0.48, 0.68), True),
    ("LowPlatform", -2.0, 2.0, 1.0, 5.0, 0.30, (0.60, 0.56, 0.42), False),
]
GROUND = (-30.0, -20.0, 30.0, 20.0, 0.0)


def _box_geom(x0, y0, x1, y1, z0, z1, verts=None, faces=None):
    if verts is None:
        verts = []
    if faces is None:
        faces = []
    b = len(verts)
    verts += [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
              (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    faces += [(b, b + 3, b + 2, b + 1), (b + 4, b + 5, b + 6, b + 7),
              (b, b + 1, b + 5, b + 4), (b + 1, b + 2, b + 6, b + 5),
              (b + 2, b + 3, b + 7, b + 6), (b + 3, b, b + 4, b + 7)]
    return verts, faces


def _mat(name, rgba, roughness=0.7):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.diffuse_color = (rgba[0], rgba[1], rgba[2], 1.0)
    try:
        bsdf = m.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = (rgba[0], rgba[1], rgba[2], 1.0)
            bsdf.inputs["Roughness"].default_value = roughness
    except Exception:
        pass
    return m


def _make_box_object(name, x0, y0, x1, y1, z0, z1, material, coll, parent_scene):
    verts, faces = _box_geom(x0, y0, x1, y1, z0, z1)
    mesh = bpy.data.meshes.new(name + "_mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    if material is not None:
        mesh.materials.append(material)
    obj = bpy.data.objects.new(name, mesh)
    coll.objects.link(obj)
    if parent_scene is not None:
        pass
    return obj


def build_test_scene(scene_path):
    """Create the minimal SDU walkthrough test .blend.  Returns the scene."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = "SDU_Walk_Test"
    try:
        bpy.context.preferences.filepaths.save_version = 0
    except Exception:
        pass

    # ----- visual layer ----------------------------------------------------------------
    vcoll = bpy.data.collections.new("00_TestVisual")
    scene.collection.children.link(vcoll)
    gm = _mat("TestGroundMat", (0.32, 0.40, 0.30))
    gx0, gy0, gx1, gy1, gz = GROUND
    _make_box_object("Visual_Ground", gx0, gy0, gx1, gy1, -0.3, gz, gm, vcoll, scene)
    for (name, x0, y0, x1, y1, top, col, is_water) in OBSTACLES:
        m = _mat("Test_%s_Mat" % name, col, 0.3 if is_water else 0.7)
        _make_box_object("Visual_" + name, x0, y0, x1, y1, 0.0, top, m, vcoll, scene)

    # ----- collision mesh: one hidden object in collection 90_Collision -------------------
    ccoll = bpy.data.collections.new("90_Collision")
    scene.collection.children.link(ccoll)
    verts, faces = _box_geom(gx0, gy0, gx1, gy1, -0.5, 0.0)
    for (name, x0, y0, x1, y1, top, col, is_water) in OBSTACLES:
        _box_geom(x0, y0, x1, y1, 0.0, top, verts, faces)
    cmesh = bpy.data.meshes.new("COL_Collision_mesh")
    cmesh.from_pydata(verts, [], faces)
    cmesh.update()
    cobj = bpy.data.objects.new("COL_Collision", cmesh)
    ccoll.objects.link(cobj)
    cobj.hide_viewport = True
    cobj.hide_render = True
    ccoll.hide_viewport = True
    ccoll.hide_render = True

    # ----- camera (tests save/restore) + sun ---------------------------------------------
    cam_data = bpy.data.cameras.new("TestCameraData")
    cam_data.lens = 35.0
    cam_data.clip_start = 0.10
    cam_data.clip_end = 500.0
    cam = bpy.data.objects.new("TestCamera", cam_data)
    scene.collection.objects.link(cam)
    cam.location = (0.0, -12.0, 3.2)
    from mathutils import Vector
    direction = Vector((0.0, 0.0, 1.0)) - Vector(cam.location)
    cam.rotation_mode = 'XYZ'
    cam.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler('XYZ')
    scene.camera = cam
    sun_data = bpy.data.lights.new("TestSunData", 'SUN')
    sun_data.energy = 3.0
    sun = bpy.data.objects.new("TestSun", sun_data)
    scene.collection.objects.link(sun)
    sun.rotation_euler = (0.7, 0.2, 0.5)

    # ----- scene custom properties (the SDU input contract) ------------------------------
    scene["walk_spawns"] = json.dumps(
        [{"name": n, "pos": list(p), "yaw": y, "pitch": pi} for (n, p, y, pi) in SPAWNS],
        ensure_ascii=False)
    scene["walk_default"] = 0
    scene["walk_collision_object"] = "COL_Collision"
    scene["walk_collision_collection"] = "90_Collision"
    scene["walk_eye_height"] = 1.70
    scene["campus_name"] = "山东大学 · 测试校区"
    scene["campus_city"] = "济南"

    # a text block that should NOT be confused with our injected one
    note = bpy.data.texts.new("测试场景说明.txt")
    note.write("SDU walkthrough test scene: ground + 3 buildings + water prism + low platform, 10 spawns.\n")

    scene_path = os.path.abspath(scene_path)
    os.makedirs(os.path.dirname(scene_path), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=scene_path)
    print("[test] built test scene:", scene_path, "objects:", len(scene.objects), "collision verts:", len(verts))
    return scene


# ========================================================================================
# Blender integration tests
# ========================================================================================

def run_blender_tests(workdir):
    import walkthrough as wt
    import bmesh  # noqa: F401  (only to confirm it is available; avatar bevels use it)
    c = Counter("blender")
    os.makedirs(workdir, exist_ok=True)
    base_path = os.path.join(workdir, "test_scene_base.blend")

    # ---- scene creation ------------------------------------------------------------------
    scene = build_test_scene(base_path)

    # ---- registration --------------------------------------------------------------------
    def t_register():
        check(wt.register() is True, "register() should return True")
        check(wt.register() is True, "register() is idempotent")
        check(getattr(bpy.types, "SDU_OT_walk_start", None) is not None, "operator class registered")
        wm = bpy.context.window_manager
        found = []
        for kcname in ("addon", "user"):
            kc = getattr(wm.keyconfigs, kcname, None)
            if kc is None:
                continue
            for km in kc.keymaps:
                for kmi in km.keymap_items:
                    if kmi.idname == "sdu.walk_start":
                        found.append((kcname, km.name, kmi.type, kmi.value))
        check(("addon", "3D View", "F8", "PRESS") in found or ("user", "3D View", "F8", "PRESS") in found,
              "F8 keymap item missing, found=%r" % (found,))
        reg = sys.modules.get("_sdu_walkthrough_registry")
        check(reg is not None and reg.hint_handle is not None, "idle hint draw handler registered")
        check(reg.font_loaded, "a CJK HUD font should be loaded on this machine")
        # operator RNA resolves in background too
        rna = bpy.ops.sdu.walk_start.get_rna_type()
        check(rna is not None and "SDU: Start Walkthrough" in rna.name, "operator RNA lookup / label")
        print("[test] operator label:", rna.name)

    # ---- collision world -----------------------------------------------------------------
    def t_collision_world():
        probe = wt.CollisionWorld.from_scene(scene)
        check(probe.bvh is not None and probe.source_name == "COL_Collision", "BVH built from hidden COL_Collision")
        approx(probe.floor_at(0.0, 0.0), 0.0, 1e-5, "free ground z")
        approx(probe.floor_at(6.0, 4.0), 9.0, 2e-3, "BuildingA roof top")
        approx(probe.floor_at(-7.0, 7.0), 18.0, 2e-3, "BuildingB roof top")
        approx(probe.floor_at(2.0, -10.0), 7.0, 2e-3, "BuildingC roof top")
        approx(probe.floor_at(-10.0, -5.0), 4.0, 2e-3, "water top z=4.0")
        approx(probe.floor_at(-0.5, 3.5), 0.3, 2e-3, "low platform top 0.3")
        approx(probe.floor_at(-25.0, 15.0), 0.0, 1e-5, "ground outside obstacles")
        approx(probe.floor_at(500.0, 500.0), 0.0, 1e-5, "no hit -> fallback z=0")
        # wall clearance radius
        check(probe.can_occupy(6.0, 1.0, 0.0, True), "0.5 m from wall is walkable")
        check(not probe.can_occupy(6.0, 1.3, 0.0, True), "ring (0.32) hits wall at 0.2 m -> blocked")
        check(probe.can_occupy(6.0, 1.15, 0.0, True), "0.35 m clearance is allowed")
        check(not probe.can_occupy(6.0, 1.19, 0.0, True), "clearance < radius must be blocked")
        # step up / step limits
        check(probe.can_occupy(-1.0, 1.8, 0.0, True), "0.3m platform edge allowed while grounded")
        check(not probe.can_occupy(-1.0, 1.8, 0.0, False), "same edge blocked while airborne (air step 0.1)")
        check(not probe.can_occupy(6.0, 1.8, 0.0, True), "9m wall blocked")
        # water is blocked at ground and at jump apex
        check(not probe.can_occupy(-10.0, -5.0, 0.0, True), "water blocked at ground")
        check(not probe.can_occupy(-10.0, -5.0, 0.9, False), "water blocked at jump height")
        # standing on a roof works and walking off the edge is allowed
        check(probe.can_occupy(6.0, 4.0, 9.0, True), "can stand on BuildingA roof")
        check(probe.can_occupy(6.0, 1.0, 9.0, True), "step off roof edge allowed")
        check(probe.can_occupy(6.0, 4.0, 9.0, True), "roof consistent")
        # bounds: collision mesh XY bbox inset by radius+0.02
        approx(probe.bounds[0], -30.0 + wt.PLAYER_RADIUS + 0.02, 1e-5, "bounds min x")
        approx(probe.bounds[1], -20.0 + wt.PLAYER_RADIUS + 0.02, 1e-5)
        approx(probe.bounds[2], 30.0 - wt.PLAYER_RADIUS - 0.02, 1e-5, "bounds max x")
        approx(probe.bounds[3], 20.0 - wt.PLAYER_RADIUS - 0.02, 1e-5)
        check(not probe.can_occupy(30.0, 0.0, 0.0, True), "outside bounds blocked")
        s = wt.WalkerState(29.0, 0.0, 0.0, yaw=90)
        simulate(s, 1.5, wt.InputState(forward=1), probe)
        approx(s.x, probe.bounds[2], 1e-6, "walker clamps at the collision mesh bound")
        # camera sweep helper
        d = probe.ray_distance((6.0, 0.0, 1.2), (0.0, 1.0, 0.0), 10.0)
        check(d is not None and abs(d - 1.5) < 1e-4, "ray_distance to BuildingA wall should be 1.5 (got %r)" % (d,))
        check(probe.ray_distance((0.0, -5.0, 1.5), (0.0, 1.0, 0.0), 2.0) is None,
              "ray_distance returns None when nothing within max_dist")
        check(probe.ray_distance((0.0, -5.0, 1.5), (0.0, 0.0, 0.0), 2.0) is None, "zero direction is safe")
        # spawns parsing
        sp = wt.sanitize_spawns(scene.get("walk_spawns"))
        check(len(sp) == 10 and sp[0]["name"] == "中心广场" and sp[2]["yaw"] == 90.0, "scene spawns parsed")
        check(sp[1]["pitch"] == 6.0, "pitch 6 preserved")
        check(wt.find_collision_object(scene) is cobj_for_tests, "find_collision_object locates hidden object")

    global cobj_for_tests
    cobj_for_tests = bpy.data.objects.get("COL_Collision")

    # ---- runtime: start, camera, avatar, movement --------------------------------------
    def _fresh_runtime():
        return wt.WalkRuntime(bpy.context.scene)

    cam_orig = scene.camera
    orig_loc = cam_orig.location.copy()
    orig_rot = cam_orig.rotation_euler.copy()
    orig_lens = cam_orig.data.lens
    orig_clip = (cam_orig.data.clip_start, cam_orig.data.clip_end)

    state = {}

    def t_runtime_start():
        rt = _fresh_runtime()
        state["rt"] = rt
        check(rt.probe.bvh is not None, "runtime uses BVH collision")
        check(len(rt.spawns) == 10 and rt.default_index == 0, "10 spawns, default 0")
        check(rt.campus_name == "山东大学 · 测试校区" and rt.campus_city == "济南", "campus names")
        st = rt.state
        assert close3((st.x, st.y, st.z), SPAWNS[0][1]), "spawn state position"
        approx(st.yaw, 15.0, 1e-9); approx(st.pitch, 0.0, 1e-9); assert st.mode == "third"
        check(rt.cam is cam_orig and scene.camera is cam_orig, "reuses existing scene camera")
        approx(cam_orig.data.lens, wt.LENS_THIRD, 1e-6, "third-person lens")
        approx(cam_orig.data.clip_start, min(orig_clip[0], 0.08), 1e-6, "clip_start adjusted")
        # camera snapped exactly behind the spawned avatar (no wall behind spawn 0)
        exp_cam, pivot = wt.third_person_pose(SPAWNS[0][1], 15.0, 0.0, wt.EYE_HEIGHT)
        check(close3(cam_orig.location, exp_cam, 1e-3),
              "third-person camera position: %r vs %r" % (tuple(cam_orig.location), exp_cam))
        from mathutils import Vector
        bpy.context.view_layer.update()
        fwd = cam_orig.matrix_world.to_quaternion() @ Vector((0, 0, -1))
        vd = wt.view_dir(15.0, 0.0)
        check(close3(fwd, vd, 1e-3), "camera looks along the spawn yaw: %r vs %r" % (tuple(fwd), vd))
        # avatar
        root = bpy.data.objects.get("SDU_Explorer")
        check(root is not None, "SDU_Explorer created")
        check(rt._avatar is not None and rt._avatar.created, "avatar handle says created")
        for nm in ("SDU_Explorer_Head", "SDU_Explorer_Backpack", "SDU_Explorer_ArmL", "SDU_Explorer_ArmR",
                   "SDU_Explorer_LegL", "SDU_Explorer_LegR", "SDU_Explorer_Ring"):
            check(bpy.data.objects.get(nm) is not None, "avatar part missing: " + nm)
        check(len(rt._avatar.objects) == 8, "avatar should have 8 objects")
        check(rt._avatar.materials and all(m.name.startswith("SDU_Walk_") for m in rt._avatar.materials),
              "avatar materials created")
        bpy.context.view_layer.update()
        # height: world-space z extent of all meshes except the ground ring
        zmin, zmax = 1e9, -1e9
        for obj in rt._avatar.objects:
            if obj is rt._avatar.ring:
                continue
            mw = obj.matrix_world
            for v in obj.data.vertices:
                z = (mw @ v.co).z
                zmin = min(zmin, z); zmax = max(zmax, z)
        h = zmax - zmin
        check(1.65 <= h <= 1.78, "avatar height should be ~1.74m, got %.3f" % h)
        approx(zmin, SPAWNS[0][1][2], 0.01, "avatar feet at the feet position")
        # facing: root z rotation = -yaw
        approx(root.rotation_euler.z, math.radians(-15.0), 1e-6, "avatar facing rotation")
        # limb pivots exist
        for k in ("ArmL", "ArmR", "LegL", "LegR"):
            check(k in rt._avatar.limbs, "limb " + k)
        state["start_root"] = root
        state["start_collection"] = rt._avatar.collection.name
        state["start_mats"] = [m.name for m in rt._avatar.materials]
        state["start_meshes"] = [m.name for m in rt._avatar.meshes]

    def t_runtime_walk_and_camera():
        rt = state["rt"]; st = rt.state
        x0, y0 = st.x, st.y
        for _ in range(60):
            rt.update(1.0 / 60.0, wt.InputState(forward=1))
        dx, dy = st.x - x0, st.y - y0
        dist = math.hypot(dx, dy)
        check(2.8 < dist < 3.15, "1 s walking distance ~3m, got %.3f" % dist)
        vd = wt.view_dir(15.0, 0.0)
        check(dx > 0 and dy > 0, "walking with yaw 15 goes north-east")
        check(abs(dx - vd[0] * dist) < 0.05 and abs(dy - vd[1] * dist) < 0.05,
              "movement should follow camera yaw 15 (dx=%.3f dy=%.3f)" % (dx, dy))
        approx(st.z, 0.0, 1e-9, "still on ground"); check(st.on_ground, "grounded after walk")
        approx(st.yaw, 15.0, 1e-9, "camera yaw unchanged by walking")
        check(abs(wt.angle_delta(st.heading, 15.0)) < 1.0,
              "heading should turn to movement direction 15 deg (got %.2f)" % st.heading)
        approx(rt.cam.data.lens, wt.LENS_THIRD, 1e-6)
        # avatar object followed
        root = rt._avatar.root
        check(close3((root.location.x, root.location.y), (st.x, st.y), 1e-6), "avatar root follows the state")
        check(abs(rt._avatar.limbs["LegR"].rotation_euler.x) > 0.02, "legs should swing while walking")
        check(abs(rt._avatar.limbs["ArmR"].rotation_euler.x) > 0.01, "arms should swing while walking")
        # camera stays ~4.5 m from the pivot and looks at it
        from mathutils import Vector
        pivot = Vector((st.x, st.y, st.z + wt.EYE_HEIGHT * wt.THIRD_PIVOT_FRACTION))
        camloc = rt.cam.location.copy()
        dist_cam = (camloc - pivot).length
        check(4.0 < dist_cam < 4.95, "third-person camera distance stays near 4.5 incl. spring lag (got %.3f)" % dist_cam)
        to_pivot = (pivot - camloc).normalized()
        bpy.context.view_layer.update()
        fwd = rt.cam.matrix_world.to_quaternion() @ Vector((0, 0, -1))
        check(fwd.dot(to_pivot) > 0.995, "camera should look at its pivot (dot=%.4f)" % fwd.dot(to_pivot))
        # third-person camera sits above the feet
        check(camloc.z > st.z + 0.8, "camera should be above the feet")
        # bob contributes: camera isn't exactly at the un-bobbed pose while moving
        # (tolerant check only: orbit radius close to 4.5)
        check(rt.state.bob_weight > 0.8, "bob weight high while walking")
        # lens switching: first person 19mm, camera at eye height, avatar hidden
        rt.toggle_view()
        check(rt.state.mode == "first", "V -> first person")
        approx(rt.cam.data.lens, wt.LENS_FIRST, 1e-6, "first-person lens 19mm")
        rt.update(1.0 / 60.0, wt.InputState())
        bpy.context.view_layer.update()
        eye_expected = rt.state.z + rt.eye_height
        check(abs(rt.cam.location.z - eye_expected) < 0.05, "first-person camera at eye height")
        check(abs(rt.cam.location.x - rt.state.x) < 1e-6 and abs(rt.cam.location.y - rt.state.y) < 1e-6,
              "first-person camera at the player XY")
        check(rt._avatar.root.hide_get(), "avatar hidden in first person")
        # first-person look direction follows yaw/pitch
        rt.state.look(0, 200)  # +30 deg pitch, mostly within first-person limit
        rt.update(1.0 / 60.0, wt.InputState())
        bpy.context.view_layer.update()
        fwd = rt.cam.matrix_world.to_quaternion() @ Vector((0, 0, -1))
        check(close3(fwd, wt.view_dir(rt.state.yaw, rt.state.pitch), 1e-3),
              "first-person view follows state yaw/pitch")
        rt.toggle_view()
        check(rt.state.mode == "third" and not rt._avatar.root.hide_get(), "back to third person, avatar visible")
        approx(rt.cam.data.lens, wt.LENS_THIRD, 1e-6)
        state["pivot"] = pivot

    def t_teleport_cycle_reset():
        rt = state["rt"]; st = rt.state
        check(rt.teleport(2) is True, "teleport(2) should succeed")
        sp = SPAWNS[2]
        assert close3((st.x, st.y, st.z), sp[1], 1e-5), "teleport position is spawn pos"
        approx(st.yaw, sp[2], 1e-9); approx(st.pitch, sp[3], 1e-9)
        assert st.mode == "third" and st.on_ground, "teleport keeps mode, grounded"
        check(st.spawn_index == 2, "spawn_index updated")
        check(rt.toast_text == "湖畔步道" and rt.toast_kind == "arrive", "toast on teleport")
        check(abs(st.vx) + abs(st.vy) < 1e-9, "teleport zeroes velocity")
        # camera snapped behind the new spawn (yaw 90 -> camera west of player on free ground)
        exp_cam, pivot = wt.third_person_pose(sp[1], sp[2], sp[3], wt.EYE_HEIGHT)
        check(close3(rt.cam.location, exp_cam, 1e-3), "camera snapped behind spawn 2")
        check(rt.teleport(99) is False and rt.teleport(-1) is False, "invalid teleport index rejected")
        col_before = tuple(rt.cam.location)
        check(rt.teleport(99) is False and tuple(rt.cam.location) == col_before, "invalid teleport doesn't move")
        # cycle next / previous and wrap-around
        assert rt.cycle_spawn(1) == 3 and rt.state.spawn_index == 3
        assert rt.cycle_spawn(-1) == 2
        rt.teleport(9); assert rt.cycle_spawn(1) == 0, "Tab cycles past index 9 to 0"
        assert rt.cycle_spawn(-1) == 9, "Shift+Tab wraps backwards"
        # reset: move away, look elsewhere, then R returns to this spawn's pos+yaw+pitch
        rt.teleport(2)
        for _ in range(45):
            rt.update(1.0 / 60.0, wt.InputState(forward=1))
        rt.look(300, 100)
        check(abs(rt.state.x - sp[1][0]) > 0.5, "precondition: moved away")
        check(rt.reset() is True, "reset()")
        assert close3((rt.state.x, rt.state.y, rt.state.z), sp[1], 1e-5), "reset position = current spawn"
        approx(rt.state.yaw, sp[2], 1e-9); approx(rt.state.pitch, sp[3], 1e-9)
        check(rt.toast_kind == "reset" and rt.toast_text == "湖畔步道", "reset toast")
        # tab cycling via all 10 indices produces valid spawn positions
        seen = set()
        for _ in range(10):
            rt.cycle_spawn(1); seen.add(rt.state.spawn_index)
        check(seen == set(range(10)), "cycling visits all 10 spawns")

    def t_runtime_collision_and_jump():
        rt = state["rt"]; st = rt.state
        check(rt.teleport(0), "teleport to start")
        # walk into the water prism from its north edge: water spans x[-14,-6], y[-9,-2]
        st.place(-10.0, -0.8, 0.0, yaw=180.0, pitch=0.0, probe=rt.probe)
        rt._cam_actual = None
        for _ in range(120):
            rt.update(1.0 / 60.0, wt.InputState(forward=1))
        check(-1.700 <= st.y <= -1.60, "water north edge should block at y ~ -1.68 (y=%.4f)" % st.y)
        check(st.z == 0.0 and st.on_ground, "on ground outside water")
        check(abs(wt.angle_delta(st.heading, 180.0)) < 2.0, "heading follows movement (180)")
        # jump toward the water: still blocked
        st.place(-10.0, -1.45, 0.0, yaw=180.0, pitch=0.0, probe=rt.probe)
        rt._cam_actual = None
        for i in range(90):
            rt.update(1.0 / 60.0, wt.InputState(forward=1, jump=(i == 0)))
            check(st.y > -1.7001, "jumped through the water edge at frame %d y=%.4f" % (i, st.y))
        check(st.on_ground and st.z == 0.0, "landed after the jump")
        # stationary jump through runtime (camera stays valid, avatar lands)
        rt.teleport(0)
        rt.update(1.0 / 60.0, wt.InputState(jump=True))
        check(not st.on_ground, "runtime jump leaves ground")
        zmax = st.z
        for _ in range(80):
            rt.update(1.0 / 60.0, wt.InputState())
            zmax = max(zmax, st.z)
        check(0.85 < zmax < 0.95, "runtime jump apex ~0.9 m (got %.3f)" % zmax)
        check(st.on_ground and abs(st.z) < 1e-9, "runtime jump lands on z=0")
        # air pose on limbs gets set while airborne (smoke: no exception)
        # step-up via runtime: from south of the low platform walking north onto its 0.3 m top
        # (the Blender test-scene platform spans x[-2,1], y[2,5])
        st.place(-0.5, 0.5, 0.0, yaw=0.0, pitch=0.0, probe=rt.probe)
        rt._cam_actual = None
        for _ in range(54):
            rt.update(1.0 / 60.0, wt.InputState(forward=1))
        check(2.0 < st.y < 5.0, "precondition: on the low platform footprint (y=%.3f)" % st.y)
        approx(st.z, 0.3, 2e-3, "runtime step-up onto 0.3m platform")
        for _ in range(60):
            rt.update(1.0 / 60.0, wt.InputState(forward=1))
        check(st.y > 5.0 and st.z == 0.0 and st.on_ground,
              "runtime walks off the platform and lands (y=%.2f z=%.3f)" % (st.y, st.z))

    def t_runtime_camera_collision():
        rt = state["rt"]; st = rt.state
        # player 0.35 m in front of BuildingA south wall, facing south => desired camera is 4.5m north, inside the building
        st.place(6.0, 1.15, 0.0, yaw=180.0, pitch=0.0, probe=rt.probe)
        rt._cam_actual = None; rt._cam_squeezed = False; rt._avatar_shown = None
        rt._sync_visuals(0.0, snap=True)
        campos = rt.cam.location
        check(campos.y < 1.5, "camera must be pulled in front of the wall (y=%.3f < 1.5)" % campos.y)
        check(campos.y > 1.15, "camera stays behind the player (y=%.3f)" % campos.y)
        check(rt._cam_squeezed, "close camera should flag squeeze")
        check(rt._avatar.root.hide_get(), "avatar hidden when camera is squeezed")
        # step back from the wall: camera pulls in a bit less, squeeze clears, avatar visible
        st.place(6.0, -0.5, 0.0, yaw=180.0, pitch=0.0, probe=rt.probe)
        rt._cam_actual = None; rt._avatar_shown = None
        rt._sync_visuals(0.0, snap=True)
        check(rt.cam.location.y < 1.5, "camera pulled to ~1.25 for 2.0m obstacle distance (y=%.3f)" % rt.cam.location.y)
        check(rt.cam.location.y > 0.9, "camera not absurdly close (y=%.3f)" % rt.cam.location.y)
        check(not rt._cam_squeezed, "not squeezed at 1.75m allowed distance")
        check(not rt._avatar.root.hide_get(), "avatar visible again after squeeze clears")
        # looking up (max +25) must not put the camera below ground
        rt.teleport(0)
        rt.state.pitch = wt.THIRD_PITCH_MAX
        rt._cam_actual = None
        rt._sync_visuals(0.0, snap=True)
        check(rt.cam.location.z > 0.15, "camera floor clearance (z=%.3f)" % rt.cam.location.z)
        rt.state.pitch = 0.0
        # smooth follow: a one-frame hard state displacement leaves the camera slightly behind
        rt.teleport(0)
        rt._sync_visuals(0.0, snap=True)
        for _ in range(20):
            rt.update(1.0 / 60.0, wt.InputState(forward=1))
        c_before = rt.cam.location.copy()
        st.x += 0.5  # hard state displacement without resetting _cam_actual
        rt.update(1.0 / 60.0, wt.InputState())
        check((rt.cam.location - c_before).length > 0.0, "camera should spring toward the new desired pose")
        check((rt.cam.location - c_before).length < 0.5, "camera should lag/smooth, not teleport")
        # restore a clean pose
        rt.teleport(0)

    def t_runtime_cleanup():
        rt = state["rt"]
        mats = state["start_mats"]; meshes = state["start_meshes"]; coll = state["start_collection"]
        rt.cleanup()
        check(bpy.data.objects.get("SDU_Explorer") is None, "SDU_Explorer removed on cleanup")
        leftover = [o.name for o in bpy.data.objects if o.name.startswith("SDU_Explorer")]
        check(not leftover, "avatar parts leftover: %r" % (leftover,))
        check(all(n not in bpy.data.materials for n in mats), "avatar materials removed")
        check(all(n not in bpy.data.meshes for n in meshes), "avatar meshes removed")
        check(coll not in bpy.data.collections, "runtime collection removed")
        check(scene.camera is cam_orig, "scene.camera restored to the original camera object")
        check(close3(cam_orig.location, tuple(orig_loc), 1e-6), "camera location restored")
        check(close3(cam_orig.rotation_euler, tuple(orig_rot), 1e-6), "camera rotation restored")
        approx(cam_orig.data.lens, orig_lens, 1e-6, "camera lens restored (35)")
        approx(cam_orig.data.clip_start, orig_clip[0], 1e-6, "clip_start restored")
        approx(cam_orig.data.clip_end, orig_clip[1], 1e-6, "clip_end restored")
        rt.cleanup()  # idempotent
        check(len([o for o in bpy.data.objects if o.name.startswith("SDU_Explorer")]) == 0, "second cleanup safe")
        state["rt"] = None

    def t_restart_and_reuse_existing_avatar():
        # second runtime works after cleanup
        rt = wt.WalkRuntime(scene)
        check(bpy.data.objects.get("SDU_Explorer") is not None, "restart recreates the avatar")
        rt.cleanup()
        check(bpy.data.objects.get("SDU_Explorer") is None, "restart cleanup removes it")
        # pre-existing SDU_Explorer must be reused and NOT removed
        mesh = bpy.data.meshes.new("MyAvatarMesh")
        mesh.from_pydata([(0, 0, 0), (0.3, 0, 0), (0, 0.3, 0.5)], [], [(0, 1, 2)])
        mine = bpy.data.objects.new("SDU_Explorer", mesh)
        scene.collection.objects.link(mine)
        mine.location = (1.0, 2.0, 0.5)
        mine.rotation_euler = (0.0, 0.0, 0.3)
        rt2 = wt.WalkRuntime(scene)
        check(rt2.avatar_reused is True, "existing SDU_Explorer should be reused")
        check(rt2._avatar.created is False, "reused avatar is not marked created")
        check(rt2._avatar.root is mine, "existing avatar is the root")
        rt2.toggle_view()  # hides existing avatar
        rt2.toggle_view()
        for _ in range(5):
            rt2.update(1.0 / 60.0, wt.InputState(forward=1))
        rt2.cleanup()
        check(bpy.data.objects.get("SDU_Explorer") is mine, "pre-existing SDU_Explorer must survive cleanup")
        check(close3(mine.location, (1.0, 2.0, 0.5), 1e-6), "preexisting avatar transform restored")
        approx(mine.rotation_euler.z, 0.3, 1e-6, "preexisting avatar rotation restored")
        # clean up our dummy
        bpy.data.objects.remove(mine, do_unlink=True)
        bpy.data.meshes.remove(mesh)

    def t_fallbacks():
        from mathutils import Vector
        # --- (a) no collision object, no spawn props, existing camera: ground-plane fallback
        bpy.ops.wm.open_mainfile(filepath=base_path, use_scripts=False)
        sc = bpy.context.scene
        cobj = bpy.data.objects.get("COL_Collision")
        bpy.data.objects.remove(cobj, do_unlink=True)
        for key in ("walk_spawns", "walk_default", "walk_collision_object", "walk_collision_collection",
                    "walk_eye_height", "campus_name", "campus_city"):
            if key in sc:
                del sc[key]
        rt = wt.WalkRuntime(sc)
        check(isinstance(rt.probe, wt.FlatProbe), "no collision object -> FlatProbe")
        check(rt.probe.floor_at(-100.0, 123.0) == 0.0, "flat probe floor is 0")
        check(len(rt.spawns) == 1, "no spawns -> one fallback spawn (got %d)" % len(rt.spawns))
        check(rt.spawns[0]["name"] == "当前位置", "fallback spawn name")
        check(abs(rt.state.x) < 1e-6 and abs(rt.state.y + 12.0) < 1e-6, "fallback uses the camera XY (0,-12)")
        approx(rt.state.z, 0.0, 1e-6, "fallback ground z=0")
        # yaw follows the camera: camera at (0,-12,3.2) looking at (0,0,1) => mostly north, pitch down
        fwd = sc.camera.matrix_world.to_quaternion() @ Vector((0, 0, -1))
        exp_yaw, exp_pitch = wt.yaw_pitch_from_forward(fwd.x, fwd.y, fwd.z)
        approx(rt.state.yaw, exp_yaw, 1.0, "fallback yaw follows camera forward")
        check(rt.state.pitch < 0.0, "fallback pitch looks down like the camera (clamped for third person)")
        # walking still works with no collision
        for _ in range(60):
            rt.update(1.0 / 60.0, wt.InputState(forward=1))
        check(math.hypot(rt.state.x, rt.state.y + 12.0) > 2.4, "walk works on the flat fallback")
        check(rt.teleport(0) and not rt.teleport(1), "fallback allows only index 0")
        check(rt.state.x == 0.0 and rt.state.y == -12.0, "fallback teleport returns to camera XY")
        rt.cleanup()
        check(sc.camera is not None and sc.camera.name == "TestCamera", "fallback cleanup restored camera")
        check(sc.camera.data.lens == 35.0, "fallback cleanup restored lens")

        # --- (b) no camera at all -> temporary SDU_Walk_Camera created & removed
        sc.camera = None
        for o in list(bpy.data.objects):
            if o.type == 'CAMERA':
                bpy.data.objects.remove(o, do_unlink=True)
        rt2 = wt.WalkRuntime(sc)
        check(rt2._created_cam is not None and rt2.cam.name == "SDU_Walk_Camera", "temp camera created")
        check(sc.camera is rt2.cam, "scene.camera points at temp camera")
        check(rt2.spawns[0]["name"] == "默认出生点", "no camera, no spawns -> default spawn")
        assert close3((rt2.state.x, rt2.state.y, rt2.state.z), (0.0, 0.0, 0.0), 1e-9)
        for _ in range(20):
            rt2.update(1.0 / 60.0, wt.InputState(forward=1, run=True))
        check(math.hypot(rt2.state.x, rt2.state.y) > 0.5, "can walk with the temp camera")
        check(rt2.cam.data.lens == wt.LENS_THIRD, "temp camera lens")
        tmp_cam = rt2.cam
        rt2.cleanup()
        check(sc.camera is None, "cleanup restores scene.camera=None")
        check(bpy.data.objects.get("SDU_Walk_Camera") is None, "temp camera object removed")
        check(bpy.data.objects.get("SDU_Explorer") is None, "avatar removed after temp-camera run")
        check(all(m.name != "SDU_Walk_Camera" for m in bpy.data.cameras), "temp camera data removed")
        # restore base file for later tests
        bpy.ops.wm.open_mainfile(filepath=base_path, use_scripts=False)

    def t_modal_glue():
        """Drive SDU_OT_walk_start's real _begin/modal/_finish code headlessly.

        Blender's background mode still exposes a window/screen/VIEW_3D area; calling the
        operator's unbound methods with a lightweight stand-in object (only ``report`` is
        provided, helper methods resolve back to the operator class) exercises the actual
        modal glue: timer add/remove, draw-handler add/remove, cursor modal calls,
        rv3d perspective switch/restore, SpaceView3D.camera save/restore, key/mouse event
        dispatch and the 60 Hz tick path.
        """
        import time as _time
        bpy.ops.wm.open_mainfile(filepath=base_path, use_scripts=False)
        sc = bpy.context.scene
        wm = bpy.context.window_manager
        check(len(wm.windows) >= 1, "background mode exposed no window for the modal glue test")
        win = wm.windows[0]
        screen = win.screen
        area = next((a for a in screen.areas if a.type == 'VIEW_3D'), None)
        check(area is not None, "no VIEW_3D area in the background window screen")
        region = next((r for r in area.regions if r.type == 'WINDOW'), None)
        check(region is not None, "no WINDOW region in the 3D area")
        space = area.spaces.active
        cam = sc.camera
        orig_loc = cam.location.copy()
        orig_rot = cam.rotation_euler.copy()
        orig_lens = cam.data.lens

        class Ev:
            def __init__(self, etype, value='', **kw):
                self.type = etype
                self.value = value
                self.shift = False
                self.ctrl = False
                self.is_repeat = False
                self.timer = 0
                self.mouse_x = 0
                self.mouse_y = 0
                for k, v in kw.items():
                    setattr(self, k, v)

        class Dummy:
            def __init__(self):
                self.reports = []

            def report(self, level, msg):
                self.reports.append((set(level), msg))

            def __getattr__(self, name):
                fn = getattr(wt.SDU_OT_walk_start, name)
                return lambda *a, **k: fn(self, *a, **k)

        with bpy.context.temp_override(window=win, screen=screen, area=area, region=region, scene=sc):
            ctx = bpy.context
            rv3d = ctx.region_data
            orig_persp = rv3d.view_perspective
            orig_space_cam = space.camera

            op = Dummy()
            ok = wt.SDU_OT_walk_start._begin(op, ctx)
            check(ok is True and not op._finished, "_begin should start a modal session")
            check(len(op.reports) >= 1, "_begin should report INFO to the status bar")
            check(rv3d.view_perspective == 'CAMERA', "viewport switched to CAMERA view")
            check(space.camera is not None and space.camera is op._runtime.cam,
                  "SpaceView3D.camera points at the driven camera")
            check(op._timer is not None and op._draw_handle is not None, "timer + HUD handler created")
            check(wt._ACTIVE is op and sys.modules['_sdu_walkthrough_registry'].active is op,
                  "active operator registered")
            rt = op._runtime
            st = rt.state

            def modal(ev):
                return wt.SDU_OT_walk_start.modal(op, ctx, ev)

            def timer():
                return modal(Ev('TIMER', timer=op._timer))

            def timer_dt(dt=1.0 / 60.0):
                # deterministic ticks: make the runtime see exactly dt since the last tick
                op._last_tick = _time.monotonic() - dt
                return timer()

            r = timer()
            check(r == {'RUNNING_MODAL'}, "TIMER event should be consumed (got %r)" % (r,))
            check(rt._ticks >= 1, "timer tick should advance the runtime")
            # unknown timer handle is ignored
            check(modal(Ev('TIMER', timer=123456)) == {'RUNNING_MODAL'}, "foreign timer ignored")

            # --- WASD via real key events + timer ticks ---------------------------------
            x0, y0 = st.x, st.y
            modal(Ev('W', 'PRESS'))
            modal(Ev('W', 'PRESS', is_repeat=True))  # key repeat must not double-add
            for _ in range(45):
                timer_dt()
            moved = math.hypot(st.x - x0, st.y - y0)
            check(moved > 0.4, "holding W with timer ticks should walk (moved %.3f m)" % moved)
            # Blender BVH ray hits are single precision. Check contact separately
            # from the height residual on the flat test plane (units: metres).
            def assert_floor_contact(action):
                print(f"[ground] {action}: grounded={st.on_ground}, z={st.z:.9g}")
                check(st.on_ground, f"{action}: expected ground contact")
                # At a 500 m ray origin, one float32 ULP is about 3.05e-5 m.
                approx(st.z, 0.0, 1e-4, f"{action}: height above the test plane")
            assert_floor_contact("walking")
            modal(Ev('W', 'RELEASE'))

            # --- mouse look delta (window-center relative) --------------------------------
            cx, cy = int(win.width) // 2, int(win.height) // 2
            yaw0, pitch0 = st.yaw, st.pitch
            modal(Ev('MOUSEMOVE', mouse_x=cx + 40, mouse_y=cy + 10))
            approx(wt.angle_delta(st.yaw, wt.wrap_deg(yaw0 + 40 * wt.MOUSE_SENSITIVITY)), 0.0, 0.01,
                   "mouse dx -> yaw delta")
            approx(st.pitch - pitch0, 10 * wt.MOUSE_SENSITIVITY, 1e-6, "mouse dy -> pitch delta")
            modal(Ev('MOUSEMOVE', mouse_x=cx, mouse_y=cy))  # at center: must not rotate
            approx(st.pitch - pitch0, 10 * wt.MOUSE_SENSITIVITY, 1e-6, "zero mouse delta ignored")

            # --- V first/third person -----------------------------------------------------
            modal(Ev('V', 'PRESS')); modal(Ev('V', 'RELEASE'))
            check(st.mode == "first", "V -> first person via modal")
            check(abs(rt.cam.data.lens - wt.LENS_FIRST) < 1e-6, "first-person lens set via modal")
            check(rt._avatar.root.hide_get(), "avatar hidden in first person via modal")
            timer()
            modal(Ev('V', 'PRESS')); modal(Ev('V', 'RELEASE'))
            check(st.mode == "third" and abs(rt.cam.data.lens - wt.LENS_THIRD) < 1e-6,
                  "V -> back to third person via modal")

            # --- digit teleport / Tab cycling / R reset / Space jump ----------------------
            modal(Ev('TWO', 'PRESS')); modal(Ev('TWO', 'RELEASE'))
            check(st.spawn_index == 1 and close3((st.x, st.y), SPAWNS[1][1][:2], 1e-5),
                  "TWO key teleports to spawn #2 (图书馆) via modal")
            check(rt.toast_text == "图书馆" and rt.toast_kind == "arrive", "teleport toast set via modal")
            modal(Ev('TAB', 'PRESS')); modal(Ev('TAB', 'RELEASE'))
            check(st.spawn_index == 2, "Tab cycles to the next spawn via modal")
            # Shift+Tab requires a fresh press carrying shift=True
            modal(Ev('TAB', 'PRESS', shift=True)); modal(Ev('TAB', 'RELEASE', shift=True))
            check(st.spawn_index == 1, "Shift+Tab goes back one spawn via modal")
            modal(Ev('T', 'PRESS')); modal(Ev('T', 'RELEASE'))
            check(st.spawn_index == 2, "T cycles forward via modal")
            # jump: Space PRESS queues, the next TIMER consumes it
            modal(Ev('SPACE', 'PRESS')); modal(Ev('SPACE', 'RELEASE'))
            for _ in range(6):
                timer_dt()
            check(not st.on_ground and st.z > 0.05, "Space + timer ticks jumps (z=%.3f)" % st.z)
            for _ in range(75):
                timer_dt()
            assert_floor_contact("jump landing")
            modal(Ev('R', 'PRESS')); modal(Ev('R', 'RELEASE'))
            check(st.spawn_index == 2 and close3((st.x, st.y), SPAWNS[2][1][:2], 1e-5)
                  and abs(wt.angle_delta(st.yaw, SPAWNS[2][2])) < 1e-6,
                  "R resets to the current spawn position + yaw via modal")

            # --- Q exits and everything is restored --------------------------------------
            r = modal(Ev('Q', 'PRESS'))
            check(r == {'FINISHED'} and op._finished, "Q should finish the modal operator")
            check(rv3d.view_perspective == orig_persp, "view perspective restored after Q")
            check(space.camera is orig_space_cam, "SpaceView3D.camera restored after Q")
            check(sc.camera is cam, "scene.camera is the original camera after Q")
            check(close3(cam.location, tuple(orig_loc), 1e-6), "camera location restored after modal exit")
            check(close3(cam.rotation_euler, tuple(orig_rot), 1e-6), "camera rotation restored after modal exit")
            approx(cam.data.lens, orig_lens, 1e-6, "lens restored after modal exit")
            check(not [o for o in bpy.data.objects if o.name.startswith("SDU_Explorer")],
                  "avatar removed after modal exit")
            check(wt._ACTIVE is None and sys.modules['_sdu_walkthrough_registry'].active is None,
                  "active operator cleared after exit")
            # events after finish are harmless
            check(modal(Ev('W', 'PRESS')) == {'FINISHED'}, "modal call after finish returns FINISHED")
            check(timer() == {'FINISHED'}, "late timer after finish ignored")

            # --- second session: F8 is also an exit key inside the modal ------------------
            op2 = Dummy()
            check(wt.SDU_OT_walk_start._begin(op2, ctx) is True, "second modal session starts")
            check(rv3d.view_perspective == 'CAMERA', "second session switches to CAMERA again")
            r = wt.SDU_OT_walk_start.modal(op2, ctx, Ev('F8', 'PRESS'))
            check(r == {'FINISHED'} and op2._finished, "F8 exits the active modal session")
            check(rv3d.view_perspective == orig_persp and sc.camera is cam, "state restored after F8 exit")
            # --- third session: ESC exits and restores the viewport camera state too ------
            op3 = Dummy()
            check(wt.SDU_OT_walk_start._begin(op3, ctx) is True, "third modal session starts")
            r = wt.SDU_OT_walk_start.modal(op3, ctx, Ev('ESC', 'PRESS'))
            check(r == {'FINISHED'} and op3._finished, "ESC exits the active modal session")
            check(rv3d.view_perspective == orig_persp and sc.camera is cam,
                  "state restored after ESC exit (persp=%r want %r; camera=%r want %r)" % (
                      rv3d.view_perspective, orig_persp, sc.camera, cam))
            check(space.camera is orig_space_cam, "SpaceView3D.camera restored after ESC exit")
            check(not [o for o in bpy.data.objects if o.name.startswith("SDU_Explorer")],
                  "no avatar left after three modal sessions")

    def t_unregister():
        # make sure all runtimes are closed before unregistering
        ok = wt.unregister()
        check(ok is True, "unregister() returns True")
        check(getattr(bpy.types, "SDU_OT_walk_start", None) is None, "operator class unregistered")
        leftover = []
        wm = bpy.context.window_manager
        for kcname in ("addon", "user"):
            kc = getattr(wm.keyconfigs, kcname, None)
            if kc is None:
                continue
            for km in kc.keymaps:
                for kmi in km.keymap_items:
                    if kmi.idname == "sdu.walk_start":
                        leftover.append((kcname, km.name))
        check(not leftover, "keymap items left after unregister: %r" % (leftover,))
        reg = sys.modules.get("_sdu_walkthrough_registry")
        check(reg is not None and reg.hint_handle is None, "hint handler removed")
        # re-register so the script ends in a usable state
        check(wt.register() is True, "re-register after unregister")

    tests = [
        ("register operator + F8 + hint + font", t_register),
        ("CollisionWorld floor/occupancy/bounds/ray", t_collision_world),
        ("WalkRuntime start: camera, avatar, spawn", t_runtime_start),
        ("WalkRuntime walking + cameras + V", t_runtime_walk_and_camera),
        ("WalkRuntime teleport / Tab cycle / R reset", t_teleport_cycle_reset),
        ("WalkRuntime water block + jump + step-up", t_runtime_collision_and_jump),
        ("WalkRuntime camera collision/squeeze/floor", t_runtime_camera_collision),
        ("WalkRuntime cleanup restores everything", t_runtime_cleanup),
        ("restart + reuse pre-existing avatar", t_restart_and_reuse_existing_avatar),
        ("fallbacks: no collision/spawns/camera", t_fallbacks),
        ("modal operator glue (begin/ticks/mouse/keys/exit)", t_modal_glue),
        ("unregister removes operator/keymap/hint", t_unregister),
    ]
    try:
        for name, fn in tests:
            c.run(name, fn)
    finally:
        # best-effort cleanup if a test failed midway
        try:
            rt = state.get("rt")
            if rt is not None:
                rt.cleanup()
        except Exception:
            pass
    print("ALL BLENDER TESTS PASSED (%d)" % c.n)


def autoexec_check():
    """Run on `Blender -b --enable-autoexec <injected.blend> --python test_walkthrough.py -- --autoexec-check`."""
    ok = True
    try:
        mod = sys.modules.get("_sdu_walkthrough_registry")
        check(getattr(bpy.types, "SDU_OT_walk_start", None) is not None,
              "operator class was not registered by the auto-run text module")
        check(mod is not None and getattr(mod, "hint_handle", None) is not None,
              "idle hint draw handler missing after auto-run")
        check(mod is not None and getattr(mod, "font_loaded", False) is True, "HUD font not loaded")
        found = []
        wm = bpy.context.window_manager
        for kcname in ("addon", "user"):
            kc = getattr(wm.keyconfigs, kcname, None)
            if kc is None:
                continue
            for km in kc.keymaps:
                for kmi in km.keymap_items:
                    if kmi.idname == "sdu.walk_start" and kmi.type == "F8":
                        found.append((kcname, km.name))
        check(found, "F8 keymap for sdu.walk_start missing after auto-run")
        txt = bpy.data.texts.get("sdu_walkthrough.py")
        check(txt is not None and txt.use_module, "injected script text missing or not a module")
        with open(os.path.join(HERE, "walkthrough.py"), "r", encoding="utf-8") as f:
            check(txt.as_string() == f.read(), "injected script text differs from walkthrough.py on disk")
        instr = bpy.data.texts.get("使用漫游说明.txt")
        check(instr is not None and len(instr.as_string()) > 500, "Chinese instruction text missing")
        check(bool(bpy.context.scene.get("walkthrough_installed")), "walkthrough_installed scene marker missing")
        # the text module itself registered us, so we can start a runtime with the injected copy
        wt = sys.modules.get("__main__")
        rna = bpy.ops.sdu.walk_start.get_rna_type()
        print("[autoexec] operator:", rna.name, "| keymap:", found[0])
        print("[autoexec] registry font:", getattr(mod, "font_loaded", None), getattr(mod, "font_id", None))
    except Exception as exc:
        ok = False
        print("[autoexec] FAIL:", type(exc).__name__, exc)
        traceback.print_exc()
    if ok:
        print("AUTOEXEC CHECK PASSED")
        return 0
    print("AUTOEXEC CHECK FAILED")
    return 1


def fallback_smoke():
    """Run on ANY injected .blend (e.g. the miniature SJTU scene) to check fallbacks.

    The blend should be opened with ``--enable-autoexec``.  Exercises WalkRuntime start,
    a few walk ticks, view toggle, teleport to the fallback spawn and cleanup.  Intended for
    scenes without the SDU walk_* properties (no collision mesh -> z=0 plane, no spawns ->
    camera ground position).
    """
    try:
        import walkthrough as wt
        scene = bpy.context.scene
        info = {"scene": scene.name, "file": bpy.data.filepath}
        rt = wt.WalkRuntime(scene)
        info["probe"] = type(rt.probe).__name__
        info["spawns"] = len(rt.spawns)
        info["spawn1"] = rt.spawns[0]["name"]
        info["eye_height"] = rt.eye_height
        info["mode"] = rt.state.mode
        for _ in range(30):
            rt.update(1.0 / 60.0, wt.InputState(forward=1))
        info["pos_after_walk"] = [round(rt.state.x, 2), round(rt.state.y, 2), round(rt.state.z, 2)]
        rt.toggle_view(); info["mode_after_V"] = rt.state.mode
        rt.update(1.0 / 60.0, wt.InputState())
        rt.toggle_view()
        rt.teleport(0)
        rt.cleanup()
        leftover = [o.name for o in bpy.data.objects if o.name.startswith("SDU_Explorer")]
        check(not leftover, "leftover avatar objects after cleanup: %r" % (leftover,))
        check(len([c for c in bpy.data.collections if c.name.startswith("SDU_Walkthrough_Runtime")]) == 0,
              "runtime collection left behind")
        print("[fallback-smoke]", json.dumps(info, ensure_ascii=False))
        print("FALLBACK_SMOKE_OK")
        return 0
    except Exception as exc:
        print("[fallback-smoke] FAIL:", type(exc).__name__, exc)
        traceback.print_exc()
        print("FALLBACK_SMOKE_FAILED")
        return 1


# ========================================================================================
# Entry point
# ========================================================================================

def main(argv=None):
    argv = list(sys.argv if argv is None else argv)
    rest = argv[argv.index("--") + 1:] if "--" in argv else argv[1:]
    workdir = "/tmp/sdu_walkthrough_test"
    i = 0
    while i < len(rest):
        a = rest[i]
        if a == "--workdir" and i + 1 < len(rest):
            workdir = rest[i + 1]; i += 2; continue
        if a == "--scene-out" and i + 1 < len(rest):
            if not HAS_BPY:
                print("--scene-out needs Blender"); return 2
            build_test_scene(rest[i + 1]); return 0
        if a == "--autoexec-check":
            if not HAS_BPY:
                print("--autoexec-check needs Blender"); return 2
            return autoexec_check()
        if a == "--fallback-smoke":
            if not HAS_BPY:
                print("--fallback-smoke needs Blender"); return 2
            return fallback_smoke()
        if a == "--inject-and-test" and i + 1 < len(rest):
            # build + inject via subprocess is handled by run_tests.sh; kept for convenience
            pass
        i += 1
    if not HAS_BPY:
        run_pure_tests()
        return 0
    run_blender_tests(workdir)
    return 0


if __name__ == "__main__":
    try:
        rc = main()
    except TestFail as exc:
        print("TEST FAILURE:", exc)
        rc = 1
    except Exception:
        traceback.print_exc()
        rc = 1
    if rc:
        sys.exit(rc)
