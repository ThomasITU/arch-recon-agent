"""Unit tests for path normalization."""
import os
from src.agent.tools.navigation.util import normalize_path


class TestNormalizePath:
    """Test the normalize_path function."""

    def test_no_overlap_simple_join(self):
        """Test that paths without overlap are joined normally."""
        cwd = "/home/user/workspace"
        local_path = "my-repo"

        result = normalize_path(local_path, cwd)

        # Result should end with the joined path components
        # Use os.path operations for cross-platform compatibility
        result_str = str(result)
        expected_suffix = os.path.join("workspace", "my-repo")

        # Check that the result ends with workspace/my-repo (using OS-appropriate separator)
        assert result_str.endswith(expected_suffix)
        assert "my-repo" in result_str

    def test_overlap_avoids_duplication(self):
        """Test that overlapping path segments are not duplicated."""
        cwd = "/home/user/workspace/repositories"
        local_path = "repositories/my-repo"

        result = normalize_path(local_path, cwd)

        # Should detect 'repositories' overlap and avoid duplication
        result_str = str(result)
        expected_suffix = os.path.join("repositories", "my-repo")

        assert result_str.endswith(expected_suffix)
        # Ensure no duplication of 'repositories'
        assert result_str.count("repositories") == 1

    def test_absolute_path_returned_as_is(self):
        """Test that absolute paths are returned unchanged."""
        cwd = "/home/user/workspace"

        # Create a truly absolute path that Path.is_absolute() will recognize
        if os.name == 'nt':  # Windows - use drive letter
            local_path = "C:\\absolute\\path\\to\\repo"
        else:  # Unix-like systems
            local_path = "/absolute/path/to/repo"

        result = normalize_path(local_path, cwd)

        # Absolute paths should be returned unchanged (resolved)
        assert str(result) == local_path
