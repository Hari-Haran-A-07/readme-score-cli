"""Zero-dependency GitHub README quality scorer."""

from .scorer import CheckResult, ReadmeReport, score_file, score_readme, score_url

__version__ = "1.0.0"

__all__ = [
    "CheckResult",
    "ReadmeReport",
    "__version__",
    "score_file",
    "score_readme",
    "score_url",
]
