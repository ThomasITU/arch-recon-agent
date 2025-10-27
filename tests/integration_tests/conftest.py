"""Shared fixtures for integration tests."""
import os
import subprocess
import time
import requests
import pytest
from dotenv import load_dotenv
from src.agent.tools.drawing.config import PLANTUML_SERVER_URL

PLANTUML_INTEGRATION_TESTS_KEY = "PLANTUML_INTEGRATION_TESTS"
@pytest.fixture(scope="session", autouse=True)
def ensure_plantuml_server():
    """Ensure PlantUML server is running before tests."""
    server_url = PLANTUML_SERVER_URL
    load_dotenv()
    skip = os.getenv(PLANTUML_INTEGRATION_TESTS_KEY)
    if skip is None or skip.lower() != 'true':
        pytest.skip("PlantUML tests skipped")

    def is_server_running():
        try:
            response = requests.get(f"{server_url}/", timeout=5)
            return response.status_code == 200
        # pylint: disable=broad-exception-caught
        except Exception as _:
            return False

    # Check if server is already running
    if is_server_running():
        return

    # Try to start the server using Docker
    try:
        # Check if container exists but is stopped
        result = subprocess.run(
            ["docker", "ps", "-a", "--filter", "name=plantumlserver", "--format", "{{.Names}}"],
            capture_output=True, text=True, timeout=10, check=True)

        if "plantumlserver" in result.stdout:
            # Container exists, try to start it
            print("Starting existing PlantUML container...")
            subprocess.run(
                ["docker", "start", "plantumlserver"],
                check=True, timeout=30
            )
        else:
            # Container doesn't exist, create and run it
            print("Creating and starting new PlantUML container...")
            subprocess.run([
                "docker", "run", "-d", "-p", "8080:8080",
                "--name", "plantumlserver", "plantuml/plantuml-server:jetty"
            ], check=True, timeout=60)

        # Wait for server to be ready
        for _ in range(30):
            if is_server_running():
                return
            time.sleep(1)
        pytest.fail("PlantUML server failed to start within 30 seconds")

    except subprocess.CalledProcessError as e:
        pytest.fail(f"Failed to start PlantUML server: {e}")
    except FileNotFoundError:
        pytest.fail("Docker not found. Please install Docker and run: " \
        "docker run -d -p 8080:8080 --name plantumlserver plantuml/plantuml-server:jetty")
