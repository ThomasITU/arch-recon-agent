"""
This module provides tools for drawing UML diagrams.
"""
from asyncio import to_thread
from typing import Optional, get_args, Annotated

from langgraph.types import Command
from langchain.tools import tool
from langchain_core.messages import ToolMessage
from langchain_core.tools import InjectedToolCallId
import requests
from src.agent.tools.drawing.config import (
    PLANTUML_SERVER_URL,
    DEFAULT_OUTPUT_FORMAT,
    VALIDATION_OUTPUT_FORMAT,
    SUCCESS_STATUS_CODE,
    ExportFormats
)
from src.agent.tools.drawing.util import encode
from src.agent.tools.navigation.file_management import write_file_async, read_file_async

@tool
async def create_uml_diagram(
    name: str,
    diagram_content: str,
    path: str,
    tool_call_id: Annotated[str, InjectedToolCallId]
):
    """Draws a UML diagram and saves it to the specified path.

    Args:
        name: The name/title of the UML diagram
        diagram_content: The PlantUML diagram content/description
        path: The file path where to save the diagram

    Returns:
        A dict with success (bool), path (str), and error message if applicable.
    """
    # Ensure the diagram content has proper UML tags
    full_content = _ensure_uml_tags(diagram_content, name)
    if (err_msg := await _validate_uml(full_content)):
        return _create_error_command(f"Error creating UML diagram {name}: {err_msg}", tool_call_id)
    if (save_err := await write_file_async(path, full_content)):
        return _create_error_command(f"Error saving UML diagram {name}: {save_err}", tool_call_id)
    return Command(update={
        "messages": [ToolMessage(
            content=f"Successfully created UML diagram {name} at {path}",
            tool_call_id=tool_call_id
        )],
        "diagrams": {
            "diagram_name": {
                "path": path,
                "content": diagram_content,
            }
        }
    })

def _create_error_command(error_message: str, tool_call_id: str) -> Command:
    """Creates a Command object with an error ToolMessage."""
    return Command(update={
        "messages": [ToolMessage(
            content=error_message,
            tool_call_id=tool_call_id
        )]
    })


def _ensure_uml_tags(diagram_content: str, name: str) -> str:
    """Ensures the UML diagram content has proper start and end tags."""
    if not diagram_content.startswith("@startuml"):
        diagram_content = f"@startuml {name}\n{diagram_content}"
    if not diagram_content.endswith("@enduml"):
        diagram_content = f"{diagram_content}\n@enduml"
    return diagram_content

@tool
async def load_uml(file_path: str) -> str:
    """Loads a UML diagram from a file.

    Args:
        file_path: Path to the UML file to load

    Returns:
        The content of the UML diagram
    """
    return await read_file_async(file_path)


async def _validate_uml(
        uml_diagram: str,
        format_type: ExportFormats = VALIDATION_OUTPUT_FORMAT
    ) -> str | None:
    """Validates the UML diagram syntax using the specified format.

    Returns:
        Error message if validation fails, None if valid
    """
    if not (uml_diagram.startswith("@startuml") and uml_diagram.endswith("@enduml")):
        return "Error: UML diagram must start with '@startuml' and end with '@enduml'."

    response = await _export_uml(uml_diagram, None, format_type)
    if response == SUCCESS_STATUS_CODE:
        return None
    return response

@tool(description=""" \
    Exports the UML diagram to the specified format using PlantUML server.

    Args:
        file_path: Path to the UML diagram file
        format_type: Export format ({ExportFormats})
        output_path: Optional path where to save the exported diagram. If None, returns the raw content.

    Returns:
        The path where the exported diagram was saved, or the raw content/error message if output_path is None
    """)
async def export_uml(
    file_path: str,
    output_path: str,
    format_type: ExportFormats = DEFAULT_OUTPUT_FORMAT
) -> str:
    """Exports the UML diagram to the specified format using PlantUML server."""
    return await _export_uml(
        await read_file_async(file_path),
        output_path,
        format_type
    )

async def _export_uml(
    uml_diagram: str,
    output_path: Optional[str] = None,
    format_type: ExportFormats = DEFAULT_OUTPUT_FORMAT,
    server_url: str = PLANTUML_SERVER_URL
) -> str :
    """Exports the UML diagram to the specified format using PlantUML server asynchronously."""
    uml_content_encoded = encode(uml_diagram)
    url = f"{server_url}/{format_type}/{uml_content_encoded}"
    try:
        response = await to_thread(requests.get, url, timeout=20)

        # Check if the response is valid
        if response.status_code == 200:
            if output_path is None:
                return SUCCESS_STATUS_CODE
            # Write binary content asynchronously
            if (save_err := await write_file_async(output_path, response.content, 'wb', None)):
                return save_err
            return output_path

        # an error occurred
        if format_type == VALIDATION_OUTPUT_FORMAT:
            error_msg = response.text
            return error_msg
        return f"Error {response.status_code}: \
        occured when trying to export the UML diagram as {format_type}, \
        try a another format {get_args(ExportFormats)}"
    # pylint: disable=broad-exception-caught
    except Exception as e:
        error_msg = f"Requests failed with error: {e}"
        return error_msg
