"""Navigation tools for the agent to interact with the filesystem."""
import asyncio
import os
from pathlib import Path
from typing import List
from langchain.tools import tool
from src.agent.tools.navigation.util import normalize_path
from src.agent.tools.navigation.config import (REPOSITORIES_DIR, get_agent_workspace_base_path)
from src.agent.tools.navigation.guardrails import enforce_workspace_boundary, _is_within_workspace


@tool("find_files")
@enforce_workspace_boundary
async def find_files(path: str = ".", keyword: str = "", recursive: bool = True) -> List[str]:
    """
    Find all files from the given path (default cwd), filtering optionally by keyword.

    Args:
        path: Starting path for search (default is current directory)
        keyword: Optional keyword to filter filenames
        recursive: If True, search recursively; if False, only search immediate directory
    """
    return await _find_files(path=path, keyword=keyword, recursive=recursive)


@tool("list_files_in_directory")
@enforce_workspace_boundary
def list_files_in_directory(keyword: str = "") -> List[str]:
    """
    List all files in the current working directory, filtering optionally by keyword.

    This is a convenience wrapper around the file finding logic.
    """
    result = _find_files(path=".", keyword=keyword, recursive=False)
    if isinstance(result, list) and result and not result[0].startswith("Error:"):
        return [os.path.basename(f) for f in result]
    return result

async def _find_files(path: str = ".", keyword: str = "", recursive: bool = True) -> List[str]:
    """
    Core implementation for finding files.

    Args:
        path: Starting path for search (default is current directory)
        keyword: Optional keyword to filter filenames
        recursive: If True, search recursively; if False, only search immediate directory
    """
    try:
        start_path = normalize_path(path)

        # Validate path is within workspace and exists as directory
        if not _is_within_workspace(str(start_path)):
            return [f"Error: Path '{path}' is outside the allowed workspace"]

        exists = await asyncio.to_thread(start_path.exists)
        if not exists:
            return [f"Error: Path '{path}' does not exist"]

        is_dir = await asyncio.to_thread(start_path.is_dir)
        if not is_dir:
            return [f"Error: '{path}' is not a directory"]

        # Perform search based on recursive flag
        if recursive:
            return await _find_files_recursive(start_path, keyword)
        return await _find_files_non_recursive(start_path, keyword)
    except OSError as e:
        return [f"Error finding files: {e}"]

async def _find_files_recursive(start_path: Path, keyword: str) -> List[str]:
    """Find files recursively using os.walk."""
    files = []
    has_keyword_filter = keyword and keyword.strip()

    walk_results = await asyncio.to_thread(os.walk, start_path)
    for root, _, files_in_dir in walk_results:
        # Skip .langgraph_api directory
        if ".langgraph_api" in root:
            continue

        for file in files_in_dir:
            if not has_keyword_filter or keyword in file:
                files.append(os.path.join(root, file))

    return files

async def _find_files_non_recursive(start_path: Path, keyword: str) -> List[str]:
    """Find files in current directory only."""
    files = []
    has_keyword_filter = keyword and keyword.strip()

    dir_items = await asyncio.to_thread(os.listdir, start_path)
    for item in dir_items:
        # Skip .langgraph_api and apply keyword filter
        if item == ".langgraph_api":
            continue
        if has_keyword_filter and keyword not in item:
            continue

        item_path = start_path / item
        is_file = await asyncio.to_thread(item_path.is_file)
        if is_file:
            files.append(str(item_path))

    return files


@tool("get_current_directory")
@enforce_workspace_boundary
async def get_current_directory() -> str:
    """Return the current working directory path."""
    return str(await _get_current_directory_async())


async def _get_current_directory_async() -> Path:
    """Return the current working directory path asynchronously."""
    return await asyncio.to_thread(Path.cwd)


@tool("change_directory")
@enforce_workspace_boundary
async def change_directory(path: str) -> str:
    """Change the current working directory with path resolution and safety checks.

    Supports absolute paths, relative paths, and repository names.
    """
    try:
        current_dir = await _get_current_directory_async()

        # Resolve the target path
        if Path(path).is_absolute():
            target_path = Path(path)
        elif path.startswith(("./", "../")):
            target_path = await asyncio.to_thread((current_dir / path).resolve())
        else:
            # Try as repository name first, then as relative path
            repo_path = await resolve_repository_path(path)
            exists = await asyncio.to_thread(repo_path.exists)
            if exists:
                target_path = repo_path
            else:
                target_path = await asyncio.to_thread((current_dir / path).resolve())

        # Security check
        if not _is_within_workspace(str(target_path)):
            return f"Error: Access to '{target_path}' is outside the allowed workspace"

        # Existence and type checks
        exists = await asyncio.to_thread(target_path.exists)
        if not exists:
            return f"Error: Path '{target_path}' does not exist"

        is_dir = await asyncio.to_thread(target_path.is_dir)
        if not is_dir:
            return f"Error: '{target_path}' is not a directory"

        # Change directory
        await change_dir(target_path)
        return f"Successfully changed to: {await _get_current_directory_async()}"
    # pylint: disable=broad-exception-caught
    except Exception as e:
        return f"Error changing directory: {e}"

async def change_dir(path: Path):
    """Synchronous wrapper to change the current working directory."""
    return await asyncio.to_thread(os.chdir, path)


@tool("navigate_to_repository")
@enforce_workspace_boundary
async def navigate_to_repository(repo_name: str) -> str:
    """Navigate directly to a specific repository in the workspace."""
    try:
        repo_path = await resolve_repository_path(repo_name)

        exists = await asyncio.to_thread(repo_path.exists)
        if not exists:
            return f"Error: Repository '{repo_name}' not found at {repo_path}"

        is_dir = await asyncio.to_thread(repo_path.is_dir)
        if not is_dir:
            return f"Error: '{repo_path}' is not a directory"

        await change_dir(repo_path)

        return f"Successfully navigated to repository: {await _get_current_directory_async()}"
    # pylint: disable=broad-exception-caught
    except Exception as e:
        return f"Error navigating to repository: {e}"

async def resolve_repository_path(repo_name: str) -> Path:
    """Get the full path to a repository by name."""
    base_path = await get_agent_workspace_base_path()
    repository_root = await asyncio.to_thread((base_path / REPOSITORIES_DIR).resolve())

    if repo_name and repo_name.strip():
        return normalize_path(str(repository_root / repo_name))

    return repository_root
