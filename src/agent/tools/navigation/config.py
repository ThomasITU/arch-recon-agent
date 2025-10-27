"""Constants and configurations for the agent tools."""
from pathlib import Path
from typing import Optional
from .util import get_workspace_root

ENCODING = "utf-8"

REPOSITORIES_DIR = "repositories"
TEMP_DIR = f"temp/{REPOSITORIES_DIR}"
LOGS_DIR = "logs"

REQUIRED_DIRS = [
    REPOSITORIES_DIR,
    TEMP_DIR,
    LOGS_DIR
]

# Lazy-loaded workspace path to avoid blocking at import time
AGENT_WORKSPACE_BASE_PATH: Optional[Path] = None

async def get_agent_workspace_base_path() -> Path:
    """Get the agent workspace base path, loading it lazily if needed."""
    # pylint: disable=global-statement
    global AGENT_WORKSPACE_BASE_PATH
    if AGENT_WORKSPACE_BASE_PATH is None:
        AGENT_WORKSPACE_BASE_PATH = await get_workspace_root()
    return AGENT_WORKSPACE_BASE_PATH
