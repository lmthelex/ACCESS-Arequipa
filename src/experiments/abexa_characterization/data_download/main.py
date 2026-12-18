"""Download data of the platform through a web session, as a browser does.

The task runs each part of the platform settings in order, such as the trips
and then the positions. A part logs in, opens its pages, and sends each of its
requests for every day asked, saving each reply under downloads/<day>/ in the
inputs. The task sends only the requests that the settings list, refuses any
that looks like a write, waits between two requests, accepts only days that
are over, and works only inside the hours of the settings, unless --check asks
for a short check of one reply of each request. It appends its log to
<days>.log in its outputs, where <days> is the day or first_last.
"""

from __future__ import annotations

import argparse
import html
import logging
import re
from dataclasses import dataclass
from datetime import date, datetime
from itertools import product
from pathlib import Path
from urllib.parse import urljoin
from zoneinfo import ZoneInfo

from abexa_characterization.common.download_layout import day_folder, reply_path
from abexa_characterization.common.json_access import (
    load_json,
    select_values,
    to_scalar,
)
from abexa_characterization.common.platform_settings import (
    PLACEHOLDER,
    Credentials,
    DownloadPart,
    DownloadSettings,
    RequestTemplate,
    SettingsError,
    ValueSource,
    read_credentials,
    read_settings,
)
from abexa_characterization.common.settings import (
    CREDENTIALS,
    DOWNLOADS,
    LOGGER_NAME,
    OUTPUTS_FOLDER,
    PLATFORM_SETTINGS,
    add_day_arguments,
    add_log_file,
    chosen_days,
    configure_logging,
    days_label,
)
from abexa_characterization.data_download.session_client import (
    ClientError,
    PreparedRequest,
    SessionClient,
)

_LOGGER = logging.getLogger(LOGGER_NAME)
_DEFAULT_OUTPUTS = OUTPUTS_FOLDER / "data_download"
_DAY_FORMAT = "%d/%m/%Y"
_PART_SUFFIX = ".part"
_PROGRESS_STEP = 25
_MAX_FAILURES_IN_A_ROW = 5


class DownloadError(Exception):
    """A state that shows the download cannot go on."""


@dataclass
class _Progress:
    """The counts of the replies of a run, updated as the run goes."""

    saved: int = 0
    kept: int = 0
    failed: int = 0
    failures_in_a_row: int = 0


def main() -> None:
    """Download every part for the days asked, and log a summary.

    The task is idempotent. It skips every reply whose file exists, and writes
    each reply to a temporary file that it renames once complete, so a run that
    stops early leaves no partial file and the next run goes on from there. A
    reply that fails is not saved, so the next run asks for it again.
    """
    configure_logging()
    arguments = _parser().parse_args()
    check: bool = arguments.check
    downloads: Path = arguments.downloads
    days = chosen_days(arguments)

    if days:
        add_log_file(arguments.outputs / f"{days_label(days)}.log")

    try:
        settings = read_settings(arguments.settings)
        credentials = read_credentials(arguments.credentials)
    except SettingsError as error:
        _LOGGER.error("%s", error)
        raise SystemExit(1) from None

    today = datetime.now(ZoneInfo(settings.time_zone)).date()

    if not days or days[-1] >= today:
        _LOGGER.error(
            "The days must be over, and the last day must follow the first"
        )
        raise SystemExit(1)

    if check:
        days = days[:1]
        _LOGGER.info("Check of one reply of each request")
    elif not _inside_hours(settings):
        _LOGGER.error(
            "The task runs only from %s to %s, %s time",
            settings.first_hour.isoformat("minutes"),
            settings.last_hour.isoformat("minutes"),
            settings.time_zone,
        )
        raise SystemExit(1)

    _LOGGER.info("Download of %s to %s", days[0], days[-1])
    progress = _Progress()

    try:
        for part in settings.parts:
            session = _PartSession(part, settings, credentials)

            if not _download_part(session, part, days, downloads, check, progress):
                break
    except (ClientError, DownloadError) as error:
        _LOGGER.error("%s", error)
        raise SystemExit(1) from None
    finally:
        _LOGGER.info(
            "%d replies saved, %d kept from earlier runs, %d failed, in %s",
            progress.saved,
            progress.kept,
            progress.failed,
            downloads,
        )


class _PartSession:
    """The web session of one part.

    The session logs in when the part sends its first request, so a part whose
    replies are all saved sends nothing, and it logs in again once when the
    session ends.
    """

    def __init__(
        self,
        part: DownloadPart,
        settings: DownloadSettings,
        credentials: Credentials,
    ) -> None:
        self.settings = settings
        self._part = part
        self._credentials = credentials
        self._client: SessionClient | None = None

    def fetch(self, request: PreparedRequest, name: str) -> str | None:
        """Return the JSON text of a reply, or None when the reply failed.

        A reply that is not JSON usually means that the session ended, so the
        session logs in again once and asks for the reply again.
        """

        try:
            client = self._client or self._open()
            self._client = client
            text = client.send(request).text

            if _is_json(text):
                return text

            _LOGGER.warning("The reply to %s is not JSON, new login", name)
            client = self._open()
            self._client = client
            text = client.send(request).text
        except ClientError as error:
            _LOGGER.warning("%s", error)
            return None

        return text if _is_json(text) else None

    def _open(self) -> SessionClient:
        client = SessionClient(
            self.settings.pause_seconds, self.settings.timeout_seconds
        )
        _log_in(client, self.settings, self._credentials)
        values = {"today": _today(self.settings)}

        for page in self._part.pages:
            client.send(_prepare(page, values, self.settings))

        _LOGGER.info(
            "Session of %s open after %d pages",
            self._part.name,
            len(self._part.pages),
        )
        return client


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    add_day_arguments(parser)
    parser.add_argument(
        "--check",
        action="store_true",
        help="Save one reply of each request of the first day, at any hour",
    )
    parser.add_argument(
        "--settings",
        type=Path,
        default=PLATFORM_SETTINGS,
        help="TOML file with the details of the platform",
    )
    parser.add_argument(
        "--credentials",
        type=Path,
        default=CREDENTIALS,
        help="YAML file with the user and the password",
    )
    parser.add_argument(
        "--downloads",
        type=Path,
        default=DOWNLOADS,
        help="Folder where the replies go, one folder per day",
    )
    parser.add_argument(
        "--outputs",
        type=Path,
        default=_DEFAULT_OUTPUTS,
        help="Folder where the task appends its log",
    )
    return parser


