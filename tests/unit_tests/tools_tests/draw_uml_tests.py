"""Unit tests for UML drawing tool functions."""
import os
import tempfile
import pytest
from src.agent.tools.drawing.draw_uml import (
    load_uml,
    _validate_uml,
)


@pytest.mark.asyncio
async def test_load_uml():
    """Test loading UML content from a file."""
    with tempfile.TemporaryDirectory() as temp_dir:
        uml_content = "@startuml\nAlice -> Bob\n@enduml"
        file_path = os.path.join(temp_dir, "test_load.puml")

        # Create file
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(uml_content)

        result = await load_uml.ainvoke({"file_path": file_path})
        assert result == uml_content

@pytest.mark.asyncio
async def test_validate_uml_missing_tags():
    """Test validating UML without proper tags."""
    no_tags_uml = "Alice -> Bob"
    result = await _validate_uml(no_tags_uml)
    assert isinstance(result, str)
    assert "must start with" in result
