"""
AsyncIO configuration and performance optimizations for ArchReconstructAI.

This module sets up optimal asyncio policies and configurations for improved
performance, especially on Windows systems.
"""
import asyncio
import os
import platform
from concurrent.futures import ThreadPoolExecutor

# Global flag to ensure configuration is only applied once
asyncio_configured = False

def configure_asyncio_for_performance():
    """
    Configure asyncio with performance optimizations.

    This function should be called early in the application lifecycle,
    before any async operations begin. It's idempotent and safe to call multiple times.
    """
    # pylint: disable=global-statement
    global asyncio_configured

    # Prevent multiple configurations
    if asyncio_configured:
        return

    # Detect if we're on Windows
    is_windows = platform.system() == "Windows"

    if is_windows:
        # Use WindowsSelectorEventLoopPolicy for better I/O performance on Windows
        # This avoids issues with the default ProactorEventLoop and provides better
        # compatibility with synchronous I/O operations wrapped in asyncio.to_thread()
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
        print("✓ Configured WindowsSelectorEventLoopPolicy for optimal Windows performance")

    # Only configure thread pool if we have an event loop
    try:
        loop = asyncio.get_event_loop()
        # Configure custom ThreadPoolExecutor for asyncio.to_thread()
        # Use a larger thread pool for better I/O parallelism
        # Default is min(32, os.cpu_count() + 4), but we can optimize further
        cpu_count = os.cpu_count() or 4
        max_workers = min(64, cpu_count * 2)  # Allow more threads for I/O bound work

        # Create and set a custom thread pool executor
        executor = ThreadPoolExecutor(
            max_workers=max_workers,
            thread_name_prefix="arch-reconstruct"
        )
        loop.set_default_executor(executor)

        print(f"✓ Configured ThreadPoolExecutor with {max_workers} workers")

        # Additional performance settings
        # Increase the default timeout for thread pool operations
        # This helps with slower I/O operations
        loop.slow_callback_duration = 0.1  # Log slow callbacks > 100ms

        print("✓ AsyncIO performance optimizations applied")
    except RuntimeError:
        # No event loop available yet - this is fine, will be configured later
        print("✓ AsyncIO policy configured (executor will be set when event loop is available)")

    asyncio_configured = True


def get_optimal_thread_pool_size() -> int:
    """
    Calculate optimal thread pool size based on system resources.

    Returns:
        int: Recommended number of threads for I/O operations
    """
    cpu_count = os.cpu_count() or 4
    # For I/O bound operations, we can use more threads than CPU count
    # but cap it to avoid excessive resource usage
    return min(64, max(8, cpu_count * 2))
