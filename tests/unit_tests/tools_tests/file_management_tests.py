"""Unit tests for file management tool."""
import os
import tempfile
import pytest
from src.agent.tools.navigation.file_management import write_file_async
from tests.uml_examples import UML_DIAGRAMS


@pytest.mark.parametrize("uml_content, diagram_type", UML_DIAGRAMS)
@pytest.mark.asyncio
async def test_write_file_async(uml_content, diagram_type):
    """Test saving UML content to a file."""
    with tempfile.TemporaryDirectory() as temp_dir:
        save_path = os.path.join(temp_dir, f"test_{diagram_type}.puml")

        result = await write_file_async(save_path, uml_content)

        assert result is None
        assert os.path.exists(save_path)

        # Check content
        with open(save_path, 'r', encoding='utf-8') as f:
            assert f.read() == uml_content

@pytest.mark.asyncio
async def test_write_file_async_no_overwrite():
    """Test saving UML without overwriting existing file."""
    with tempfile.TemporaryDirectory() as temp_dir:
        file_path = os.path.join(temp_dir, "test_no_overwrite.puml")

        # Create initial file
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write("initial content")

        # Try to save without overwrite
        result = await write_file_async(content="new content",
                            file_path=file_path,
                            overwrite=False)
        assert result is not None
        assert "already exists" in result
        assert os.path.exists(file_path)

        # Check content unchanged
        with open(file_path, 'r', encoding='utf-8') as f:
            assert f.read() == "initial content"
