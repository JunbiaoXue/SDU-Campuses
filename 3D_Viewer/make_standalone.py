#!/usr/bin/env python3
"""Build SDU_Campus_3D_Viewer.html — a single, offline, double-clickable viewer.

It bundles Three.js r170 + app.js with esbuild into one IIFE, inlines styles.css
and presets.json, and embeds both campus GLBs as base64 script data blocks.
GLTFLoader.parse() consumes the decoded ArrayBuffers, so no fetch/CORS/module
loading is needed when the HTML is opened via file://.

Usage (from anywhere):
    python3 3D_Viewer/make_standalone.py

Requirements on the build machine only: python3 + esbuild + three (already
vendored in 3D_Viewer/vendor). The generated HTML needs NO software beyond a
modern browser. Re-run after changing app.js/styles.css/index.html or models.
"""
from __future__ import annotations

import base64
import datetime as _dt
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
CAMPUSES_DIR = HERE.parent
OUT = CAMPUSES_DIR / "SDU_Campus_3D_Viewer.html"
QA_DIR = HERE / "qa"

MODELS = {
    "qingdao": HERE / "models" / "Shandong_University_Qingdao_Campus.glb",
    "jinan": HERE / "models" / "Shandong_University_Jinan_Center_Campus.glb",
}


def find_esbuild() -> str:
    candidates = [
        CAMPUSES_DIR / "node_modules" / ".bin" / "esbuild",
        HERE / "node_modules" / ".bin" / "esbuild",
    ]
    for c in candidates:
        if c.exists():
            return str(c)
    found = shutil.which("esbuild")
    if found:
        return found
    sys.exit("esbuild not found — run npm install --no-save esbuild at the repository root.")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def build_bundle() -> str:
    esbuild = find_esbuild()
    with tempfile.TemporaryDirectory(prefix="sdu_standalone_") as td:
        out = Path(td) / "viewer.iife.js"
        cmd = [
            esbuild,
            str(HERE / "app.js"),
            "--bundle",
            "--format=iife",
            "--target=es2020",
            "--minify",
            "--alias:three=./vendor/three/build/three.module.min.js",
            "--outfile=" + str(out),
            "--log-level=warning",
        ]
        r = subprocess.run(cmd, cwd=str(HERE), capture_output=True, text=True)
        if r.returncode != 0:
            sys.stderr.write(r.stderr)
            sys.exit("esbuild failed")
        if r.stderr.strip():
            sys.stderr.write(r.stderr)
        return out.read_text(encoding="utf-8")


def replace_block(html: str, start: str, end: str, replacement: str) -> str:
    pat = re.compile(re.escape(start) + r".*?" + re.escape(end), re.S)
    if not pat.search(html):
        sys.exit(f"Marker block not found in index.html: {start}")
    return pat.sub(lambda m: replacement, html, count=1)


def main() -> None:
    html = (HERE / "index.html").read_text(encoding="utf-8")
    css = (HERE / "styles.css").read_text(encoding="utf-8")
    presets = json.loads((HERE / "presets.json").read_text(encoding="utf-8"))
    bundle = build_bundle()

    for key, path in MODELS.items():
        if not path.exists():
            sys.exit(f"Missing model: {path}")

    inline_cfg = {
        "presets": presets,
        "models": {"qingdao": "glb-qingdao", "jinan": "glb-jinan"},
    }
    cfg_json = json.dumps(inline_cfg, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")

    chunks = [
        "<script>window.__SDU_STANDALONE__ = " + cfg_json + ";</script>\n",
    ]
    for key, path in MODELS.items():
        b64 = base64.b64encode(path.read_bytes()).decode("ascii")
        chunks.append(
            f'<script type="application/octet-stream" id="glb-{key}" data-bytes="{path.stat().st_size}">'
            + b64
            + "</script>\n"
        )
    chunks.append("<script>\n" + bundle.replace("</script", "<\\/script") + "\n</script>")
    inline_script = "".join(chunks)

    html = replace_block(html, "<!-- SDU:STYLES -->", "<!-- /SDU:STYLES -->", "<style>\n" + css + "\n</style>")
    html = replace_block(html, "<!-- SDU:HEAD -->", "<!-- /SDU:HEAD -->", "")

    # Remove the external stylesheet/map/module tags only inside the marked block by replacement.
    # SDU:SCRIPT contains the importmap + module script; swap them for inline data + IIFE bundle.
    html = replace_block(html, "<!-- SDU:SCRIPT -->", "<!-- /SDU:SCRIPT -->", inline_script)

    banner = (
        "<!-- 山东大学校园 3D · 山海之间 — standalone offline viewer.\n"
        "     Built " + _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") + " by make_standalone.py.\n"
        "     Three.js r170 (MIT) · GLBs embedded as base64 · no external requests. -->\n"
    )
    html = html.replace("<!doctype html>", "<!doctype html>\n" + banner, 1)

    notices = [CAMPUSES_DIR / "LICENSE", HERE / "vendor/three/LICENSE", CAMPUSES_DIR / "LICENSES/ODbL-1.0-NOTICE.txt"]
    credits = "\n".join(p.read_text(encoding="utf-8") for p in notices)
    html += "\n<!--\n" + credits.replace("--", "- -") + "\n-->\n"
    OUT.write_text(html, encoding="utf-8")

    meta = {
        "generated_at": _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds"),
        "file": OUT.name,
        "bytes": OUT.stat().st_size,
        "sha256": sha256_file(OUT),
        "parts": {
            "bundle_bytes": len(bundle.encode("utf-8")),
            "styles_bytes": len(css.encode("utf-8")),
            "qingdao_glb_bytes": MODELS["qingdao"].stat().st_size,
            "jinan_glb_bytes": MODELS["jinan"].stat().st_size,
            "qingdao_glb_sha256": sha256_file(MODELS["qingdao"]),
            "jinan_glb_sha256": sha256_file(MODELS["jinan"]),
            "presets_sha256": sha256_file(HERE / "presets.json"),
        },
        "app_sha256": sha256_file(HERE / "app.js"),
        "styles_sha256": sha256_file(HERE / "styles.css"),
        "index_sha256": sha256_file(HERE / "index.html"),
    }
    QA_DIR.mkdir(exist_ok=True)
    (QA_DIR / "standalone_build.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {OUT}")
    print(f"  {meta['bytes'] / 1e6:.2f} MB · sha256 {meta['sha256'][:16]}…")
    print(f"  bundle {meta['parts']['bundle_bytes'] / 1e3:.0f} kB · qingdao GLB {meta['parts']['qingdao_glb_bytes'] / 1e6:.1f} MB · jinan GLB {meta['parts']['jinan_glb_bytes'] / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
