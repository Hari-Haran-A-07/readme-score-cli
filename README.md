# readme-score-cli

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-%3E%3D3.10-3776AB?logo=python&logoColor=white)](pyproject.toml)
[![Release](https://img.shields.io/badge/Release-v1.0.0-orange.svg)](https://github.com/Hari-Haran-A-07/readme-score-cli/releases/tag/v1.0.0)
[![Zero Dependencies](https://img.shields.io/badge/dependencies-0-brightgreen.svg)](pyproject.toml)

**Zero-dependency Python CLI that scores any GitHub `README.md` out of 100 and prints actionable fixes for badges, demos, setup steps, and licensing.**

Built strictly on the Python 3.10+ standard library (`argparse`, `re`, `json`, `pathlib`, `urllib.request`). Works on local files, raw GitHub URLs, and GitHub CI pipelines.

![readme-score CLI report](assets/demo-preview.svg)

---

## Quick Start

Install from a local clone (or with `pipx` / `pip`):

```bash
git clone https://github.com/Hari-Haran-A-07/readme-score-cli.git
cd readme-score-cli
pip install .
```

Or run directly without installing via module execution:

```bash
python -m readme_score.cli README.md
```

---

## Usage Examples

```bash
# Audit local README.md
readme-score README.md

# Audit any remote GitHub README (raw URL or blob URL)
readme-score https://raw.githubusercontent.com/Hari-Haran-A-07/dev-port-killer/main/README.md

# Export structured JSON for dashboards or CI scripts
readme-score README.md --json

# Enforce minimum quality bar in CI (exits 1 if score < 80)
readme-score README.md --min-score 80
```

See [Releases & Documentation](https://github.com/Hari-Haran-A-07/readme-score-cli/releases/tag/v1.0.0) for packaged release notes.

---

## Scoring Rubric (`100` Points)

| Check | Max Pts | What It Evaluates |
| :--- | :---: | :--- |
| Title & Value Proposition | `15` | `# H1` project heading + clear 1-line hook right below |
| Status Badges | `10` | `2+` shields.io / CI / license / version badges |
| Installation / Quickstart | `15` | Setup heading + copy-paste install command in a fenced code block |
| Usage Examples | `15` | Usage / CLI examples heading + code blocks |
| Visual / Screenshot | `15` | Non-badge screenshot, GIF, SVG, or terminal recording |
| Demo / Docs Links | `10` | Link to a live demo, docs, or GitHub Releases |
| License Section | `10` | `## License` section + MIT/OSI license mention |
| Contributing Guide | `10` | `## Contributing` section welcoming PRs and tests |

---

## Running Tests

```bash
python -m unittest discover -s tests -v
```

---

## Contributing

Contributions are welcome! Keep runtime dependencies at zero (Python standard library only) and make sure `python -m unittest discover -s tests -v` passes before opening a Pull Request.

---

## License

Released under the [MIT License](LICENSE) — Copyright © 2026 Hari Haran A.
