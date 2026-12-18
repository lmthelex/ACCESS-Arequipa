"""Shared settings of the tasks of the Abexa characterization.

The data folder holds settings/, written by a person and read by the tasks,
inputs/, with one folder per source of raw data, and outputs/, with one
folder per task named after it.
"""

import argparse
import logging
from datetime import date, timedelta
from pathlib import Path

LOGGER_NAME = "abexa_characterization"
REPOSITORY_ROOT = Path(__file__).resolve().parents[4]
DATA_FOLDER = REPOSITORY_ROOT / "data" / "experiments" / "abexa_characterization"
SETTINGS_FOLDER = DATA_FOLDER / "settings"
PLATFORM_SETTINGS = SETTINGS_FOLDER / "platform.toml"
CREDENTIALS = SETTINGS_FOLDER / "credentials.yaml"
BROWSER_INPUTS = DATA_FOLDER / "inputs" / "browser"
DOWNLOADS = DATA_FOLDER / "inputs" / "downloads"
OUTPUTS_FOLDER = DATA_FOLDER / "outputs"
_FILE_LOG_FORMAT = "%(asctime)s %(levelname)s %(message)s"


def add_folder_arguments(parser: argparse.ArgumentParser, outputs: Path) -> None:
    """Add the --inputs and --outputs parameters of the tasks on browser files."""
    parser.add_argument(
        "--inputs",
        type=Path,
        default=BROWSER_INPUTS,
        help="Folder that holds har/ and exports/",
    )
    parser.add_argument(
        "--outputs",
        type=Path,
        default=outputs,
        help="Folder where the task writes its files",
    )


def add_day_arguments(parser: argparse.ArgumentParser) -> None:
    """Add the --day and --range parameters, one of which a task requires."""
    dates = parser.add_mutually_exclusive_group(required=True)
    dates.add_argument("--day", type=date.fromisoformat, help="Day, as yyyy-mm-dd")
    dates.add_argument(
        "--range",
        type=date.fromisoformat,
        nargs=2,
        metavar=("FIRST", "LAST"),
        help="First and last day, both included, as yyyy-mm-dd",
    )


def chosen_days(arguments: argparse.Namespace) -> list[date]:
    """Return the days of --day or --range in order, or none when LAST < FIRST."""
    day: date | None = arguments.day
    bounds: list[date] | None = arguments.range
    first, last = (day, day) if day is not None else (bounds or [date.min, date.min])
    count = (last - first).days + 1
    return [first + timedelta(days=offset) for offset in range(count)]


def days_label(days: list[date]) -> str:
    """Return the name of the output files of some days, the day or first_last."""
    return days[0].isoformat() if len(days) == 1 else f"{days[0]}_{days[-1]}"


def configure_logging() -> None:
    """Send the records of the experiment logger to the standard error."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")


def add_log_file(path: Path) -> None:
    """Also append the records to a log file, with their time.

    The file opens in append mode, so a rerun of the same days adds its records
    after those of the earlier runs.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    handler = logging.FileHandler(path, encoding="utf-8")
    handler.setFormatter(logging.Formatter(_FILE_LOG_FORMAT))
    logging.getLogger().addHandler(handler)
