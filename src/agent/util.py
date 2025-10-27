"""src.agent.util - utilities for the software agent."""
from typing import Annotated, Optional, cast

from langchain_core.messages import ToolMessage
from langchain_core.tools import InjectedToolCallId, InjectedToolArg, tool
from langgraph.types import Command

from src.agent.software_agent_state import SoftwareAgentState
from src.agent.tools.navigation.util import get_workspace_root
from src.agent.tools.git.github import (
    git_clone_tool,
    extract_repository_details
)
from src.agent.tools.navigation import (
    change_directory,
    navigate_to_repository,
)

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
    Returns:
        Command: LangGraph command with state updates.
    """
    try:
        # Provide default empty state if this is the first call
        if state is None:
            state = cast(SoftwareAgentState, {
                "diagrams": {}
            })

        # Check if repository already prepared using state with safe defaults
        has_extracted = state.get("has_extracted_repo", False)
        repositories = state.get("repositories", {})

        repo_name = repo_url.split("/")[-1].replace('.git', '')
        if has_extracted and repo_name in repositories:
            return _repository_already_prepared_response(
                repo_name,
                repositories[repo_name],
                tool_call_id
                )

        workspace = str(await get_workspace_root())

        status_extract = None
        steps = _setup_steps(repo_name, repo_url, workspace)
        # Execute all steps in sequence - early return on any error
        for step_name, operation in steps:
            result, error = await _execute_async_step(step_name, operation, tool_call_id)

            if error:
                return error

            # Keep the last result (extract_repository_details)
            if step_name == "Extract repository details":
                status_extract = result

        # Build repository state data (status_extract is guaranteed to be set at this point)
        assert status_extract is not None, "Extract step should have populated status_extract"
        repo_path = f"agent_workspace/repositories/{repo_name}"
        return _create_command_response(
            f"Successfully prepared repository '{repo_name}'",
            tool_call_id,
            has_extracted_repo=True,
            repositories={
                repo_name: {
                    "path": repo_path,
                    "url": repo_url,
                    "extracted_content_path": status_extract.get("output_file_path"),
                    "tree_structure": status_extract.get("tree"),
                    "summary": status_extract.get("summary")
                }
            }
        )
    # pylint: disable=broad-exception-caught
    except Exception as e:
        return _create_command_response(
            f"Error preparing workspace: {str(e)}",
            tool_call_id
        )

def _setup_steps(repo_name: str, repo_url: str, workspace: str):
    """Helper to setup the steps for preparing the workspace."""
    return [
        ("Change directory to workspace", lambda: change_directory.ainvoke({"path": workspace})),
        ("Git clone", lambda: git_clone_tool.ainvoke({"repo_url": repo_url, "dest": repo_name})),
        ("Navigate to repository",
            lambda: navigate_to_repository.ainvoke({"repo_name": repo_name})),
        ("Extract repository details",
            lambda: extract_repository_details.ainvoke({
                "local_repository_path": f"agent_workspace/repositories/{repo_name}"})),
    ]

def _repository_already_prepared_response(
    repo_name: str,
    repo_data: dict,
    tool_call_id: str
) -> Command:
    """Create a response indicating the repository is already prepared."""
    return _create_command_response(
        f"Repository '{repo_name}' already prepared at {repo_data.get('path')}",
        tool_call_id
    )

def _create_command_response(
    content: str,
    tool_call_id: str,
    **state_updates
) -> Command:
    """Helper to create a Command response with consistent structure."""
    return Command(update={
        "messages": [ToolMessage(content=content, tool_call_id=tool_call_id)],
        **state_updates
    })

async def _execute_async_step(step_name: str, operation, tool_call_id: str):
    """Execute an async step and return either the result or an error Command."""
    result = await operation()
    if not result.get("success"):
        error = result.get('error', 'Unknown error')
        error_command = _create_command_response(f"{step_name} failed: {error}", tool_call_id)
        return None, error_command
    return result, None