def _log_in(
    client: SessionClient, settings: DownloadSettings, credentials: Credentials
) -> None:
    values = {
        "user": credentials.user,
        "password": credentials.password,
        "today": _today(settings),
    }

    for step in settings.login:
        reply = client.send(_prepare(step, values, settings))

        if step.failure and re.search(step.failure, reply.text):
            raise DownloadError(
                f"The platform refused {step.name} and returned its login page"
            )

        if not step.next_url:
            continue

        match = re.search(step.next_url, reply.text)

        if match is None:
            raise DownloadError(
                f"The reply to {step.name} holds no next address, the login failed"
            )

        next_url = urljoin(reply.url, html.unescape(match.group(1)))
        client.send(PreparedRequest("GET", next_url, (), (), settings.headers))


def _download_part(
    session: _PartSession,
    part: DownloadPart,
    days: list[date],
    downloads: Path,
    check: bool,
    progress: _Progress,
) -> bool:
    """Save the replies of a part for every day, or return False when hours end."""
    settings = session.settings

    for day in days:
        folder = day_folder(downloads, day)
        base = {"day": day.strftime(_DAY_FORMAT), "today": _today(settings)}
        _LOGGER.info("Part %s, day %s", part.name, day.isoformat())

        for template in part.requests:
            combinations = _combinations(template, folder)

            if check:
                combinations = combinations[:1]

            for combination in combinations:
                path = reply_path(folder, template.name, combination)

                if path.exists():
                    progress.kept += 1
                    continue

                if not check and not _inside_hours(settings):
                    _LOGGER.info("The hours ended, the next run goes on from here")
                    return False

                request = _prepare(template, base | dict(combination), settings)
                _record(progress, path, session.fetch(request, template.name))

    return True


def _record(progress: _Progress, path: Path, text: str | None) -> None:
    if text is None:
        progress.failed += 1
        progress.failures_in_a_row += 1

        if progress.failures_in_a_row >= _MAX_FAILURES_IN_A_ROW:
            raise DownloadError(f"{_MAX_FAILURES_IN_A_ROW} replies failed in a row")

        return

    _save(path, text)
    progress.saved += 1
    progress.failures_in_a_row = 0

    if progress.saved % _PROGRESS_STEP == 0:
        _LOGGER.info("%d replies saved", progress.saved)


def _combinations(
    template: RequestTemplate, folder: Path
) -> list[list[tuple[str, str]]]:
    names = [name for name, _source in template.each]
    value_lists = [_values(source, folder) for _name, source in template.each]
    return [
        list(zip(names, chosen, strict=True)) for chosen in product(*value_lists)
    ]


def _values(source: ValueSource, folder: Path) -> list[str]:
    if source.values:
        return list(source.values)

    path = reply_path(folder, source.request, [])

    try:
        document = load_json(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise DownloadError(
            f"The reply of {source.request} cannot be read for its values"
        ) from None

    values: dict[str, None] = {}

    for value in select_values(document, source.path):
        scalar = to_scalar(value)

        if scalar is None or isinstance(scalar, bool):
            continue

        text = str(scalar)

        if text and text not in source.excluded:
            values[text] = None

    return list(values)


def _prepare(
    template: RequestTemplate, values: dict[str, str], settings: DownloadSettings
) -> PreparedRequest:
    return PreparedRequest(
        method=template.method,
        url=_fill(template.url, values),
        query=tuple((name, _fill(text, values)) for name, text in template.query),
        form=tuple((name, _fill(text, values)) for name, text in template.form),
        headers=settings.headers
        + tuple((name, _fill(text, values)) for name, text in template.headers),
    )


def _fill(text: str, values: dict[str, str]) -> str:
    return PLACEHOLDER.sub(lambda match: values[match.group(1)], text)


def _is_json(text: str) -> bool:
    try:
        load_json(text)
    except ValueError:
        return False

    return True


def _save(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + _PART_SUFFIX)
    part.write_text(text, encoding="utf-8")
    part.replace(path)


def _inside_hours(settings: DownloadSettings) -> bool:
    current = datetime.now(ZoneInfo(settings.time_zone)).time()

    if settings.first_hour <= settings.last_hour:
        return settings.first_hour <= current < settings.last_hour

    return current >= settings.first_hour or current < settings.last_hour


def _today(settings: DownloadSettings) -> str:
    return datetime.now(ZoneInfo(settings.time_zone)).strftime(_DAY_FORMAT)


if __name__ == "__main__":
    main()
