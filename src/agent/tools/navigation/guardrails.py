"""Guardrails to enforce workspace boundaries on navigation and file management functions."""
import os
import asyncio
from typing import Callable, Any
from functools import wraps
from pathlib import Path
from src.agent.tools.navigation.config import (
    get_agent_workspace_base_path,
    AGENT_WORKSPACE_BASE_PATH
)
from src.agent.tools.navigation.util import normalize_path

# Cached base path for sync operations (set on first async call)
_CACHED_BASE_PATH: Path | None = None

def enforce_workspace_boundary(func: Callable) -> Callable:
    """
    Decorator that enforces workspace boundaries on navigation and file management functions.

    If the operation would take the agent outside the workspace,
    it fails and returns the agent to the workspace root.
    """
    @wraps(func)
    async def async_wrapper(*args, **kwargs) -> Any:
        try:
            # Check we are in the workspace before executing the function
            if (error_msg := await _reset_to_workspace_root_if_outside_async()):
                return error_msg

            # Execute the function
            result = await func(*args, **kwargs)

            # Check we are in the workspace again after execution
            if (error_msg := await _reset_to_workspace_root_if_outside_async()):
                return error_msg
            return result
        # pylint: disable=broad-exception-caught
        except Exception as e:
            # On any error, ensure we're in a safe location
            try:
                if (error_msg := await _reset_to_workspace_root_if_outside_async()):
                    return error_msg
            except Exception:
                pass
            return f"Error: {e}"

    @wraps(func)
    def sync_wrapper(*args, **kwargs) -> Any:
        try:
            # Check we are in the workspace before executing the function
            if (error_msg := _reset_to_workspace_root_if_outside()):
                return error_msg

            # Execute the function
            result = func(*args, **kwargs)

            # Check we are in the workspace again after execution
            if (error_msg := _reset_to_workspace_root_if_outside()):
                return error_msg
            return result
        # pylint: disable=broad-exception-caught
        except Exception as e:
            # On any error, ensure we're in a safe location
            try:
                if (error_msg := _reset_to_workspace_root_if_outside()):
                    return error_msg
            except Exception:
                pass
            return f"Error: {e}"

    # Return the appropriate wrapper based on whether the function is async
    if asyncio.iscoroutinefunction(func):
        return async_wrapper
    return sync_wrapper

async def _reset_to_workspace_root_if_outside_async() -> str | None:
    base_path = await get_agent_workspace_base_path()
    error_message = f"Error: Operation is outside the agent workspace. \
    Returned to root: {base_path}"
    current_dir = await asyncio.to_thread(os.getcwd)
    if not await _is_within_workspace_async(current_dir):
        await asyncio.to_thread(os.chdir, base_path)
        return error_message
    return None

def _reset_to_workspace_root_if_outside() -> str | None:
    # This is kept synchronous for legacy sync code paths
    # Uses cached base path that must be set by async initialization

    # Try to use the cached value from config module
    base_path = AGENT_WORKSPACE_BASE_PATH if AGENT_WORKSPACE_BASE_PATH is not None \
        else _CACHED_BASE_PATH

    if base_path is None:
        return "Error: Workspace base path not initialized. Run an async operation first."

    error_message = f"Error: Operation is outside the agent workspace. \
    Returned to root: {base_path}"
    current_dir = os.getcwd()
    if not _is_within_workspace(current_dir, base_path):
        os.chdir(base_path)
        return error_message
    return None

async def _is_within_workspace_async(path: str) -> bool:
    """Check if path is within the allowed workspace directory (async version)."""
    try:
        base_path = await get_agent_workspace_base_path()
        # Cache for sync operations
        abs_path = normalize_path(path)
        abs_path.relative_to(base_path)
        return True
    except ValueError:
        # relative_to raises ValueError if path is not a subpath
        return False

def _is_within_workspace(path: str, base_path=None) -> bool:
    """Check if path is within the allowed workspace directory.

    Args:
        path: Path to check
        base_path: Base workspace path. If None, uses cached value from async operations.
    """

    if base_path is None:
        # Try to use cached value
        base_path = AGENT_WORKSPACE_BASE_PATH if AGENT_WORKSPACE_BASE_PATH is not None \
            else _CACHED_BASE_PATH
        if base_path is None:
            raise RuntimeError("Workspace base path not initialized. Run an async operation first.")

    try:
        abs_path = normalize_path(path)
        abs_path.relative_to(base_path)
        return True

    except ValueError:
        # relative_to raises ValueError if path is not a subpath
        return False
