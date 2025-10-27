"""File management tools for the agent."""
import os
from asyncio import to_thread
from pathlib import Path
from langchain.tools import tool
from src.agent.tools.navigation.config import AGENT_WORKSPACE_BASE_PATH, ENCODING
from src.agent.tools.navigation.guardrails import enforce_workspace_boundary


async def make_directory(dirname: str, path: Path | None = None) -> dict[str, str]:
    """
    Core implementation for creating a directory.

    Args:
        dirname: Name of directory to create
        path: Base path to create directory in (defaults to workspace base path)

    Returns:
        Dictionary with status, path, and message
    """
    if path is None:

        if AGENT_WORKSPACE_BASE_PATH is None:
            raise RuntimeError("Workspace base path not initialized. Call an async function first.")
        path = AGENT_WORKSPACE_BASE_PATH

    assert path is not None  # Type narrowing for mypy/pylance
    target_dir = path / dirname
    # Check if directory already exists
    exists = await to_thread(target_dir.exists)
    if exists:
        is_dir = await to_thread(target_dir.is_dir)
        if is_dir:
            return {
                "status": "exists",
                "path": str(target_dir),
                "message": f"Directory already exists at {target_dir}"
            }

    # Create the directory
    await to_thread(target_dir.mkdir, parents=True, exist_ok=True)
    return {
        "status": "created",
        "path": str(target_dir),
        "message": f"Successfully created directory at {target_dir}"
    }

@tool("read_file")
@enforce_workspace_boundary
async def read_file_tool(file_path: str) -> str:
    """Read the contents of a file."""
    try:
        return await read_file_async(file_path)
    # pylint: disable=broad-exception-caught
    except Exception as e:
        return f"Error reading file {file_path}: {e}"

async def read_file_async(file_path: str) -> str:
    """Asynchronous wrapper for reading file content."""
    return await to_thread(read_file_sync, file_path)

def read_file_sync(file_path: str) -> str:
    """Helper function to read file content."""
    with open(file_path, "r", encoding=ENCODING) as file:
        return file.read()

async def write_file_async(
        file_path: str,
        content: str | bytes,
        mode: str = "w",
        encoding: str | None = ENCODING,
        overwrite: bool = False
) -> str | None:
    """Asynchronous wrapper for writing file content."""
    exists = await to_thread(os.path.exists, file_path)
    if not overwrite and exists:
        return f"Error: File {file_path} already exists."

    await to_thread(write_file_sync, file_path, content, mode, encoding)

def write_file_sync(file_path: str,
               content: str | bytes,
               mode: str = "w",
               encoding: str | None = ENCODING
):
    """Helper function to write file content."""
    with open(file_path, mode, encoding=encoding) as file:
        file.write(content)
