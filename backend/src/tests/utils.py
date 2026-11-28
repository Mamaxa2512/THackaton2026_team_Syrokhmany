from httpx import Response


def assert_response(response: Response, status_code: int) -> None:
    """Assert the status and show the body when it does not match."""
    assert response.status_code == status_code, (
        f"expected HTTP {status_code}, got {response.status_code}: {response.text}"
    )
