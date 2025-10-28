"""Unit tests for path normalization."""
from src.agent.tools.navigation.util import normalize_path


class TestNormalizePath:
    """Test the normalize_path function."""

    def test_no_overlap_simple_join(self):
        """Test that paths without overlap are joined normally."""
        cwd = "/home/user/workspace"
        local_path = "my-repo"

        result = normalize_path(local_path, cwd)

        # Result should end with the joined path components
        result_str = str(result)
        assert result_str.endswith("workspace/my-repo") or result_str.endswith("workspace\\my-repo")
        assert "my-repo" in result_str

    def test_overlap_avoids_duplication(self):
        """Test that overlapping path segments are not duplicated."""
        cwd = "/home/user/workspace/repositories"
        local_path = "repositories/my-repo"

        result = normalize_path(local_path, cwd)

        # Should detect 'repositories' overlap and avoid duplication
        result_str = str(result)
        assert result_str.endswith("repositories/my-repo") \
            or result_str.endswith("repositories\\my-repo")
        assert result_str.count("repositories") == 1

    def test_absolute_path_returned_as_is(self):
        """Test that absolute paths are returned unchanged."""
        cwd = "/home/user/workspace"
        local_path = "/absolute/path/to/repo"

        result = normalize_path(local_path, cwd)

        # On Unix-like systems, should be unchanged
        assert str(result) == local_path
