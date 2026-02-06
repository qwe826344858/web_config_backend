import pytest
import asyncio

@pytest.fixture(scope="session")
def event_loop():
    """
    Create an instance of the default event loop for each test session.
    This prevents 'attached to a different loop' errors when using module-scoped
    fixtures (like TestClient or async DB engines) across multiple test files.
    """
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()
