"""Data locations (ADR-0014 rule 7). Everything under the data root is gitignored."""

import os
from pathlib import Path


def repo_root() -> Path:
    """The repository root: the nearest parent of the working directory holding pipeline/."""
    here = Path.cwd().resolve()
    for candidate in (here, *here.parents):
        if (candidate / "pipeline" / "pyproject.toml").is_file():
            return candidate
    raise RuntimeError("Run from inside the repository, or set ROVELLONS_DATA.")


def data_root() -> Path:
    env = os.environ.get("ROVELLONS_DATA")
    return Path(env) if env else repo_root() / "data"


def raw(source: str) -> Path:
    path = data_root() / "raw" / source
    path.mkdir(parents=True, exist_ok=True)
    return path


def processed() -> Path:
    path = data_root() / "processed"
    path.mkdir(parents=True, exist_ok=True)
    return path
