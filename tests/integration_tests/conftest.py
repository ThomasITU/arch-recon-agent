"""Shared fixtures for integration tests."""
import os
import requests
import pytest
from dotenv import load_dotenv
from src.agent.tools.drawing.config import PLANTUML_SERVER_URL

PLANTUML_INTEGRATION_TESTS_KEY = "PLANTUML_INTEGRATION_TESTS"
@pytest.fixture(scope="session", autouse=True)
def ensure_plantuml_server():
    """Ensure PlantUML server is running before tests."""
    load_dotenv()
    skip = os.getenv(PLANTUML_INTEGRATION_TESTS_KEY)
    if skip is None or skip.lower() != 'true':
        pytest.skip("PlantUML integration tests disabled (set PLANTUML_INTEGRATION_TESTS=true)")

    server_url = PLANTUML_SERVER_URL

    def is_server_running():
        try:
            response = requests.get(f"{server_url}/", timeout=5)
            return response.status_code == 200
        # pylint: disable=broad-exception-caught
        except Exception as _:
            return False

    # Check if server is already running
    if not is_server_running():
        pytest.skip(f"PlantUML server not running at {server_url}. Start it with docker.")
