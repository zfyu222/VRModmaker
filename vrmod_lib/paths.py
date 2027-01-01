"""Canonical filesystem paths for the VRModmaker repository."""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
VENV_PYTHON = REPO_ROOT / ".venv" / "Scripts" / "python.exe"
SKILLS_DIR = REPO_ROOT / ".agents" / "skills"
CLAUDE_SKILLS_DIR = REPO_ROOT / ".claude" / "skills"
VENDOR_DIR = REPO_ROOT / "vendor"
TEMPLATES_DIR = REPO_ROOT / "templates"
CHECKLISTS_DIR = REPO_ROOT / "checklists"
DEFAULT_GAMES_DIR = REPO_ROOT / "games"

EXPECTED_SKILLS = (
    "vr-mod-research",
    "vr-game-design",
    "vr-controls-design",
    "vr-mod-test-harness",
    "vr-feedback-loop",
    "vr-mod-game-patches",
    "vr-mod-release",
    "vr-playbook-lookup",
)

EXPECTED_VENDOR_REPOS = (
    "vr-modding-playbook",
    "xr-sim",
    "xr-tape",
    "vrframework",
    "vr-modding-with-agents",
)


def python_exe() -> Path:
    """Return the project venv Python executable if present, else current interpreter."""
    if VENV_PYTHON.is_file():
        return VENV_PYTHON
    return Path(sys.executable)


def vendor_manifest() -> Path:
    return VENDOR_DIR / "MANIFEST.json"


def playbook_root() -> Path:
    return VENDOR_DIR / "vr-modding-playbook"


def vrframework_guides_dir() -> Path:
    return VENDOR_DIR / "vrframework" / "guides"


def controls_skill_dir() -> Path:
    return SKILLS_DIR / "vr-controls-design"


def design_benchmarks_dir() -> Path:
    return SKILLS_DIR / "vr-game-design" / "benchmarks"


def vrref_tests_exe() -> Path:
    return playbook_root() / "reference" / "build-nmake" / "vrref_tests.exe"


def xrsim_bin_dir(arch: str) -> Path:
    return VENDOR_DIR / "xr-sim" / "build" / f"{arch}-nmake" / "bin"


def xrsim_dll(arch: str) -> Path:
    return xrsim_bin_dir(arch) / "xrsim.dll"


def xrsim_runtime_json(arch: str) -> Path:
    return xrsim_bin_dir(arch) / f"xrsim-{arch}.json"


def xrtape_layer_dir(arch: str) -> Path:
    return VENDOR_DIR / "xr-tape" / "build" / f"{arch}-nmake" / "bin" / "RelWithDebInfo"


def xrtape_dll(arch: str) -> Path:
    return xrtape_layer_dir(arch) / "xrtape_layer.dll"


def xrtape_manifest(arch: str) -> Path:
    return xrtape_layer_dir(arch) / "xrtape_api_layer.json"


def xrtape_check_script() -> Path:
    return VENDOR_DIR / "xr-tape" / "tools" / "xrtape_check.py"


def harness_script(name: str) -> Path:
    return SKILLS_DIR / "vr-mod-test-harness" / "scripts" / f"{name}.py"
