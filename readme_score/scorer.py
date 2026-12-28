"""Core Markdown parser and 0-100 scoring engine for GitHub README.md files."""

from __future__ import annotations

import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

_BADGE_HOST_PATTERNS = (
    "img.shields.io",
    "shields.io",
    "badgen.net",
    "komarev.com",
    "badge.fury.io",
    "codecov.io/gh",
    "coveralls.io",
    "github.com/",  # filtered further when /badge.svg or /workflows/
)

_IMAGE_EXT_RE = re.compile(r"\.(?:png|jpe?g|gif|webp|svg)(?:[?#].*)?$", re.IGNORECASE)
_FENCED_BLOCK_RE = re.compile(r"(^|\n)```[\s\S]*?\n```", re.MULTILINE)
_MD_IMAGE_RE = re.compile(r"!\[([^\]]*)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
_HTML_IMG_RE = re.compile(r"<img\b[^>]*\bsrc=[\"']([^\"']+)[\"'][^>]*>", re.IGNORECASE)
_MD_LINK_RE = re.compile(r"(?<!!)\[([^\]]+)\]\((https?://[^)\s]+)\)")
_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$", re.MULTILINE)


@dataclass(frozen=True)
class CheckResult:
    """Single scored README quality check."""

    id: str
    label: str
    status: str
    points: int
    max_points: int
    detail: str
    fix: str | None = None


@dataclass(frozen=True)
class ReadmeReport:
    """Complete README audit report."""

    source: str
    score: int
    max_score: int
    grade: str
    checks: list[CheckResult]
    fixes: list[str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "score": self.score,
            "max_score": self.max_score,
            "grade": self.grade,
            "checks": [asdict(c) for c in self.checks],
            "fixes": list(self.fixes),
        }


def _is_badge_url(url: str) -> bool:
    lower = url.lower()
    if any(host in lower for host in ("img.shields.io", "badgen.net", "komarev.com", "badge.fury.io", "codecov.io")):
        return True
    if "actions/workflows" in lower and "badge.svg" in lower:
        return True
    return False


def _collect_images(markdown: str) -> tuple[list[str], list[str]]:
    """Return (badge_urls, visual_media_urls) extracted from Markdown and HTML img tags."""
    badges: list[str] = []
    visuals: list[str] = []

    raw_urls: list[str] = []
    for _, url in _MD_IMAGE_RE.findall(markdown):
        raw_urls.append(url)
    for url in _HTML_IMG_RE.findall(markdown):
        raw_urls.append(url)

    for url in raw_urls:
        if _is_badge_url(url):
            badges.append(url)
        elif _IMAGE_EXT_RE.search(url) or "user-attachments" in url or "user-images" in url or "asciinema.org" in url:
            visuals.append(url)
        else:
            # Non-badge markdown image without explicit extension (e.g. CDN preview)
            visuals.append(url)

    return badges, visuals


def _has_heading(headings: list[tuple[int, str]], keywords: tuple[str, ...]) -> bool:
    for _, title in headings:
        low = title.lower()
        if any(k in low for k in keywords):
            return True
    return False


def _extract_title_and_summary(markdown: str) -> tuple[str | None, str | None]:
    """Extract the primary H1 heading and the first non-empty prose line following it."""
    lines = markdown.splitlines()
    title: str | None = None
    title_idx = -1

    for idx, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("# ") and len(stripped) > 2:
            title = stripped[2:].strip()
            title_idx = idx
            break

    if title is None:
        # Check underline H1 (`Title\n=====`)
        for idx in range(len(lines) - 1):
            if lines[idx].strip() and re.fullmatch(r"=+", lines[idx + 1].strip()):
                title = lines[idx].strip()
                title_idx = idx + 1
                break

    if title is None:
        return None, None

    for line in lines[title_idx + 1 :]:
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith(("#", "[![", "![", "<img", "<a ", "---", "```")):
            if stripped.startswith("##"):
                break
            continue
        clean = stripped.lstrip("> ").strip()
        if len(clean) >= 12:
            return title, clean

    return title, None


def score_readme(markdown: str, source: str = "README.md") -> ReadmeReport:
    """Score a Markdown README string out of 100 and generate actionable fixes."""
    text = markdown.strip()
    headings = [(len(hashes), title.strip()) for hashes, title in _HEADING_RE.findall(text)]
    code_blocks = _FENCED_BLOCK_RE.findall(text)
    badges, visuals = _collect_images(text)
    links = _MD_LINK_RE.findall(text)
    lower_text = text.lower()

    checks: list[CheckResult] = []

    # 1. Title & Value Proposition (15 pts)
    title, summary = _extract_title_and_summary(text)
    if title and summary:
        checks.append(
            CheckResult(
                id="title_value_prop",
                label="Title & Value Prop",
                status="pass",
                points=15,
                max_points=15,
                detail=f"# {title}",
            )
        )
    elif title:
        checks.append(
            CheckResult(
                id="title_value_prop",
                label="Title & Value Prop",
                status="warn",
                points=7,
                max_points=15,
                detail=f"Found '# {title}', missing 1-line value proposition.",
                fix="Add a concise 1-sentence hook right below your # Title explaining what problem this solves.",
            )
        )
    else:
        checks.append(
            CheckResult(
                id="title_value_prop",
                label="Title & Value Prop",
                status="fail",
                points=0,
                max_points=15,
                detail="Missing # H1 title and hook.",
                fix="Start your README with an H1 '# Project Name' followed by a 1-sentence value proposition.",
            )
        )

    # 2. Badges (10 pts)
    if len(badges) >= 2:
        checks.append(
            CheckResult(
                id="badges",
                label="Status Badges",
                status="pass",
                points=10,
                max_points=10,
                detail=f"{len(badges)} badges found",
            )
        )
    elif len(badges) == 1:
        checks.append(
            CheckResult(
                id="badges",
                label="Status Badges",
                status="warn",
                points=5,
                max_points=10,
                detail="1 badge found (recommend 2+)",
                fix="Add shields.io badges for License, CI status, and Language/Version near the top.",
            )
        )
    else:
        checks.append(
            CheckResult(
                id="badges",
                label="Status Badges",
                status="fail",
                points=0,
                max_points=10,
                detail="No badges detected",
                fix="Add 2-4 shields.io badges (MIT License, CI, Python/Node version, Release tag).",
            )
        )

    # 3. Installation / Quick Start (15 pts)
    has_install_heading = _has_heading(headings, ("install", "quick start", "quickstart", "setup", "getting started"))
    has_install_cmd = bool(
        re.search(
            r"\b(pip install|pipx install|uv add|uvx|npm install|npx|yarn add|pnpm add|git clone|curl |brew install|docker run)\b",
            lower_text,
        )
    )
    if has_install_heading and code_blocks and has_install_cmd:
        checks.append(
            CheckResult(
                id="installation",
                label="Install / Quickstart",
                status="pass",
                points=15,
                max_points=15,
                detail="Section + copy-paste install command",
            )
        )
    elif has_install_heading or (code_blocks and has_install_cmd):
        checks.append(
            CheckResult(
                id="installation",
                label="Install / Quickstart",
                status="warn",
                points=8,
                max_points=15,
                detail="Partial setup info",
                fix="Include a dedicated '## Quick Start' / '## Installation' heading with a fenced bash code block.",
            )
        )
    else:
        checks.append(
            CheckResult(
                id="installation",
                label="Install / Quickstart",
                status="fail",
                points=0,
                max_points=15,
                detail="No install instructions",
                fix="Add an '## Installation' section with a 1-2 line fenced command block (e.g. pip install / git clone).",
            )
        )

    # 4. Usage Examples (15 pts)
    has_usage_heading = _has_heading(headings, ("usage", "example", "cli", "options", "flags", "commands", "api"))
    if has_usage_heading and len(code_blocks) >= 2:
        checks.append(
            CheckResult(
                id="usage",
                label="Usage Examples",
                status="pass",
                points=15,
                max_points=15,
                detail=f"{len(code_blocks)} code blocks documented",
            )
        )
    elif has_usage_heading or code_blocks:
        checks.append(
            CheckResult(
                id="usage",
                label="Usage Examples",
                status="warn",
                points=8,
                max_points=15,
                detail="Minimal usage examples",
                fix="Add a '## Usage' section with concrete examples and expected output in fenced code blocks.",
            )
        )
    else:
        checks.append(
            CheckResult(
                id="usage",
                label="Usage Examples",
                status="fail",
                points=0,
                max_points=15,
                detail="No usage examples",
                fix="Add a '## Usage' section showing real commands/code snippets and sample output.",
            )
        )

    # 5. Visual / Screenshot / GIF (15 pts)
    has_asciinema = "asciinema.org" in lower_text or "<video" in lower_text
    if visuals or has_asciinema:
        checks.append(
            CheckResult(
                id="visuals",
                label="Visual / Screenshot",
                status="pass",
                points=15,
                max_points=15,
                detail=f"{len(visuals)} visual asset(s) detected",
            )
        )
    else:
        checks.append(
            CheckResult(
                id="visuals",
                label="Visual / Screenshot",
                status="fail",
                points=0,
                max_points=15,
                detail="No screenshot, GIF, or SVG preview",
                fix="Add an above-the-fold screenshot, terminal GIF (vhs/asciinema), or SVG preview image.",
            )
        )

    # 6. Live Demo or Docs Link (10 pts)
    doc_or_demo_links = [
        url
        for label, url in links
        if not _is_badge_url(url)
        and (
            any(
                kw in label.lower() or kw in url.lower()
                for kw in ("demo", "live", "docs", "documentation", "release", "wiki", "guide", "homepage", "vercel.app")
            )
        )
    ]
    non_badge_links = [url for _, url in links if not _is_badge_url(url)]
    if doc_or_demo_links:
        checks.append(
            CheckResult(
                id="demo_docs",
                label="Demo / Docs Links",
                status="pass",
                points=10,
                max_points=10,
                detail=f"{len(doc_or_demo_links)} demo/docs link(s)",
            )
        )
    elif non_badge_links:
        checks.append(
            CheckResult(
                id="demo_docs",
                label="Demo / Docs Links",
                status="warn",
                points=5,
                max_points=10,
                detail="Links found, none labeled demo/docs",
                fix="Add a clear link to a Live Demo, Releases page, or extended Documentation.",
            )
        )
    else:
        checks.append(
            CheckResult(
                id="demo_docs",
                label="Demo / Docs Links",
                status="fail",
                points=0,
                max_points=10,
                detail="No external demo or docs links",
                fix="Link to your live demo, GitHub Releases, or documentation.",
            )
        )

    # 7. License Section (10 pts)
    has_license_heading = _has_heading(headings, ("license", "licence"))
    has_license_mention = bool(re.search(r"\b(mit license|apache[- ]2\.0|gpl|bsd|license)\b", lower_text))
    if has_license_heading or ("license" in lower_text and "mit" in lower_text):
        checks.append(
            CheckResult(
                id="license",
                label="License Section",
                status="pass",
                points=10,
                max_points=10,
                detail="License documented",
            )
        )
    elif has_license_mention:
        checks.append(
            CheckResult(
                id="license",
                label="License Section",
                status="warn",
                points=5,
                max_points=10,
                detail="License mentioned without dedicated section",
                fix="Add a '## License' section linking directly to your LICENSE file.",
            )
        )
    else:
        checks.append(
            CheckResult(
                id="license",
                label="License Section",
                status="fail",
                points=0,
                max_points=10,
                detail="No license mentioned",
                fix="Add a LICENSE file (e.g., MIT) and document it in a '## License' section.",
            )
        )

    # 8. Contributing Section (10 pts)
    has_contrib_heading = _has_heading(headings, ("contributing", "contribution", "contributors", "development"))
    has_contrib_text = "pull request" in lower_text or "contributing.md" in lower_text
    if has_contrib_heading:
        checks.append(
            CheckResult(
                id="contributing",
                label="Contributing Guide",
                status="pass",
                points=10,
                max_points=10,
                detail="Contributing section present",
            )
        )
    elif has_contrib_text:
        checks.append(
            CheckResult(
                id="contributing",
                label="Contributing Guide",
                status="warn",
                points=5,
                max_points=10,
                detail="Contribution mentioned without section",
                fix="Add a '## Contributing' section explaining how to run tests and open a PR.",
            )
        )
    else:
        checks.append(
            CheckResult(
                id="contributing",
                label="Contributing Guide",
                status="fail",
                points=0,
                max_points=10,
                detail="No contributing guidelines",
                fix="Add a '## Contributing' section welcoming PRs/issues and showing the test command.",
            )
        )

    total = sum(c.points for c in checks)
    max_total = sum(c.max_points for c in checks)
    grade = "A" if total >= 90 else "B" if total >= 75 else "C" if total >= 60 else "D"
    fixes = [c.fix for c in checks if c.fix]

    return ReadmeReport(
        source=source,
        score=total,
        max_score=max_total,
        grade=grade,
        checks=checks,
        fixes=fixes,
    )


def score_file(path: str | Path) -> ReadmeReport:
    """Read and score a local README Markdown file."""
    file_path = Path(path)
    if not file_path.is_file():
        raise FileNotFoundError(f"README file not found: {file_path}")
    content = file_path.read_text(encoding="utf-8")
    return score_readme(content, source=str(file_path))


def normalize_github_raw_url(url: str) -> str:
    """Convert standard GitHub file URLs to raw.githubusercontent.com when applicable."""
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise ValueError(f"Unsupported URL scheme '{parsed.scheme}'. Use http:// or https://.")
    if parsed.netloc.lower() == "github.com":
        parts = [p for p in parsed.path.split("/") if p]
        if len(parts) >= 5 and parts[2] == "blob":
            owner, repo, _, branch = parts[:4]
            rest = "/".join(parts[4:])
            return f"https://raw.githubusercontent.com/{owner}/{repo}/{branch}/{rest}"
    return url


def score_url(url: str, *, timeout: float = 10.0) -> ReadmeReport:
    """Fetch and score a README from an HTTP/HTTPS or raw GitHub URL."""
    resolved = normalize_github_raw_url(url)
    req = urllib.request.Request(
        resolved,
        headers={"User-Agent": "readme-score-cli/1.0.0 (+https://github.com/Hari-Haran-A-07/readme-score-cli)"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
            content = resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"HTTP {exc.code} fetching {resolved}: {exc.reason}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Network error fetching {resolved}: {exc.reason}") from exc
    return score_readme(content, source=resolved)
