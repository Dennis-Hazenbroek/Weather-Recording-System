#! /usr/bin/env python3
import ast
import configparser
import json
import logging
import os
from pathlib import Path
import ssl
from statistics import mean
import tempfile
import unittest
from unittest.mock import MagicMock, patch
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "main.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)
FUNCTIONS = {"load_json", "save_json", "api_json"}

def namespace():
    ns = dict(json=json, os=os, Path=Path, tempfile=tempfile, logging=logging,
              urllib=urllib, ssl=ssl, platform="linux")
    selected = [n for n in TREE.body if isinstance(n, ast.FunctionDef) and n.name in FUNCTIONS]
    exec(compile(ast.Module(body=selected, type_ignores=[]), str(ROOT / "main.py"), "exec"), ns)
    return ns

class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.ns = namespace()

    def test_source_syntax_and_shebang(self):
        self.assertTrue(SOURCE.startswith("#! /usr/bin/env python3\n"))
        compile(SOURCE, "main.py", "exec")

    def test_json_roundtrip(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "data" / "locations.json"
            self.assertEqual(self.ns["load_json"](p, []), [])
            data = [{"id": 1, "name": "Demo"}]
            self.ns["save_json"](p, data)
            self.assertEqual(self.ns["load_json"](p, []), data)
            self.assertEqual(list(p.parent.iterdir()), [p])

    def test_corrupt_json_not_overwritten(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "observations.json"
            p.write_text("{broken")
            with self.assertRaises(RuntimeError):
                self.ns["load_json"](p, [])
            self.assertEqual(p.read_text(), "{broken")

    def test_wrong_json_type_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "observations.json"
            p.write_text("{}")
            with self.assertRaises(RuntimeError):
                self.ns["load_json"](p, [])

    def check_tls(self, platform):
        self.ns["platform"] = platform
        response = MagicMock()
        response.__enter__.return_value.read.return_value = b'{"ok": true}'
        with patch("urllib.request.urlopen", return_value=response) as request:
            self.assertEqual(self.ns["api_json"]("https://example.com"), {"ok": True})
        ctx = request.call_args.kwargs["context"]
        self.assertEqual(ctx.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(ctx.check_hostname)
        self.assertGreater(ctx.cert_store_stats()["x509_ca"], 0)

    def test_desktop_tls(self):
        self.check_tls("linux")

    def test_android_tls(self):
        self.check_tls("android")

    def test_no_unverified_ssl_context(self):
        self.assertNotIn("_create_unverified_context", SOURCE)
        self.assertNotIn("CERT_NONE", SOURCE)

    def test_build_spec(self):
        cfg = configparser.ConfigParser()
        cfg.read(ROOT / "buildozer.spec")
        app = cfg["app"]
        for key, value in {"version": "1.1.1", "android.minapi": "28",
                           "android.ndk_api": "28", "android.api": "35",
                           "android.archs": "armeabi-v7a", "android.skip_update": "True"}.items():
            self.assertEqual(app[key], value)
        self.assertIn("certifi", app["requirements"].split(","))
        self.assertEqual(app["android.permissions"], "INTERNET")

    def test_sample_data(self):
        folder = ROOT / "demo_data"
        locations = json.loads((folder / "locations.json").read_text())
        readings = json.loads((folder / "observations.json").read_text())
        settings = json.loads((folder / "settings.json").read_text())
        ids = {loc["id"] for loc in locations}
        self.assertTrue(all(-90 <= loc["latitude"] <= 90 and -180 <= loc["longitude"] <= 180 for loc in locations))
        self.assertEqual(len(ids), len(locations))
        self.assertEqual(len({r["id"] for r in readings}), len(readings))
        self.assertTrue(all(r["location_id"] in ids and r["source"] == "Synthetic demo" for r in readings))
        self.assertIn(settings["unit"], ("C", "F"))

    def test_popup_wrapping_patch_present(self):
        self.assertIn('size=lambda widget, size: setattr(widget, "text_size", size)', SOURCE)

if __name__ == "__main__":
    unittest.main()
