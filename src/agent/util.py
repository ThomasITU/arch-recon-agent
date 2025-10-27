"""src.agent.util - utilities for the software agent."""
from typing import Annotated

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
    state: Annotated[SoftwareAgentState, InjectedToolArg],
    repo_url: str,
    tool_call_id: Annotated[str, InjectedToolCallId]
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
        if state["has_extracted_repo"]:
            return Command(update={
                    "messages": [ToolMessage(
                        content="Repository already prepared.",
                        tool_call_id=tool_call_id)],
                }
            )
        workspace = str(get_workspace_root())

        print(f"workspace type: {type(workspace)}, value: {workspace}")
        repo_name = repo_url.split("/")[-1]

        change_directory.invoke({"path": workspace})
        git_clone_tool.invoke({"repo_url": repo_url, "dest": repo_name})
        navigate_to_repository.invoke({"repo_name": repo_name})
        await extract_repository_details.ainvoke(
            {"local_repository_path": f"agent_workspace/repositories/{repo_name}"})

        return Command(update={
                    "messages": [ToolMessage(
                        content="Successfully cloned and extracted repo",
                        tool_call_id=tool_call_id)],
                    "has_extracted_repo": True
                }
            )
    # pylint: disable=broad-exception-caught
    except Exception as e:
        return Command(update={
                    "messages": [ToolMessage(
                        content=f"Error preparing workspace: {str(e)}", tool_call_id=tool_call_id)],
                }
            )
