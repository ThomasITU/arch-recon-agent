"""src.agent.util - utilities for the software agent."""
from pathlib import Path
from typing import Annotated, Optional, cast

from git.exc import NoSuchPathError, InvalidGitRepositoryError, GitCommandError
from langchain_core.messages import ToolMessage
from langchain_core.tools import InjectedToolCallId, InjectedToolArg, tool
from langgraph.types import Command

from src.agent.software_agent_state import SoftwareAgentState
from src.agent.tools.navigation.config import AGENT_WORKSPACE_BASE_PATH, REPOSITORIES_DIR
from src.agent.tools.navigation.navigation import change_dir
from src.agent.tools.git.github import git_clone, extract_repo_details


@tool("prepare_workspace")
async def prepare_workspace(
    repo_url: str,
    tool_call_id: Annotated[str, InjectedToolCallId],
    state: Annotated[Optional[SoftwareAgentState], InjectedToolArg] = None,
):
    """
    Prepare the local workspace for working with a git repository.

    This tool clones a repository, navigates to it, extracts repository details,
    and updates the state to indicate the repository has been prepared.

    Args:
        repo_url: URL of the git repository to clone.
        tool_call_id: Injected tool call ID for tracking.
        state: Optional current agent state.

    Returns:
        Command: LangGraph command with state updates.
    """
    try:
        # Provide default empty state if this is the first call
        if state is None:
            state = cast(SoftwareAgentState, {
                "diagrams": {}
            })

        # Extract repository name from URL in a robust way
        repo_name = _extract_repo_name_from_url(repo_url)

        # Check if repository already prepared
        if early_return := _check_repo_already_prepared(state, repo_name, tool_call_id):
            return early_return

        # Step 1: Navigate to workspace
        workspace_path = AGENT_WORKSPACE_BASE_PATH
        await change_dir(workspace_path)

        # Step 2: Clone the repository using git_clone implementation
        clone_result = await git_clone(
            repo_url=repo_url,
            dest=repo_name
        )

        if not clone_result["success"]:
            # Check if it's an "already exists" error (not a real failure)
            if(clone_result := _repo_already_exists(
                clone_result, repo_url, repo_name, workspace_path)):
                pass
            else:
                return Command(update={
                    "messages": [ToolMessage(
                        content=f"Failed to clone repository: {clone_result.get('error')}",
                        tool_call_id=tool_call_id
                    )]
                })

        # Step 3: Navigate to the repository
        repo_path = Path(clone_result["dest"])
        change_dir(repo_path)

        # Step 4: Extract repository details using extract_repo_details implementation
        extract_result = await extract_repo_details(
            local_repository_path=str(repo_path)
        )

        if not extract_result["success"]:
            return Command(update={
                "messages": [ToolMessage(
                    content=f"Failed to extract repository details: {extract_result.get('error')}",
                    tool_call_id=tool_call_id
                )]
            })

        # Build repository state data
        repo_path_str = f"{REPOSITORIES_DIR}/{repo_name}"

        return Command(update={
            "messages": [ToolMessage(
                content=f"Successfully prepared repository '{repo_name}'",
                tool_call_id=tool_call_id
            )],
            "has_extracted_repo": True,
            "iteration_count": 0,  # Initialize iteration counter
            "repositories": {
                repo_name: {
                    "path": repo_path_str,
                    "url": repo_url,
                    "extracted_content_path": extract_result["output_file_path"],
                    "tree_structure": extract_result["tree"],
                    "summary": extract_result["summary"]
                }
            }
        })
    except (GitCommandError, NoSuchPathError, InvalidGitRepositoryError) as e:
        return Command(update={
            "messages": [ToolMessage(
                content=f"Git error preparing workspace: {str(e)}",
                tool_call_id=tool_call_id
            )]
        })
    # pylint: disable=broad-exception-caught
    except Exception as e:
        return Command(update={
            "messages": [ToolMessage(
                content=f"Error preparing workspace: {str(e)}",
                tool_call_id=tool_call_id
            )]
        })

def _check_repo_already_prepared(
    state: SoftwareAgentState,
    repo_name: str,
    tool_call_id: str
) -> Optional[Command]:
    """Check if repository is already prepared in the state."""
    has_extracted = state.get("has_extracted_repo", False)
    repositories = state.get("repositories", {})

    if has_extracted and repo_name in repositories:
        return Command(update={
            "messages": [ToolMessage(
                content=f"Repository '{repo_name}' already prepared at \
                    {repositories[repo_name].get('path')}",
                tool_call_id=tool_call_id
            )]
        })
    return None

def _repo_already_exists(clone_result: dict, repo_url: str, repo_name: str, workspace_path: Path):
    """Check if the repository already exists in the workspace."""
    if "already exists" in clone_result.get("error", ""):
        full_dest = workspace_path / REPOSITORIES_DIR / repo_name
        clone_result = {
            "success": True,
            "dest": str(full_dest),
            "path": str(full_dest),
            "url": repo_url,
        }
    return clone_result

def _extract_repo_name_from_url(repo_url: str) -> str:
    """Extract repository name from a git URL."""
    if not repo_url or not isinstance(repo_url, str):
        raise ValueError("Invalid repository URL: URL must be a non-empty string")
    # Remove trailing slashes

    if not repo_url:
        raise ValueError("Invalid repository URL: URL cannot be empty")
    repo_name = repo_url.strip()
    repo_name = repo_name.rstrip('/')

    if '/' in repo_name:
        repo_name = repo_name.split('/')[-1]

    # Remove .git extension if present
    if repo_name.endswith('.git'):
        repo_name = repo_name[:-4]

    # Basic validation
    if not repo_name:
        raise ValueError("Invalid repository URL: Could not extract repository name")

    return repo_name
