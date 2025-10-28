"""Integration tests for UML drawing tool functions. that interact with the UML drawing server."""
import os
from typing import get_args
import tempfile
import pytest
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, ToolCall

from src.agent.tools.drawing.config import (
    ExportFormats,
    SUCCESS_STATUS_CODE
)
from src.agent.tools.drawing.draw_uml import (
    create_uml_diagram,
    export_uml,
    _validate_uml,
    _export_uml,
)
from tests.uml_examples import UML_DIAGRAMS


def create_tool_call(tool_name: str, args: dict, call_id: str = "test_call") -> ToolCall:
    """Helper method to create a tool call from a fake chat model."""
    fake_model = GenericFakeChatModel(messages=iter([
        AIMessage(content="", tool_calls=[
            ToolCall(name=tool_name, args=args, id=call_id)
        ])
    ]))

    response = fake_model.invoke("Test tool call")
    return response.tool_calls[0]


@pytest.mark.parametrize("uml_content, diagram_type", UML_DIAGRAMS)
@pytest.mark.asyncio
async def test_create_uml_saves_file_to_path(uml_content, diagram_type):
    """Test creating a valid UML diagram with different content types."""
    with tempfile.TemporaryDirectory() as temp_dir:
        name = f"Test {diagram_type.replace('_', ' ').title()}"
        save_path = os.path.join(temp_dir, f"test_{diagram_type}.puml")

        # Create tool call using helper
        tool_call = create_tool_call("create_uml_diagram", {
            "name": name,
            "diagram_content": uml_content,
            "path": save_path
        }, "call_create_uml_1")

        result = await create_uml_diagram.ainvoke(tool_call)

        # Check that result is a Command with expected structure
        assert hasattr(result, 'update')
        assert "messages" in result.update
        assert len(result.update["messages"]) == 1
        assert "Successfully created" in result.update["messages"][0].content
        assert "diagrams" in result.update
        assert save_path in result.update["diagrams"]["diagram_name"]["path"]
        assert os.path.exists(save_path)

@pytest.mark.asyncio
async def test_create_invalid_uml():
    """Test creating an invalid UML diagram returns an error message."""
    with tempfile.TemporaryDirectory() as temp_dir:
        name = "Test Diagram"
        uml_text_invalid = """@startuml
                            bob -> hello
                            invalid !
                            @enduml"""
        save_path = os.path.join(temp_dir, "test_invalid.puml")

        # Create tool call using helper
        tool_call = create_tool_call("create_uml_diagram", {
            "name": name,
            "diagram_content": uml_text_invalid,
            "path": save_path
        }, "call_create_invalid_uml")

        result = await create_uml_diagram.ainvoke(tool_call)

        # Check that result is a Command with error message
        assert hasattr(result, 'update')
        assert "messages" in result.update
        assert len(result.update["messages"]) == 1
        assert "Error creating" in result.update["messages"][0].content
        assert not os.path.exists(save_path)  # Should not create file for invalid UML

@pytest.mark.parametrize("uml_content, diagram_type", UML_DIAGRAMS)
@pytest.mark.parametrize("format_type", get_args(ExportFormats))
@pytest.mark.asyncio
async def test_export_uml_to_exportable_formats(uml_content, diagram_type, format_type):
    """Test exporting UML to different formats with various content types."""
    with tempfile.TemporaryDirectory() as temp_dir:
        save_path = os.path.join(temp_dir, f"test_{diagram_type}.puml")
        output_path = os.path.join(temp_dir, f"test_{diagram_type}.{format_type}")

        # Create UML file
        with open(save_path, 'w', encoding='utf-8') as f:
            f.write(uml_content)

        # Export to the specified format
        export_input = {"file_path": save_path,
                        "output_path": output_path,
                        "format_type": format_type}
        export_result = await export_uml.ainvoke(export_input)
        assert export_result == output_path
        assert os.path.exists(output_path)

@pytest.mark.parametrize("uml_content, _", UML_DIAGRAMS)
@pytest.mark.parametrize("format_type", get_args(ExportFormats))
@pytest.mark.asyncio
async def test_export_uml_in_memory(uml_content, _, format_type):
    """Test exporting UML to in-memory content."""

    # Export without output_path (in-memory)
    result = await _export_uml(uml_content, format_type=format_type)

    assert isinstance(result, str)
    assert result == SUCCESS_STATUS_CODE
    # If valid, should not contain Error
    assert "Error" not in result

@pytest.mark.asyncio
async def test_validate_uml_valid():
    """Test validating valid UML."""
    valid_uml = "@startuml\nAlice -> Bob\n@enduml"
    result = await _validate_uml(valid_uml)
    assert result is None

@pytest.mark.asyncio
async def test_validate_uml_invalid_content():
    """Test validating invalid UML."""
    invalid_uml = "@startuml\nAlice Bob Hello\n@enduml"
    result = await _validate_uml(invalid_uml)
    assert isinstance(result, str)
    assert "Error" in result
