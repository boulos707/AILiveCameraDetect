"""Dashboard authentication for the image-check endpoint.

The React dashboard already signs in through Laravel Sanctum and sends a bearer
token. The Python service validates that same token against Laravel's existing
``GET /api/v1/auth/me`` endpoint, so image checks use the project's current user
security model without adding a second credential store.
"""

from __future__ import annotations

from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from errors import AuthenticationError, AuthenticationUnavailableError


def bearer_token(authorization: str | None) -> str:
    """Extract the bearer token from an Authorization header."""
    if not authorization:
        raise AuthenticationError('Sign in from the sidebar to check an image.')

    scheme, separator, token = authorization.partition(' ')
    if not separator or scheme.lower() != 'bearer' or not token.strip():
        raise AuthenticationError('A valid bearer token is required.')

    return token.strip()


def verify_dashboard_token(token: str, url: str, timeout: float) -> None:
    """Reject the request unless Laravel accepts the dashboard bearer token."""
    request = Request(
        url,
        method='GET',
        headers={
            'Accept': 'application/json',
            'Authorization': f'Bearer {token}',
        },
    )

    try:
        with urlopen(request, timeout=timeout) as response:
            status = getattr(response, 'status', 200)
    except HTTPError as exc:
        if exc.code in (401, 403):
            raise AuthenticationError('Session expired. Sign in again.') from exc
        raise AuthenticationUnavailableError(
            'Laravel could not verify the dashboard session.'
        ) from exc
    except (URLError, TimeoutError, OSError) as exc:
        raise AuthenticationUnavailableError(
            'Laravel is unreachable, so the image check cannot be authenticated.'
        ) from exc

    if not 200 <= status < 300:
        raise AuthenticationUnavailableError(
            'Laravel could not verify the dashboard session.'
        )
