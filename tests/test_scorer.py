"""Offline unit and CLI tests for readme-score-cli."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from readme_score import __version__, score_file, score_readme
from readme_score.cli import main
from readme_score.scorer import normalize_github_raw_url

COMPLETE_README = """# awesome-tool

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![CI](https://img.shields.io/badge/CI-passing-brightgreen.svg)](https://github.com/example/awesome-tool/actions)

A blazing-clear one-sentence value proposition for developers.

![Terminal Demo](assets/demo.png)

## Quick Start

```bash
pip install awesome-tool
```

## Usage

```bash
awesome-tool --help
```

```bash
awesome-tool README.md --json
```

See the [Live Docs](https://example.com/docs) for configuration details.

## Contributing

Pull requests are welcome! Run tests before submitting.

## License

MIT License — see [LICENSE](LICENSE).
"""

WEAK_README = """Just some notes without a heading or setup steps.
"""


class TestReadmeScorer(unittest.TestCase):
    def test_complete_readme_scores_100(self) -> None:
        report = score_readme(COMPLETE_README, source="COMPLETE.md")
        self.assertEqual(report.score, 100)
        self.assertEqual(report.max_score, 100)
        self.assertEqual(report.grade, "A")
        self.assertEqual(report.fixes, [])

    def test_weak_readme_reports_low_score_and_actionable_fixes(self) -> None:
        report = score_readme(WEAK_README, source="WEAK.md")
        self.assertLess(report.score, 30)
        self.assertEqual(report.grade, "D")
        self.assertGreaterEqual(len(report.fixes), 6)
        self.assertTrue(any("H1" in f or "Title" in f for f in report.fixes))
        self.assertTrue(any("LICENSE" in f for f in report.fixes))

    def test_badges_do_not_count_as_visual_screenshots(self) -> None:
        only_badges = """# My Project

A clear one-line description of what this library solves.

[![License](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![PyPI](https://img.shields.io/badge/PyPI-1.0.0-green.svg)](https://pypi.org)
"""
        report = score_readme(only_badges)
        visual_check = next(c for c in report.checks if c.id == "visuals")
        self.assertEqual(visual_check.status, "fail")
        self.assertEqual(visual_check.points, 0)

    def test_normalize_github_blob_url(self) -> None:
        blob = "https://github.com/Hari-Haran-A-07/readme-score-cli/blob/main/README.md"
        expected = "https://raw.githubusercontent.com/Hari-Haran-A-07/readme-score-cli/main/README.md"
        self.assertEqual(normalize_github_raw_url(blob), expected)

    def test_score_file_and_cli_flags(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            readme_path = Path(tmp) / "README.md"
            readme_path.write_text(COMPLETE_README, encoding="utf-8")

            report = score_file(readme_path)
            self.assertEqual(report.score, 100)

            self.assertEqual(main([str(readme_path), "--min-score", "90"]), 0)
            self.assertEqual(main([str(readme_path), "--min-score", "101"]), 2)

            weak_path = Path(tmp) / "WEAK.md"
            weak_path.write_text(WEAK_README, encoding="utf-8")
            self.assertEqual(main([str(weak_path), "--min-score", "80"]), 1)
            self.assertEqual(main([str(Path(tmp) / "DOES_NOT_EXIST.md")]), 2)

    def test_cli_subprocess_json_help_and_version(self) -> None:
        repo_root = Path(__file__).resolve().parent.parent

        ver = subprocess.run(
            [sys.executable, "-m", "readme_score.cli", "--version"],
            cwd=repo_root,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(ver.returncode, 0)
        self.assertIn(f"readme-score v{__version__}", ver.stdout)

        help_res = subprocess.run(
            [sys.executable, "-m", "readme_score.cli", "--help"],
            cwd=repo_root,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(help_res.returncode, 0)
        self.assertIn("--min-score", help_res.stdout)

        with tempfile.TemporaryDirectory() as tmp:
            readme_path = Path(tmp) / "README.md"
            readme_path.write_text(COMPLETE_README, encoding="utf-8")
            json_res = subprocess.run(
                [sys.executable, "-m", "readme_score.cli", str(readme_path), "--json"],
                cwd=repo_root,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(json_res.returncode, 0)
            payload = json.loads(json_res.stdout)
            self.assertEqual(payload["score"], 100)
            self.assertEqual(payload["grade"], "A")

    def test_cli_scores_local_http_url(self) -> None:
        class _Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:  # noqa: N802
                body = COMPLETE_README.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/markdown; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, format: str, *args: object) -> None:  # noqa: A002
                return

        server = HTTPServer(("127.0.0.1", 0), _Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            port = server.server_address[1]
            rc = main([f"http://127.0.0.1:{port}/README.md", "--min-score", "95"])
            self.assertEqual(rc, 0)
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
