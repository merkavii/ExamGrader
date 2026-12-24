# * ==============================================================================
# *                          Pytest Shared Fixtures
# * ==============================================================================

import pytest

from security.rate_limit import auth_rate_limiter


@pytest.fixture(autouse=True)
def _reset_rate_limiter():
    auth_rate_limiter.reset()
    yield
    auth_rate_limiter.reset()
