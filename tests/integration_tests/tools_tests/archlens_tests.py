"""Integration tests for the ArchLens tool."""

import os
import pathlib
import shutil
import pytest

from src.agent.tools.archlens import run_archlens


PROJECT_NAME = "archlens-test"
PROJECT_ROOT = pathlib.Path(__file__).parent.parent.parent.parent

@pytest.fixture(autouse=True)
def setup_teardown_archlens_test():
    """Setup and teardown for ArchLens tests."""
    # Setup
    test_archlens_json = pathlib.Path(__file__).parent / "archlens.json"
    root_archlens_json = PROJECT_ROOT / "archlens.json"

    # Copy archlens.json to project root
    shutil.copy(test_archlens_json, root_archlens_json)

    original_cwd = os.getcwd()
    os.chdir(PROJECT_ROOT)

    yield  # Test runs here

    # Teardown
    os.chdir(original_cwd)

    # Remove the copied archlens.json
    if root_archlens_json.exists():
        root_archlens_json.unlink()
    remove_diagrams_dir = PROJECT_ROOT / "tests" / "diagrams"
    if remove_diagrams_dir.exists():
        shutil.rmtree(remove_diagrams_dir)

def test_run_archlens_creates_txt_png_and_json_diagram(
        root_path=PROJECT_ROOT,
        project_name=PROJECT_NAME
    ):
    """Test running ArchLens with overwrite option for PlantUML diagrams."""
    output_png_path = f"{root_path}/tests/diagrams/{project_name}-completeView.png"
    output_txt_path = f"{root_path}/tests/diagrams/{project_name}-completeView.txt"
    output_json_path = f"{root_path}/tests/diagrams/{project_name}-completeView.json"
    output_svg_path = f"{root_path}/tests/diagrams/{project_name}-completeView.svg"


    # Run ArchLens
    result = run_archlens.invoke({"diagrams_dir": f"{root_path}/tests/diagrams/"})

    # Assertions
    assert "Successfully" in result
    assert os.path.exists(output_png_path)
    assert os.path.exists(output_txt_path)
    assert os.path.exists(output_json_path)
    assert os.path.exists(output_svg_path)
