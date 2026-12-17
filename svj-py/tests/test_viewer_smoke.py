"""Smoke test of viewer/svj_viewer_v5.0.html in a headless browser: every example opens, and glTF, USDZ and USDC meshes load.

Needs `pip install playwright` and a browser (`playwright install chromium`, or Chrome / Edge on the machine) and
network access to the CDN that serves three.js; the test is skipped when any of these is missing.
"""
import functools
import http.server
import subprocess
import sys
import threading
import urllib.request
from pathlib import Path

import pytest

playwright_api = pytest.importorskip("playwright.sync_api")

REPO = Path(__file__).resolve().parents[2]
VIEWER = "viewer/svj_viewer_v5.0.html"


@pytest.fixture(scope="module")
def site():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(REPO))
    handler.log_message = lambda *a, **k: None
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


@pytest.fixture(scope="module")
def browser():
    try:
        urllib.request.urlopen("https://cdn.jsdelivr.net/npm/three@0.180.0/package.json", timeout=10).read()
    except Exception as e:
        pytest.skip(f"the three.js CDN is not reachable: {e}")
    with playwright_api.sync_playwright() as p:
        for launch in (lambda: p.chromium.launch(), lambda: p.chromium.launch(channel="chrome"), lambda: p.chromium.launch(channel="msedge")):
            try:
                b = launch()
                break
            except Exception:
                continue
        else:
            pytest.skip("no browser for playwright (run `playwright install chromium`)")
        yield b
        b.close()


@pytest.fixture
def page(browser, site):
    pg = browser.new_page(viewport={"width": 1280, "height": 800})
    pg.problems = []
    pg.on("pageerror", lambda e: pg.problems.append(f"pageerror: {e}"))
    pg.on("console", lambda m: pg.problems.append(f"console.{m.type}: {m.text}")
          if m.type == "error" and "Failed to load resource" not in m.text else None)
    pg.route("**/fonts.g*apis.com/**", lambda r: r.abort())
    pg.goto(f"{site}/{VIEWER}")
    pg.wait_for_selector("#viewport canvas", timeout=30000)
    yield pg
    pg.close()


def _open(page, input_id, path):
    page.set_input_files(f"#{input_id}", str(path))


def _toast(page, ok_text, timeout=60000):
    page.wait_for_function("t => (document.getElementById('mesh-toast')||{}).textContent?.includes(t)", arg=ok_text, timeout=timeout)


def test_the_viewer_starts_without_errors(page):
    page.wait_for_timeout(1500)
    assert page.problems == []


@pytest.mark.parametrize("name", sorted(p.name for p in (REPO / "examples").glob("*.svj.json")))
def test_every_example_opens(page, name):
    _open(page, "file-input", REPO / "examples" / name)
    page.wait_for_function("n => document.getElementById('file-name').textContent.includes(n)", arg=name.removesuffix(".json"), timeout=30000)
    page.wait_for_timeout(300)
    assert page.problems == []



def test_vehicle_cameras(page):
    _open(page, "file-input", REPO / "templates" / "mazda_mx5_nd2_2024.svj.json")
    page.wait_for_function("() => document.getElementById('cam-select').options.length === 4", timeout=30000)
    for cid in ("driver", "hood", "chase"):
        page.evaluate("id => setCameraById(id)", cid)
        page.wait_for_function("id => document.getElementById('cam-label').textContent.includes(id)", arg=cid)
        assert page.is_visible("#cam-label")
    page.keyboard.press("Escape")
    page.wait_for_function("() => document.getElementById('cam-label').style.display === 'none'")
    assert page.input_value("#cam-select") == ""
    assert page.problems == []


@pytest.mark.parametrize("mesh", ["chrono_synth.usdc", "chrono_nissan_patrol.usdc"])
def test_usdc_meshes_load(page, mesh):
    _open(page, "glb-file-input", REPO / "examples" / "meshes" / mesh)
    _toast(page, "✓")
    assert page.problems == []


def _convert(tool, src, dst):
    subprocess.run([sys.executable, str(REPO / "tools" / tool), str(src), str(dst)], check=True, capture_output=True)


def test_a_glb_loads(page, tmp_path):
    pytest.importorskip("pxr")
    out = tmp_path / "patrol.glb"
    _convert("usd2gltf.py", REPO / "examples" / "meshes" / "chrono_nissan_patrol.usdc", out)
    _open(page, "glb-file-input", out)
    _toast(page, "✓")
    assert page.problems == []


def test_a_usdz_loads(page, tmp_path):
    pytest.importorskip("pxr")
    glb, out = tmp_path / "patrol.glb", tmp_path / "patrol.usdz"
    _convert("usd2gltf.py", REPO / "examples" / "meshes" / "chrono_nissan_patrol.usdc", glb)
    _convert("gltf2usd.py", glb, out)
    _open(page, "glb-file-input", out)
    _toast(page, "✓")
    assert page.problems == []
