"""Shared settings of the scripts of the Abexa characterization."""

import argparse
import logging
from pathlib import Path

LOGGER_NAME = "abexa_characterization"
REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
DATA_FOLDER = REPOSITORY_ROOT / "data" / "experiments" / "abexa_characterization"
DEFAULT_INPUTS = DATA_FOLDER / "inputs"
DEFAULT_OUTPUTS = DATA_FOLDER / "outputs"


def add_folder_arguments(parser: argparse.ArgumentParser) -> None:
    """Add the --inputs and --outputs parameters that both tasks take."""
    parser.add_argument(
        "--inputs",
        type=Path,
        default=DEFAULT_INPUTS,
        help="Folder that holds har/ and exports/",
    )
    parser.add_argument(
        "--outputs",
        type=Path,
        default=DEFAULT_OUTPUTS,
        help="Folder where the task writes its files",
    )


def configure_logging() -> None:
    """Send the records of the experiment logger to the standard error."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
