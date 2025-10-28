"""Unit tests for GitHub-related functions."""
import tempfile
from pathlib import Path
from unittest.mock import patch, MagicMock
import json

import pytest

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, ToolCall
from src.agent.tools.git.github import git_clone_tool


def create_tool_call(tool_name: str, args: dict, call_id: str = "test_call") -> ToolCall:
    """Helper method to create a tool call from a fake chat model."""
    fake_model = GenericFakeChatModel(messages=iter([
        AIMessage(content="", tool_calls=[
            ToolCall(name=tool_name, args=args, id=call_id)
        ])
    ]))

    response = fake_model.invoke("Test tool call")
    return response.tool_calls[0]


@pytest.mark.parametrize(
    "repo_url, dest, branch",
    [
        ("https://github.com/user/repo.git", "test_repo", "main"),
        ("https://github.com/user/another-repo.git", "another_repo", "master"),
    ]
)
@pytest.mark.asyncio
async def test_git_clone_creates_repository_at_destination_based_on_url(repo_url,
                                                                  dest,
                                                                  branch):
    """Test successful git clone operation."""
    with tempfile.TemporaryDirectory() as temp_dir:
        repo_dir = Path(temp_dir) / "repositories"

        # Create tool call using helper
        tool_call = create_tool_call("git_clone", {
            "repo_url": repo_url,
            "dest": dest
        }, "call_git_clone_1")

        with patch('os.getcwd', return_value=temp_dir), \
             patch('os.makedirs') as mock_makedirs, \
             patch('os.path.exists', return_value=False), \
             patch('git.Repo.clone_from') as mock_clone, \
             patch('src.agent.tools.git.github.AGENT_WORKSPACE_BASE_PATH', repo_dir.parent), \
             patch('src.agent.tools.git.github.REPOSITORIES_DIR', repo_dir.name):

            # Mock the repo object
            mock_repo = MagicMock()
            mock_repo.active_branch.name = branch
            mock_repo.head.is_detached = False
            mock_clone.return_value = mock_repo

            result = await git_clone_tool.ainvoke(tool_call)

            # On success, returns a Command object with state updates
            assert hasattr(result, 'update')
            assert result.update["messages"][0].content.startswith("Successfully cloned")
            assert "repositories" in result.update
            mock_clone.assert_called_once()

            destination = repo_dir / dest
            mock_makedirs.assert_called_with(destination, exist_ok=True)


@pytest.mark.asyncio
async def test_git_clone_destination_exists_no_overwrite():
    """Test git clone when destination exists and overwrite is False."""
    with tempfile.TemporaryDirectory() as temp_dir:
        repo_dir = Path(temp_dir) / "repositories"
        existing_repo_path = repo_dir / "existing_repo"
        existing_repo_path.mkdir(parents=True, exist_ok=True)  # Create the directory

        # Create tool call using helper
        tool_call = create_tool_call("git_clone", {
            "repo_url": "https://github.com/user/repo.git",
            "dest": "existing_repo",
            "overwrite": False
        }, "call_git_clone_2")

        with patch('os.getcwd', return_value=temp_dir), \
             patch('src.agent.tools.git.github.AGENT_WORKSPACE_BASE_PATH', repo_dir.parent), \
             patch('src.agent.tools.git.github.REPOSITORIES_DIR', repo_dir.name):

            result = await git_clone_tool.ainvoke(tool_call)

            assert hasattr(result, 'content')
            error_data = json.loads(result.content)
            assert error_data["success"] is False
            assert "already exists" in error_data["error"]


@pytest.mark.asyncio
async def test_git_clone_destination_exists_with_overwrite():
    """Test git clone when destination exists and overwrite is True."""
    with tempfile.TemporaryDirectory() as temp_dir:
        repo_dir = Path(temp_dir) / "repositories"
        existing_repo_path = repo_dir / "existing_repo"
        existing_repo_path.mkdir(parents=True, exist_ok=True)  # Create the directory

        # Create tool call using helper
        tool_call = create_tool_call("git_clone", {
            "repo_url": "https://github.com/user/repo.git",
            "dest": "existing_repo",
            "overwrite": True
        }, "call_git_clone_3")

        with patch('os.getcwd', return_value=temp_dir), \
             patch('os.makedirs') as mock_makedirs, \
             patch('shutil.rmtree') as mock_rmtree, \
             patch('git.Repo.clone_from') as mock_clone, \
             patch('src.agent.tools.git.github.AGENT_WORKSPACE_BASE_PATH', repo_dir.parent), \
             patch('src.agent.tools.git.github.REPOSITORIES_DIR', repo_dir.name):

            # Mock the repo object
            mock_repo = MagicMock()
            mock_repo.active_branch.name = "main"
            mock_repo.head.is_detached = False
            mock_clone.return_value = mock_repo

            result = await git_clone_tool.ainvoke(tool_call)

            # On success with overwrite, returns a Command object
            assert hasattr(result, 'update')
            assert result.update["messages"][0].content.startswith("Successfully cloned")
            assert "repositories" in result.update
            mock_rmtree.assert_called_once_with(existing_repo_path)
            mock_clone.assert_called_once()
            destination = repo_dir / "existing_repo"
            mock_makedirs.assert_called_with(destination, exist_ok=True)
