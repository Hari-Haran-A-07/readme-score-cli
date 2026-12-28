"""Command-line interface for readme-score-cli."""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Sequence

from . import __version__
from .scorer import ReadmeReport, score_file, score_url


def _supports_color() -> bool:
    return bool(sys.stdout.isatty() and not os.environ.get("NO_COLOR"))


def _c(text: str, code: str, enabled: bool) -> str:
    return f"\033[{code}m{text}\033[0m" if enabled else text


def format_report(report: ReadmeReport, *, use_color: bool | None = None) -> str:
    """Render a human-readable terminal audit report."""
    color = _supports_color() if use_color is None else use_color
    score_code = "32" if report.score >= 85 else "33" if report.score >= 60 else "31"

    lines: list[str] = [
        "",
        _c(f"README Score Report: {report.source}", "1", color),
        f"Score: {_c(f'{report.score}/{report.max_score}', f'1;{score_code}', color)} (Grade {report.grade})",
        "",
        _c(f"{'STATUS':<6}  {'CHECK':<20}  {'PTS':<6}  DETAILS", "1", color),
        f"{'-' * 6}  {'-' * 20}  {'-' * 6}  {'-' * 38}",
    ]

    for chk in report.checks:
        if chk.status == "pass":
            badge = _c("PASS", "32", color)
        elif chk.status == "warn":
            badge = _c("WARN", "33", color)
        else:
            badge = _c("FAIL", "31", color)
        pts = f"{chk.points}/{chk.max_points}"
        lines.append(f"{badge}    {chk.label:<20}  {pts:<6}  {chk.detail}")

    if report.fixes:
        lines.append("")
        lines.append(_c("Actionable Fixes:", "1;36", color))
        for idx, fix in enumerate(report.fixes, start=1):
            lines.append(f"  {idx}. {fix}")
    else:
        lines.append("")
        lines.append(_c("All checks passed! Your README is launch-ready.", "32", color))

    lines.append("")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="readme-score",
        description="Zero-dependency Python CLI to score any GitHub README.md out of 100 and suggest actionable fixes.",
    )
    parser.add_argument(
        "target",
        nargs="?",
        default="README.md",
        help="Path to local README.md or raw GitHub URL (default: ./README.md)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print full structured JSON report",
    )
    parser.add_argument(
        "--min-score",
        type=int,
        default=None,
        metavar="INT",
        help="Exit with code 1 if score is below threshold (0-100) for CI checks",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=10.0,
        metavar="SEC",
        help="HTTP timeout in seconds when auditing a URL (default: 10.0)",
    )
    parser.add_argument(
        "-v",
        "--version",
        action="version",
        version=f"readme-score v{__version__}",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.min_score is not None and not (0 <= args.min_score <= 100):
        print(f"Error: --min-score must be between 0 and 100 (got {args.min_score}).", file=sys.stderr)
        return 2

    target: str = args.target
    try:
        if target.startswith(("http://", "https://")) or "://" in target:
            report = score_url(target, timeout=args.timeout)
        else:
            report = score_file(target)
    except FileNotFoundError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    except RuntimeError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(report.to_dict(), indent=2))
    else:
        print(format_report(report))

    if args.min_score is not None and report.score < args.min_score:
        print(
            f"README score {report.score} is below --min-score threshold ({args.min_score}).",
            file=sys.stderr,
        )
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
