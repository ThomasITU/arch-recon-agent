"""Unit tests for the main agent and async checkpoint functionality."""
import tempfile
from pathlib import Path

import pytest

from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from src.agent.agent import agent


class TestAsyncCheckpoint:
    """Test async checkpoint functionality."""

    @pytest.mark.asyncio
    async def test_async_sqlite_saver_creation(self):
        """Test that AsyncSqliteSaver can be created from connection string."""
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "test_checkpoints.db"
            conn_string = str(db_path)

            # Create the saver using async context manager
            async with AsyncSqliteSaver.from_conn_string(conn_string) as saver:
                # Verify it's created
                assert saver is not None
                assert hasattr(saver, 'aput')
                assert hasattr(saver, 'aget')

            # Verify database file is created
            assert db_path.exists()

    @pytest.mark.asyncio
    async def test_agent_has_checkpointer(self):
        """Test that the agent has a checkpointer configured."""
        # The agent should have a checkpointer attribute
        assert hasattr(agent, 'checkpointer')
        assert agent.checkpointer is not None

    @pytest.mark.asyncio
    async def test_basic_checkpoint_operations(self):
        """Test basic checkpoint save and load operations."""
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "test_basic.db"
            conn_string = str(db_path)

            async with AsyncSqliteSaver.from_conn_string(conn_string) as saver:
                # Test data
                config = {"configurable": {"thread_id": "test_thread", "checkpoint_ns": ""}}
                checkpoint = {
                    "id": "test_checkpoint_id",
                    "messages": ["test message"],
                    "has_extracted_repo": False,
                    "repositories": {}
                }
                metadata = {}
                new_versions = {}

                # Save checkpoint
                await saver.aput(config, checkpoint, metadata, new_versions)

                # Load checkpoint
                loaded = await saver.aget(config)

                # Verify
                assert loaded is not None
                assert loaded["messages"] == checkpoint["messages"]
                assert loaded["has_extracted_repo"] == checkpoint["has_extracted_repo"]
                assert loaded["repositories"] == checkpoint["repositories"]

    @pytest.mark.asyncio
    async def test_checkpoint_multiple_threads(self):
        """Test checkpointing with multiple thread IDs."""
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "test_multi.db"
            conn_string = str(db_path)

            async with AsyncSqliteSaver.from_conn_string(conn_string) as saver:
                # Test data for multiple threads
                test_data = [
                    {
                        "config": {"configurable": {
                            "thread_id": f"thread_{i}",
                            "checkpoint_ns": ""}},
                        "checkpoint": {
                            "id": f"checkpoint_{i}",
                            "messages": [f"message {i}"],
                            "has_extracted_repo": i % 2 == 0,
                            "repositories": {f"repo_{i}": {"path": f"/path/{i}"}}
                        }
                    }
                    for i in range(3)
                ]

                # Save all checkpoints
                for data in test_data:
                    await saver.aput(data["config"], data["checkpoint"], {}, {})

                # Load and verify all checkpoints
                for data in test_data:
                    loaded = await saver.aget(data["config"])
                    assert loaded is not None
                    assert loaded["messages"] == data["checkpoint"]["messages"]
                    expected_repo = data["checkpoint"]["has_extracted_repo"]
                    assert loaded["has_extracted_repo"] == expected_repo
                    assert loaded["repositories"] == data["checkpoint"]["repositories"]

    @pytest.mark.asyncio
    async def test_checkpoint_nonexistent_thread(self):
        """Test loading checkpoint for nonexistent thread returns None."""
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "test_nonexistent.db"
            conn_string = str(db_path)

            async with AsyncSqliteSaver.from_conn_string(conn_string) as saver:
                config = {"configurable": {"thread_id": "nonexistent_thread", "checkpoint_ns": ""}}

                # Try to load nonexistent checkpoint
                loaded = await saver.aget(config)

                # Should return None for nonexistent thread
                assert loaded is None
