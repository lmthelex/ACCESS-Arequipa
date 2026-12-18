"""Validate the HAR files of the Abexa characterization.

The task checks every HAR file in the har folder of the inputs, writes
validation.md in the outputs, and exits with an error when any file fails.
"""

import argparse
import logging
from datetime import UTC, datetime
from pathlib import Path

from abexa_characterization.common.har_reading import list_har_files
from abexa_characterization.common.settings import (
    LOGGER_NAME,
    OUTPUTS_FOLDER,
    add_folder_arguments,
    configure_logging,
)
from abexa_characterization.har_validation.validation_checks import (
    FileValidation,
    render_validation,
    validate_har_file,
)

_LOGGER = logging.getLogger(LOGGER_NAME)
_OUTPUT_NAME = "validation.md"


def main() -> None:
    """Validate every HAR file and write the results."""
    configure_logging()
    parser = argparse.ArgumentParser(description=__doc__)
    add_folder_arguments(parser, OUTPUTS_FOLDER / "har_validation")
    arguments = parser.parse_args()
    inputs: Path = arguments.inputs
    outputs: Path = arguments.outputs
    har_paths = list_har_files(inputs / "har", None)

    if not har_paths:
        _LOGGER.error("No HAR file in %s", inputs / "har")
        raise SystemExit(1)

    _LOGGER.info("Validation of %d HAR files", len(har_paths))
    results: list[FileValidation] = []

    for path in har_paths:
        result = validate_har_file(path)
        _LOGGER.info("%s %s", path.name, "passes" if result.passed else "fails")
        results.append(result)

    outputs.mkdir(parents=True, exist_ok=True)
    output_path = outputs / _OUTPUT_NAME
    output_path.write_text(
        render_validation(results, datetime.now(UTC)), encoding="utf-8"
    )
    failures = [result.file_name for result in results if not result.passed]
    _LOGGER.info(
        "%d of %d HAR files pass, results in %s",
        len(results) - len(failures),
        len(results),
        output_path,
    )

    if failures:
        _LOGGER.error("Failing HAR files: %s", ", ".join(failures))
        raise SystemExit(1)


if __name__ == "__main__":
    main()
