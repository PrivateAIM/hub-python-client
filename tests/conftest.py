import os
import random

import httpx2 as httpx
import pytest

from flame_hub.auth import PasswordAuth
from flame_hub import AuthClient, CoreClient, StorageClient

_RNG_BYTE_SIZE = 16


def pytest_sessionfinish(session, exitstatus):
    # exit code 5 = empty test suite. CI shouldn't exit if the suite is empty.
    if exitstatus == 5:
        session.exitstatus = 0


@pytest.fixture(scope="session")
def response_timeout() -> int:
    return int(os.getenv("PYTEST_RESPONSE_TIMEOUT", "5"))


@pytest.fixture(scope="session")
def core_base_url() -> str:
    return os.getenv("PYTEST_CORE_BASE_URL", "http://localhost:3000/core/")


@pytest.fixture(scope="session")
def auth_base_url() -> str:
    return os.getenv("PYTEST_AUTH_BASE_URL", "http://localhost:3000/auth/")


@pytest.fixture(scope="session")
def storage_base_url() -> str:
    return os.getenv("PYTEST_STORAGE_BASE_URL", "http://localhost:3000/storage/")


@pytest.fixture(scope="session")
def auth_admin_username() -> str:
    return os.getenv("PYTEST_ADMIN_USERNAME", "admin")


@pytest.fixture(scope="session")
def auth_admin_password() -> str:
    return os.getenv("PYTEST_ADMIN_PASSWORD", "start123")


@pytest.fixture(scope="session")
def password_auth(auth_base_url, auth_admin_username, auth_admin_password):
    pw_auth = PasswordAuth(auth_admin_username, auth_admin_password, auth_base_url)
    client = httpx.Client(auth=pw_auth)

    # perform pre-check
    r = client.get(auth_base_url)
    assert r.status_code == httpx.codes.OK.value

    yield pw_auth

    client.close()


@pytest.fixture(scope="session")
def auth_client(password_auth, auth_base_url, response_timeout):
    client = AuthClient(client=httpx.Client(base_url=auth_base_url, auth=password_auth, timeout=response_timeout))
    try:
        yield client
    finally:
        client.close()


@pytest.fixture(scope="session")
def core_client(password_auth, core_base_url, response_timeout):
    client = CoreClient(client=httpx.Client(base_url=core_base_url, auth=password_auth, timeout=response_timeout))
    try:
        yield client
    finally:
        client.close()


@pytest.fixture(scope="session")
def storage_client(password_auth, storage_base_url, response_timeout):
    client = StorageClient(client=httpx.Client(base_url=storage_base_url, auth=password_auth, timeout=response_timeout))
    try:
        yield client
    finally:
        client.close()


@pytest.fixture(scope="session")
def master_realm(auth_client):
    filtered_realms = auth_client.find_realms(filter={"name": "master"})

    if len(filtered_realms) != 1:
        raise ValueError(f"expected single master realm, found {len(filtered_realms)}")

    yield filtered_realms[0]


@pytest.fixture(scope="function")
def rng():
    return random.Random(727)


@pytest.fixture()
def rng_bytes(rng):
    return rng.randbytes(n=_RNG_BYTE_SIZE)
