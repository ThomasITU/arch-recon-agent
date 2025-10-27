"""Constants and configurations for the agent tools."""
from pathlib import Path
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

# Initialize workspace path at import time
# This will fail fast if AGENT_WORKSPACE_BASE_PATH is not set
try:
    AGENT_WORKSPACE_BASE_PATH: Path = get_workspace_root()
except ValueError as e:
    # Re-raise with more context
    raise ValueError(
        f"Failed to initialize workspace path: {e}\n"
        "Make sure AGENT_WORKSPACE_BASE_PATH is set in your .env file or environment."
    ) from e

async def get_agent_workspace_base_path() -> Path:
    """Get the agent workspace base path."""
    return AGENT_WORKSPACE_BASE_PATH
