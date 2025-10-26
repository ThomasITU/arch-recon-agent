"""
    This file defines tools for interacting with ArchLens.
"""
import os
import json
from typing import Dict, Any, List
from pydantic import BaseModel
from langchain.tools import tool
from src.agent.tools.navigation.config import REPOSITORIES_DIR
from src.agent.tools.drawing.config import (
    DEFAULT_OUTPUT_FORMAT,
    PLANT_UML_SERVER_URL,
    VALIDATION_OUTPUT_FORMAT
)

ARCHLENS_CONFIG_FILE = "archlens.json"
class ArchLensConfig(BaseModel):
    """Data model for ArchLens configuration."""
    name: str
    rootFolder: str
    views: Dict[str, Dict[str, List[Dict[str, Any]]]]
    saveLocation:str  = "./diagrams/"


PLANT_UML_SERVER_ENV_VAR = 'PLANTUML_SERVER_URL'
@tool('run_archlens')
def run_archlens() -> str:
    """"Run archLens on the current directory (should be in a repository)."""
    current_dir = os.getcwd()
    if not os.path.exists(ARCHLENS_CONFIG_FILE):
        return f"{ARCHLENS_CONFIG_FILE} does not exist in {current_dir}.\
            Please make sure you're in a repository directory and run init_archlens first."
    try:
        error_msg = "Error:"
        exit_code_png = os.system("archlens render")
        if exit_code_png != 0:
            error_msg += f" PNG render failed with exit code {exit_code_png}. "
        _backup_png_files()

        os.environ[PLANT_UML_SERVER_ENV_VAR] = f'{PLANT_UML_SERVER_URL}/{VALIDATION_OUTPUT_FORMAT}/'
        exit_code_txt = os.system("archlens render")
        if exit_code_txt != 0:
            error_msg += f" TXT render failed with exit code {exit_code_txt}."

        _revert_png_files()
        exit_code_json = os.system("archlens render-json")
        if exit_code_json != 0:
            error_msg += f" JSON render failed with exit code {exit_code_json}."

        # Revert PNG files after all renders

        if exit_code_png == 0 and exit_code_txt == 0 and exit_code_json == 0:
            return f"Successfully ran archLens in {current_dir}"
        return error_msg
    except OSError as e:
        return f"Error running archLens: {str(e)}"
    finally:
        os.environ[PLANT_UML_SERVER_ENV_VAR] = f"{PLANT_UML_SERVER_URL}/{DEFAULT_OUTPUT_FORMAT}/"

def _backup_png_files(diagrams_dir: str = "./diagrams/") -> None:
    """Backup PNG files by renaming them with '_backup' suffix."""
    _rename_files_in_diagrams('.png', '_backup.png', diagrams_dir)

def _revert_png_files(diagrams_dir: str = "./diagrams/") -> None:
    """Rename txt files and Revert backed up PNG files by removing '_backup' suffix."""
    _rename_files_in_diagrams('.png', '.txt', diagrams_dir)
    _rename_files_in_diagrams('_backup.png', '.png', diagrams_dir)

def _rename_files_in_diagrams(
        old_suffix: str,
        new_suffix: str,
        diagrams_dir: str = "./diagrams/"
    ) -> None:
    """Rename files in diagrams directory by replacing old_suffix with new_suffix."""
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
def read_archlens_config_file() -> ArchLensConfig | str:
    """"Reads the content of the archlens.json file."""

    if not os.path.exists(ARCHLENS_CONFIG_FILE):
        return f"{ARCHLENS_CONFIG_FILE} does not exist. Please run init_archlens first."
    with open(ARCHLENS_CONFIG_FILE, 'r', encoding="UTF-8") as file:
        data = json.load(file)
    #print(json.dumps(data, indent=4))
    arch = ArchLensConfig(**data)
    return arch

@tool('write_archLens_config_file')
def write_archlens_config_file(arch: ArchLensConfig) -> str:
    """"Writes content to the archlens.json file.
            args:
    """
    with open(ARCHLENS_CONFIG_FILE, 'w', encoding="UTF-8") as file:
        json.dump(arch.__dict__, file)
    return "Wrote to config file"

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
