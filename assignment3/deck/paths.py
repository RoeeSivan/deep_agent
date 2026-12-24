"""Path rules for build_deck. FilesystemBackend does not protect custom tools, so we do."""

import re
from pathlib import Path

OUTPUT_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,60}\.pptx")


class PathRejected(ValueError):
    """The requested path is not allowed."""


def _inside(path: Path, folder: Path) -> Path:
    """Check containment after symlinks and '..' are resolved."""
    resolved = path.resolve()
    if not resolved.is_relative_to(folder.resolve()):
        raise PathRejected(f"path leaves the allowed folder: {path.name}")
    return resolved


def resolve_spec(workspace: Path, spec_path: str) -> Path:
    """Resolve an agent path. A leading '/' means the workspace root, as in the agent's own file tools."""
    relative = spec_path.strip().lstrip("/")
    if ".." in Path(relative).parts or "\\" in relative or not relative.endswith(".json"):
        raise PathRejected("spec_path must be a .json file inside the workspace, without '..'")
    resolved = _inside(workspace / relative, workspace)
    if not resolved.is_file():
        raise PathRejected(f"spec file not found: /{relative}")
    return resolved


def resolve_output(output_dir: Path, output_name: str) -> Path:
    """Accept a bare file name only, and never overwrite an earlier version."""
    if not OUTPUT_NAME.fullmatch(output_name):
        raise PathRejected("output_name must be a bare file name such as deck_v1.pptx (no folders, no '..')")
    resolved = _inside(output_dir / output_name, output_dir)
    if resolved.exists():
        raise PathRejected(f"{output_name} already exists; use a new version name")
    return resolved
