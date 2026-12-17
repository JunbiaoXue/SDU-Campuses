#!/bin/bash
# End-to-end headless test runner for the SDU campus walkthrough.
#
#   ./run_tests.sh                 # pure tests + Blender integration + inject + autoexec + inplace
#   BLENDER=/path/to/blender ./run_tests.sh
#
# Requirements: Blender 5.2 LTS (tested), python3, bash.  Everything runs in the background;
# no GUI / accessibility interaction is used.  Test artifacts go to $TMPDIR/sdu_walkthrough_test
# (override with WORK=/some/dir).
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
BLENDER="${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}"
if [ ! -x "$BLENDER" ]; then BLENDER="$(command -v blender || true)"; fi
if [ -z "$BLENDER" ] || [ ! -x "$BLENDER" ]; then echo "BLENDER not found; set BLENDER=/path/to/blender" >&2; exit 127; fi
WORK="${WORK:-${TMPDIR:-/tmp}/sdu_walkthrough_test}"
SCRIPT="$HERE/test_walkthrough.py"
INJECT="$HERE/inject_walkthrough.py"
mkdir -p "$WORK"
WORK="$(mktemp -d "$WORK/run.XXXXXXXX")"

step() { echo; echo "=== $* ==="; }
fail() { echo "RUN_TESTS_FAILED: $*" >&2; exit 1; }
need() { grep -q "$1" "$2" || fail "missing '$1' in $2"; }

step "1/6 pure-logic tests (python3)"
python3 "$SCRIPT" > "$WORK/pure.log" 2>&1 || { tail -30 "$WORK/pure.log"; fail "pure tests"; }
tail -2 "$WORK/pure.log"
need "ALL PURE TESTS PASSED" "$WORK/pure.log"
echo "PURE_OK"

step "2/6 Blender integration tests: build test scene + collision/runtime/avatar/register"
"$BLENDER" -b --factory-startup --python "$SCRIPT" -- --workdir "$WORK" > "$WORK/blender_tests.log" 2>&1 \
  || { tail -40 "$WORK/blender_tests.log"; fail "blender integration tests"; }
grep -E "^\[blender\]|ALL BLENDER TESTS PASSED" "$WORK/blender_tests.log" | tail -14
need "ALL BLENDER TESTS PASSED" "$WORK/blender_tests.log"
[ -f "$WORK/test_scene_base.blend" ] || fail "test scene not created"
BASE="$WORK/test_scene_base.blend"

step "3/6 inject -> output file (texts + use_module + geometry unchanged verification)"
"$BLENDER" -b --factory-startup --python "$INJECT" -- "$BASE" "$WORK/test_scene_injected.blend" > "$WORK/inject_out.log" 2>&1 \
  || { tail -30 "$WORK/inject_out.log"; fail "inject to output"; }
grep -E "^\[inject\] (text blocks|saved|verified)" "$WORK/inject_out.log"
need "INJECT_OK" "$WORK/inject_out.log"
need '"verified": true' "$WORK/inject_out.log"
need '"geometry_unchanged": true' "$WORK/inject_out.log"
INJ="$WORK/test_scene_injected.blend"

step "4/6 auto-run text module: --enable-autoexec registers operator + F8 + hint + font"
"$BLENDER" -b --enable-autoexec "$INJ" --python "$SCRIPT" -- --autoexec-check > "$WORK/autoexec.log" 2>&1 \
  || { tail -30 "$WORK/autoexec.log"; fail "autoexec check"; }
grep -E "^\[autoexec\]|AUTOEXEC CHECK" "$WORK/autoexec.log"
need "AUTOEXEC CHECK PASSED" "$WORK/autoexec.log"
need "\[SDU Walk\] registered" "$WORK/autoexec.log"

step "5/6 --inplace with automatic backup, then --inplace --no-backup"
cp "$BASE" "$WORK/inplace.blend"
"$BLENDER" -b --factory-startup --python "$INJECT" -- "$WORK/inplace.blend" --inplace > "$WORK/inject_inplace.log" 2>&1 \
  || { tail -30 "$WORK/inject_inplace.log"; fail "inplace inject"; }
need "INJECT_OK" "$WORK/inject_inplace.log"
BACKUP_COUNT="$(ls "$WORK"/inplace.walkthrough_backup_*.blend 2>/dev/null | wc -l | tr -d ' ')"
[ "$BACKUP_COUNT" = "1" ] || fail "expected exactly 1 backup file after --inplace, got $BACKUP_COUNT"
echo "backup: $(ls "$WORK"/inplace.walkthrough_backup_*.blend)"
"$BLENDER" -b --factory-startup --python "$INJECT" -- "$WORK/inplace.blend" --inplace --no-backup > "$WORK/inject_inplace2.log" 2>&1 \
  || { tail -30 "$WORK/inject_inplace2.log"; fail "second inplace inject"; }
need "INJECT_OK" "$WORK/inject_inplace2.log"
BACKUP_COUNT2="$(ls "$WORK"/inplace.walkthrough_backup_*.blend 2>/dev/null | wc -l | tr -d ' ')"
[ "$BACKUP_COUNT2" = "1" ] || fail "--no-backup should not add a backup (count=$BACKUP_COUNT2)"
need '"backup": null' "$WORK/inject_inplace2.log"
"$BLENDER" -b --factory-startup "$WORK/inplace.blend" --python-expr \
  "import bpy; t=bpy.data.texts.get('sdu_walkthrough.py'); assert t is not None and t.use_module is True; i=bpy.data.texts.get('使用漫游说明.txt'); assert i is not None and len(i.as_string())>500; assert all(bool(s.get('walkthrough_installed')) for s in bpy.data.scenes); print('INPLACE_TEXTS_OK')" \
  > "$WORK/inplace_check.log" 2>&1 || { tail -20 "$WORK/inplace_check.log"; fail "inplace content check"; }
need "INPLACE_TEXTS_OK" "$WORK/inplace_check.log"
echo "inplace + backup OK (texts present after re-open)"

step "6/6 optional SJTU fallback smoke (if ../SJTU_Minhang_Campus exists)"
SJTU="$ROOT/SJTU_Minhang_Campus/SJTU_Minhang_Campus.blend"
if [ -f "$SJTU" ]; then
  cp "$SJTU" "$WORK/sjtu_smoke.blend"
  "$BLENDER" -b --factory-startup --python "$INJECT" -- "$WORK/sjtu_smoke.blend" "$WORK/sjtu_smoke_injected.blend" > "$WORK/inject_sjtu.log" 2>&1 \
    || { tail -30 "$WORK/inject_sjtu.log"; fail "SJTU inject"; }
  need "INJECT_OK" "$WORK/inject_sjtu.log"
  "$BLENDER" -b --factory-startup "$WORK/sjtu_smoke_injected.blend" --python "$SCRIPT" -- --fallback-smoke > "$WORK/sjtu_smoke.log" 2>&1 \
    || { tail -30 "$WORK/sjtu_smoke.log"; fail "SJTU fallback smoke"; }
  grep -E "^\[fallback-smoke\]|FALLBACK_SMOKE_OK" "$WORK/sjtu_smoke.log"
  need "FALLBACK_SMOKE_OK" "$WORK/sjtu_smoke.log"
else
  echo "skipped (no $SJTU)"
fi

echo
echo "RUN_TESTS_OK  (artifacts in $WORK)"
