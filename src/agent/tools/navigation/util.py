"""Utility functions for path normalization and environment variable handling."""
import os
import asyncio
from pathlib import Path
from typing import Optional
from dotenv import load_dotenv

def normalize_path(path: str, base_path: Optional[str] = None) -> Path:
    """
    Normalize a path across OSes and WSL/Windows interop.

    Args:
        path: The path to normalize.
        base_path: Optional base path to intelligently join with. If provided and path is relative,
                   will avoid duplicating overlapping path segments.

    Returns:
        Normalized absolute Path object.
    """
    path = str(path).strip()

    # Convert WSL paths (/mnt/c/...) -> Windows (C:\...)
    if path.startswith("/mnt/") and len(path) > 6 and path[5].isalpha() and path[6] == "/":
        drive = path[5].upper()
        rest = path[7:]
        path = f"{drive}:/{rest}"

    # Convert Git Bash /c/... -> Windows C:/...
    elif path.startswith("/") and len(path) > 2 and path[1].isalpha() and path[2] == "/":
        drive = path[1].upper()
        rest = path[3:]
        path = f"{drive}:/{rest}"

    # If no base_path provided, just resolve normally
    if base_path is None:
        return Path(path).resolve()

    # Intelligent joining with overlap detection
    path_obj = Path(path)

    # If already absolute, return as-is
    if path_obj.is_absolute():
        return path_obj.resolve()

    # Handle paths that start with \ or / (relative to drive root, not truly absolute)
    # This is mainly for Windows paths like \some\path that aren't truly absolute
    if path.startswith(('\\', '/')) and not (
        len(path) > 1 and path[1] == ':'
    ):
        path = path.lstrip('\\/')

    # Split paths into parts for comparison
    base_parts = os.path.normpath(str(base_path)).split(os.sep)
    local_parts = os.path.normpath(path).split(os.sep)

    # Check if any suffix of base_path matches a prefix of local path
    for i in range(len(base_parts)):
        base_suffix = base_parts[i:]
        # Check if local path starts with this suffix
        if len(local_parts) >= len(base_suffix):
            if local_parts[:len(base_suffix)] == base_suffix:
                # Found overlap - use base + remaining local parts
                remaining_parts = local_parts[len(base_suffix):]
                if remaining_parts:
                    return Path(base_path).joinpath(*remaining_parts).resolve()
                return Path(base_path).resolve()

    # No overlap found - simple join
    return Path(base_path).joinpath(path).resolve()

async def get_workspace_root() -> Path:
    """Get workspace root directory from environment variable."""
    # Load .env file if it exists
    await asyncio.to_thread(load_dotenv)

    root_dir = os.getenv("AGENT_WORKSPACE_BASE_PATH")
    if not root_dir:
        raise ValueError(
            "AGENT_WORKSPACE_BASE_PATH environment variable is not set. "
            "Please set it in your .env file or environment."
        )
    return normalize_path(root_dir)
