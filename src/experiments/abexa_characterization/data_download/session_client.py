"""An HTTP client that keeps the cookies of a session and paces its requests."""

from __future__ import annotations

import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from http.cookiejar import CookieJar

_DEFAULT_CHARSET = "utf-8"
_POST = "POST"


class ClientError(Exception):
    """A request that failed, described without its parameter values."""


@dataclass(frozen=True)
class PreparedRequest:
    """A request whose placeholders hold their values."""

    method: str
    url: str
    query: tuple[tuple[str, str], ...]
    form: tuple[tuple[str, str], ...]
    headers: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class Reply:
    """The answer to a request, after every redirect."""

    status: int
    url: str
    text: str


class SessionClient:
    """Send requests one at a time, with a pause between two of them.

    The client keeps the cookies that the answers set and sends them back, as a
    browser does, and follows redirects. A POST without a form sends an empty
    body.
    """

    def __init__(self, pause_seconds: float, timeout_seconds: float) -> None:
        self._opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(CookieJar())
        )
        self._pause_seconds = pause_seconds
        self._timeout_seconds = timeout_seconds
        self._last_sent: float | None = None

    def send(self, request: PreparedRequest) -> Reply:
        """Send a request after the pause, and raise ClientError when it fails."""
        self._wait()
        url = _with_query(request.url, request.query)
        data = (
            urllib.parse.urlencode(request.form).encode()
            if request.method == _POST
            else None
        )
        native = urllib.request.Request(
            url, data=data, headers=dict(request.headers), method=request.method
        )

        try:
            with self._opener.open(
                native, timeout=self._timeout_seconds
            ) as response:
                body: bytes = response.read()
                charset: str = (
                    response.headers.get_content_charset() or _DEFAULT_CHARSET
                )
                return Reply(
                    status=response.status,
                    url=response.geturl(),
                    text=body.decode(charset, errors="replace"),
                )
        except urllib.error.HTTPError as error:
            raise ClientError(
                f"The platform answered {error.code} to {_address(url)}"
            ) from None
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            raise ClientError(f"No answer from {_address(url)}: {error}") from None
        finally:
            self._last_sent = time.monotonic()

    def _wait(self) -> None:
        if self._last_sent is None:
            return

        remaining = self._pause_seconds - (time.monotonic() - self._last_sent)

        if remaining > 0:
            time.sleep(remaining)


def _with_query(url: str, query: tuple[tuple[str, str], ...]) -> str:
    if not query:
        return url

    separator = "&" if urllib.parse.urlsplit(url).query else "?"
    return f"{url}{separator}{urllib.parse.urlencode(query)}"


def _address(url: str) -> str:
    parts = urllib.parse.urlsplit(url)
    return f"{parts.scheme}://{parts.netloc}{parts.path}"
