"""
    This file defines tools for interacting with ArchLens.
"""
import os
import json
import asyncio
from typing import Dict, Any, List,Annotated
from pydantic import BaseModel
from langchain.tools import tool, InjectedToolArg
from src.agent.tools.config import ARCHLENS_CONFIG_FILE
from src.agent.tools.navigation.config import REPOSITORIES_DIR
from src.agent.tools.drawing.config import (
    DEFAULT_OUTPUT_FORMAT,
    PLANTUML_SERVER_URL,
    VALIDATION_OUTPUT_FORMAT,
    PLANTUML_SERVER_ENV_VAR
)


class ArchLensConfig(BaseModel):
    """Data model for ArchLens configuration."""
    name: str
    rootFolder: str
    views: Dict[str, Dict[str, List[Dict[str, Any]]]]
    saveLocation:str  = "./diagrams/"

@tool('run_archlens')
def run_archlens(diagrams_dir: Annotated[str, InjectedToolArg] = "./diagrams/") -> str:
    """"Run archLens on the current directory (should be in a repository)."""
    current_dir = os.getcwd()
    if not os.path.exists(ARCHLENS_CONFIG_FILE):
        return f"{ARCHLENS_CONFIG_FILE} does not exist in {current_dir}. " \
               "Please make sure you're in a repository directory and run init_archlens first."
    try:
        errors = []
        render_operations = _get_render_operations(diagrams_dir)
        for format_name, output_format, post_process in render_operations:
            if output_format:
                os.environ[PLANTUML_SERVER_ENV_VAR] = f'{PLANTUML_SERVER_URL}/{output_format}/'

            if (exit_code := _run_archlens(format_name)):
                errors.append(f"{format_name} render failed with exit code {exit_code}")
            elif post_process:
                post_process()


        if errors:
            return f"Error: {errors}"
        return f"Successfully ran archLens in {current_dir}"

    except OSError as e:
        return f"Error running archLens: {str(e)}"
    finally:
        os.environ[PLANTUML_SERVER_ENV_VAR] = f'{PLANTUML_SERVER_URL}/{DEFAULT_OUTPUT_FORMAT}/'

def _run_archlens(format_name: str) -> int | None:
    command = "archlens render-json" if format_name == "JSON" else "archlens render"
    exit_code = os.system(command)
    if exit_code != 0:
        return exit_code
    return None

def _get_render_operations(diagrams_dir: str):
    """Get the list of render operations for ArchLens."""
    return [
        ("TXT", VALIDATION_OUTPUT_FORMAT, lambda: _rename_files_in_folder(diagrams_dir,
            new_suffix='.txt')),
        ("SVG", 'svg', lambda: _rename_files_in_folder(diagrams_dir, new_suffix='.svg')),
        ("JSON", None, None), # JSON doesn't need env var or renaming
        ("PNG", DEFAULT_OUTPUT_FORMAT, None), # PNG doesn't need renaming
    ]

def _rename_files_in_folder(
        diagrams_dir: str = "./diagrams/",
        old_suffix: str = '.png',
        new_suffix: str = '.txt',
    ) -> None:
    """Rename files in folder by replacing old_suffix with new_suffix."""
    if os.path.exists(diagrams_dir):
        for filename in os.listdir(diagrams_dir):
            if filename.endswith(old_suffix):
                old_path = os.path.join(diagrams_dir, filename)
                new_filename = filename.replace(old_suffix, new_suffix)
                new_path = os.path.join(diagrams_dir, new_filename)
                os.rename(old_path, new_path)

@tool('init_archlens')
def init_archlens() -> str:
    """"Initialize archLens in the current directory (should be in a repository)."""
    current_dir = os.getcwd()
    # Check if we're in what looks like a repository directory
    if not (REPOSITORIES_DIR in current_dir or os.path.exists(".git")):
        return f"Current directory ({current_dir}) doesn't appear to be a repository. \
              Please navigate to a repository first."
    if os.path.exists(ARCHLENS_CONFIG_FILE):
        return f"{ARCHLENS_CONFIG_FILE} already exists in {current_dir}, skipping initialization."
    try:
        exit_code = os.system("archlens init")
        if exit_code == 0:
            return f"Successfully initialized archLens in {current_dir}"
        return f"archLens init failed with exit code {exit_code}"
    except OSError as e:
        return f"Error initializing archLens: {str(e)}"

@tool('read_archlens_config_file')
async def read_archlens_config_file() -> ArchLensConfig | str:
    """"Reads the content of the archlens.json file."""
    exists = await asyncio.to_thread(os.path.exists, ARCHLENS_CONFIG_FILE)
    if not exists:
        return f"{ARCHLENS_CONFIG_FILE} does not exist. Please run init_archlens first."

    try:
        content = await asyncio.to_thread(read_file_sync, ARCHLENS_CONFIG_FILE)
        data = json.loads(content)
        return ArchLensConfig(**data)
    except json.JSONDecodeError as e:
        return f"Error parsing {ARCHLENS_CONFIG_FILE}: Invalid JSON format - {str(e)}"
    except OSError as e:
        return f"Error reading {ARCHLENS_CONFIG_FILE}: {str(e)}"

def read_file_sync(file_path: str) -> str:
    """Sync helper for reading files."""
    with open(file_path, 'r', encoding="UTF-8") as file:
        return file.read()

@tool('write_archLens_config_file')
async def write_archlens_config_file(arch: ArchLensConfig) -> str:
    """"Writes content to the archlens.json file."""
    try:
        content = json.dumps(arch.__dict__, indent=2)
        await asyncio.to_thread(write_file_sync, ARCHLENS_CONFIG_FILE, content)
        return "Successfully wrote to config file"
    except (OSError, json.JSONDecodeError) as e:
        return f"Error writing to {ARCHLENS_CONFIG_FILE}: {str(e)}"

def write_file_sync(file_path: str, content: str) -> None:
    """Sync helper for writing files."""
    with open(file_path, 'w', encoding="UTF-8") as file:
        file.write(content)

@tool('create_ArchLensConfig_Object')
def create_archlens_config_object(package_name:str, path: str, depth: int) -> ArchLensConfig:
    """"Creates an ArchLensConfig object, which is used when writing to the archlens.json file.
    This is the structure of the ArchLensConfig object:
    views_json = {"top-level-view-depth-1": {
        "packages": [
            {
                "path": "*",
                "depth": 1
            }
        ]
    },
    "top-level-view-depth-2": {
        "packages": [
            {
                "path": "*",
                "depth": 2
            }
        ]
    }}
    """

    views_json = {package_name: {
        "packages": [
            {
                "path": path,
                "depth": depth
            }
        ]
    }
    }

    archlens_object = ArchLensConfig(name='testing', rootFolder='zeeguu', views=views_json)
    return archlens_object

##
@tool('add_view_to_ArchLensConfig_Object')
def add_view_to_archlens_config_object(archlens_object: ArchLensConfig,
                                       package_name:str,
                                       path:str, depth: int) -> ArchLensConfig:
    """Adds a view to an existing ArchLensConfig object.
                    args:
                            archlensObject: The existing ArchLensConfig object.
                            name: The name of the view to add.
    """
    archlens_object.views[package_name] = {
            "packages": [
                {
                    "path": path,
                    "depth": depth
                }
            ]
        }
    return archlens_object
