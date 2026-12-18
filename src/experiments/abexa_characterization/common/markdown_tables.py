"""Markdown helpers shared by the validation and the report."""


def table(headers: list[str], rows: list[list[str]]) -> str:
    """Render a Markdown table, escaping the pipes of the cells."""
    lines = [_row(headers), _row(["---"] * len(headers))]
    lines.extend(_row(row) for row in rows)
    return "\n".join(lines)


def code(text: str) -> str:
    """Render a text as inline code, or nothing when it is empty."""
    quoted = text.replace("`", "'")
    return f"`{quoted}`" if text else ""


def _row(cells: list[str]) -> str:
    escaped = [cell.replace("|", "\\|").replace("\n", " ") for cell in cells]
    return "| " + " | ".join(escaped) + " |"
