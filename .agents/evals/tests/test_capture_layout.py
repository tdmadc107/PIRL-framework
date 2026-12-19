"""Unit tests for .skills/pirl-implement/scripts/capture_layout.mjs."""
from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

EVALS = Path(__file__).resolve().parents[1]
REPO = EVALS.parents[1]
RUNNER = REPO / ".skills" / "pirl-implement" / "scripts" / "capture_layout.mjs"


def _run_node(args: list[str], cwd: Path | None = None, env: dict[str, str] | None = None) -> tuple[int, dict]:
    proc = subprocess.run(
        ["node", str(RUNNER), *args],
        cwd=str(cwd or REPO),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    data = json.loads(proc.stdout)
    return proc.returncode, data


FAKE_PLAYWRIGHT_STUB = """
import fs from "node:fs";
let contextCount = 0;
let closedCount = 0;

export const chromium = {
  async launch() {
    return {
      async newContext(opts) {
        contextCount += 1;
        const cid = contextCount;
        const vp = opts.viewport;
        let lastUrl = "";
        return {
          async route() {},
          async newPage() {
            return {
              async addInitScript() {},
              async goto(url) { lastUrl = url; },
              locator() {
                return {
                  first() {
                    return {
                      async click() {},
                      async fill() {},
                      async press() {},
                      async hover() {},
                      async selectOption() {},
                    };
                  },
                };
              },
              keyboard: { async press() {} },
              async waitForSelector() {},
              async waitForTimeout() {},
              async evaluate(_fn, arg) {
                if (!arg || !arg.selectors) return undefined;
                const elements = {};
                for (const sel of arg.selectors) {
                  if (sel === ".hidden-toggle") {
                    elements[sel] = [{ x: 0, y: 0, width: 0, height: 0, zeroBox: true, textLength: 0, styles: {} }];
                  } else {
                    elements[sel] = [{ x: 16, y: 20, width: 44, height: 44, zeroBox: false, textLength: 4, styles: { display: "flex" } }];
                  }
                }
                return {
                  page: {
                    url: lastUrl,
                    innerWidth: vp.width,
                    innerHeight: vp.height,
                    scrollWidth: vp.width,
                    scrollHeight: 1200,
                    scrollX: 0,
                    scrollY: 0,
                    horizontalOverflow: false,
                    contextId: cid,
                  },
                  elements,
                };
              },
              async screenshot({ path: outPath }) {
                fs.writeFileSync(outPath, Buffer.from([0x89, 0x50, 0x4e, 0x47]));
              },
            };
          },
          async close() {
            closedCount += 1;
          },
        };
      },
      async close() {
        if (contextCount !== closedCount) {
          throw new Error(`Leaked BrowserContext: opened=${contextCount}, closed=${closedCount}`);
        }
      },
    };
  },
};
"""


class CaptureLayoutTests(unittest.TestCase):
    def test_dry_run_uses_default_pirl_viewports_and_state_filters(self):
        spec = {
            "baseUrl": "http://localhost:4321",
            "languages": ["vi", {"name": "en", "pathPrefix": "en"}],
            "states": [
                {"name": "top", "path": "/", "fullPage": True, "measureSelectors": ["header"]},
                {"name": "menu-panel", "path": "/", "viewports": ["tablet", "mobile"], "measureSelectors": [".toggle"]},
            ],
        }
        with tempfile.TemporaryDirectory() as tmp:
            spec_path = Path(tmp) / "spec.json"
            spec_path.write_text(json.dumps(spec), encoding="utf-8")
            code, data = _run_node(["--spec", str(spec_path), "--dry-run", "--prefix", "with"])

            self.assertEqual(code, 0)
            self.assertTrue(data["passed"])
            self.assertEqual([v["name"] for v in data["viewports"]], ["desktop", "tablet", "mobile"])
            # 2 languages * (3 viewports for top + 2 viewports for menu-panel) = 10 captures
            self.assertEqual(len(data["captures_planned"]), 10)
            stems = [c["stem"] for c in data["captures_planned"]]
            self.assertIn("with_vi_top_1920x1080", stems)
            self.assertIn("with_en_menu-panel_390x844", stems)
            self.assertNotIn("with_vi_menu-panel_1920x1080", stems)

    def test_style_props_extend_the_defaults_and_reject_other_names(self):
        spec = {
            "baseUrl": "http://localhost:4321",
            "styleProps": ["color", "backgroundColor", "fontSize"],
            "states": [{"name": "top", "path": "/", "measureSelectors": ["header"]}],
        }
        with tempfile.TemporaryDirectory() as tmp:
            spec_path = Path(tmp) / "spec.json"
            spec_path.write_text(json.dumps(spec), encoding="utf-8")
            code, data = _run_node(["--spec", str(spec_path), "--dry-run"])
            self.assertEqual(code, 0)
            self.assertEqual(data["style_props"].count("fontSize"), 1)
            self.assertIn("display", data["style_props"])
            self.assertIn("color", data["style_props"])
            self.assertIn("backgroundColor", data["style_props"])

            spec["styleProps"] = ["color; alert(1)"]
            spec_path.write_text(json.dumps(spec), encoding="utf-8")
            code, data = _run_node(["--spec", str(spec_path), "--dry-run"])
            self.assertNotEqual(code, 0)
            self.assertFalse(data["passed"])
            self.assertTrue(any("styleProps" in e for e in data["errors"]))

    def test_invalid_viewport_reference_fails_cleanly(self):
        spec = {
            "baseUrl": "http://localhost:4321",
            "states": [{"name": "bad", "viewports": ["nonexistent"]}],
        }
        with tempfile.TemporaryDirectory() as tmp:
            spec_path = Path(tmp) / "spec.json"
            spec_path.write_text(json.dumps(spec), encoding="utf-8")
            code, data = _run_node(["--spec", str(spec_path), "--dry-run"])
            self.assertNotEqual(code, 0)
            self.assertFalse(data["passed"])
            self.assertTrue(any("nonexistent" in e for e in data["errors"]))

    def test_isolated_contexts_write_valid_json_and_pngs(self):
        spec = {
            "baseUrl": "http://localhost:4321",
            "viewports": [{"name": "mobile", "width": 390, "height": 844}],
            "states": [
                {"name": "faqopen", "path": "/", "measureSelectors": [".faq"]},
                {"name": "copy", "path": "/", "measureSelectors": [".copy-btn"]},
            ],
        }
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            stub = tmp_path / "fake_pw.mjs"
            stub.write_text(FAKE_PLAYWRIGHT_STUB, encoding="utf-8")
            spec_path = tmp_path / "spec.json"
            spec_path.write_text(json.dumps(spec), encoding="utf-8")
            out_dir = tmp_path / "captures"

            code, data = _run_node(
                ["--spec", str(spec_path), "--out", str(out_dir), "--playwright-path", str(stub)]
            )

            self.assertEqual(code, 0)
            self.assertTrue(data["passed"])
            self.assertEqual(data["captures_count"], 2)
            self.assertEqual(data["zero_box_errors"], [])

            m1 = json.loads((out_dir / "faqopen_390x844.json").read_text(encoding="utf-8"))
            m2 = json.loads((out_dir / "copy_390x844.json").read_text(encoding="utf-8"))
            # Each state must get its own isolated BrowserContext (contextId 1 vs 2)
            self.assertEqual(m1["page"]["contextId"], 1)
            self.assertEqual(m2["page"]["contextId"], 2)
            self.assertTrue((out_dir / "faqopen_390x844.png").is_file())
            self.assertTrue((out_dir / "copy_390x844.png").is_file())

    def test_zero_box_selector_fails_fast(self):
        spec = {
            "baseUrl": "http://localhost:4321",
            "viewports": [{"name": "mobile", "width": 390, "height": 844}],
            "states": [{"name": "menu-panel", "path": "/", "measureSelectors": [".hidden-toggle"]}],
        }
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            stub = tmp_path / "fake_pw.mjs"
            stub.write_text(FAKE_PLAYWRIGHT_STUB, encoding="utf-8")
            spec_path = tmp_path / "spec.json"
            spec_path.write_text(json.dumps(spec), encoding="utf-8")
            out_dir = tmp_path / "captures"

            code, data = _run_node(
                ["--spec", str(spec_path), "--out", str(out_dir), "--playwright-path", str(stub)]
            )

            self.assertNotEqual(code, 0)
            self.assertFalse(data["passed"])
            self.assertEqual(len(data["zero_box_errors"]), 1)
            self.assertEqual(data["zero_box_errors"][0]["selector"], ".hidden-toggle")

    def test_missing_playwright_returns_mcp_fallback_hint(self):
        spec = {
            "baseUrl": "http://localhost:4321",
            "states": [{"name": "top", "path": "/"}],
        }
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            spec_path = tmp_path / "spec.json"
            spec_path.write_text(json.dumps(spec), encoding="utf-8")
            out_dir = tmp_path / "captures"

            # Run from empty tmp_path where playwright is not installed in node_modules, and without the
            # global module folders NODE_PATH adds, so a machine with a global Playwright still has none to find
            env = {key: value for key, value in os.environ.items() if key != "NODE_PATH"}
            code, data = _run_node(["--spec", str(spec_path), "--out", str(out_dir)], cwd=tmp_path, env=env)
            self.assertNotEqual(code, 0)
            self.assertFalse(data["passed"])
            self.assertEqual(data.get("fallback"), "playwright-mcp")


if __name__ == "__main__":
    unittest.main()
