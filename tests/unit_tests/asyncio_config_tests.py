"""
Unit tests for asyncio configuration and performance optimizations.
"""
import asyncio
import time
from unittest.mock import patch

import pytest

from src.utils.asyncio_config import (
    configure_asyncio_for_performance,
    get_optimal_thread_pool_size,
)


class TestAsyncioConfig:
    """Test cases for asyncio configuration functionality."""

    def test_get_optimal_thread_pool_size(self):
        """Test that optimal thread pool size is calculated correctly."""
        # Test with mocked CPU count
        with patch('os.cpu_count', return_value=8):
            size = get_optimal_thread_pool_size()
            assert size == 16  # 8 * 2

        with patch('os.cpu_count', return_value=4):
            size = get_optimal_thread_pool_size()
            assert size == 8  # max(8, 4 * 2)

        with patch('os.cpu_count', return_value=40):
            size = get_optimal_thread_pool_size()
            assert size == 64  # min(64, 40 * 2)

        with patch('os.cpu_count', return_value=None):
            size = get_optimal_thread_pool_size()
            assert size == 8  # max(8, 4 * 2) with default of 4

    def test_configure_asyncio_idempotent(self):
        """Test that configure_asyncio_for_performance is idempotent."""
        with patch('src.utils.asyncio_config.ASYNCIO_CONFIGURED', False), \
             patch('platform.system', return_value='Windows'), \
             patch('asyncio.set_event_loop_policy') as mock_policy, \
             patch('asyncio.get_event_loop') as mock_get_loop:

            mock_loop = mock_get_loop.return_value
            mock_loop.set_default_executor = lambda x: None
            mock_loop.slow_callback_duration = 0.1

            configure_asyncio_for_performance()
            assert mock_policy.called

            # Reset mock for second call
            mock_policy.reset_mock()

            # Second call should not reconfigure (idempotent)
            configure_asyncio_for_performance()
            # The policy should not be called again since ASYNCIO_CONFIGURED is True
            mock_policy.assert_not_called()

    @pytest.mark.asyncio
    async def test_asyncio_performance_concurrent_io(self):
        """Test that asyncio configuration enables efficient concurrent I/O."""
        # Ensure configuration is applied
        configure_asyncio_for_performance()

        async def simulate_io_operation(task_id: int) -> float:
            """Simulate an I/O operation using asyncio.to_thread."""
            # Use task_id to avoid unused argument warning
            _ = task_id
            start_time = time.time()
            # Simulate I/O work by sleeping in a thread
            await asyncio.to_thread(time.sleep, 0.05)  # 50ms simulated I/O
            end_time = time.time()
            return end_time - start_time

        # Run multiple concurrent I/O operations
        start_time = time.time()
        tasks = [simulate_io_operation(i) for i in range(5)]
        results = await asyncio.gather(*tasks)
        total_time = time.time() - start_time

        # All operations should complete
        assert len(results) == 5
        # Each operation should take at least 50ms
        assert all(result >= 0.045 for result in results)  # Allow some tolerance
        # Total time should be much less than sequential (should be ~50ms, not 250ms)
        assert total_time < 0.15  # Should complete in well under 150ms

    def test_windows_event_loop_policy(self):
        """Test that WindowsSelectorEventLoopPolicy is set on Windows."""
        with patch('src.utils.asyncio_config.ASYNCIO_CONFIGURED', False), \
             patch('platform.system', return_value='Windows'), \
             patch('asyncio.set_event_loop_policy') as mock_policy, \
             patch('asyncio.get_event_loop') as mock_get_loop:

            mock_loop = mock_get_loop.return_value
            mock_loop.set_default_executor = lambda x: None
            mock_loop.slow_callback_duration = 0.1

            configure_asyncio_for_performance()
            mock_policy.assert_called_once()
            # Check that WindowsSelectorEventLoopPolicy was used
            call_args = mock_policy.call_args[0][0]
            assert 'WindowsSelectorEventLoopPolicy' in str(type(call_args))

    def test_non_windows_no_policy_change(self):
        """Test that non-Windows systems don't change event loop policy."""
        with patch('src.utils.asyncio_config.ASYNCIO_CONFIGURED', False), \
             patch('platform.system', return_value='Linux'), \
             patch('asyncio.set_event_loop_policy') as mock_policy:

            configure_asyncio_for_performance()
            # Should not call set_event_loop_policy for non-Windows
            assert not mock_policy.called

    def test_no_event_loop_graceful_handling(self):
        """Test that configuration handles missing event loop gracefully."""
        with patch('src.utils.asyncio_config.ASYNCIO_CONFIGURED', False), \
             patch('platform.system', return_value='Windows'), \
             patch('asyncio.set_event_loop_policy') as mock_policy, \
             patch('asyncio.get_event_loop', side_effect=RuntimeError("No event loop")):

            # Should not raise an exception
            configure_asyncio_for_performance()
            # Policy should still be set even without event loop
            assert mock_policy.called

    @pytest.mark.asyncio
    async def test_thread_pool_executor_configuration(self):
        """Test that ThreadPoolExecutor is properly configured when event loop exists."""
        with patch('src.utils.asyncio_config.ASYNCIO_CONFIGURED', False), \
             patch('platform.system', return_value='Windows'), \
             patch('asyncio.set_event_loop_policy'), \
             patch('asyncio.get_event_loop') as mock_get_loop, \
             patch('os.cpu_count', return_value=8):

            mock_loop = mock_get_loop.return_value

            with patch.object(mock_loop, 'set_default_executor') as mock_executor, \
                 patch.object(mock_loop, 'slow_callback_duration', 0.1):
                configure_asyncio_for_performance()

                # Should have called set_default_executor
                assert mock_executor.called
                # The executor should be a ThreadPoolExecutor
                call_args = mock_executor.call_args[0][0]
                assert hasattr(call_args, '_max_workers')
                # Should have set slow_callback_duration
                assert mock_loop.slow_callback_duration == 0.1
