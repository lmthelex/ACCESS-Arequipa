# Coding standards of the platform

This document sets the coding standards for the Python code in `src/platform/` and `src/experiments/`. It covers the tools, the style, the naming, the data classes, the logging and the architecture of the platform. Each rule has an identifier, so code reviews can cite it.

## Scope

The rules apply to the code below.

| Code | Rules that apply |
|------|------------------|
| `src/platform/` | Every rule of this document |
| `src/experiments/` | Every rule except those in [Architecture of the platform](#architecture-of-the-platform) |

Code shown in other documents follows these standards. When another document disagrees with this one about a name, a layer or a construction rule, this document holds and the other document is wrong.

[Source code](../general/experiment_template.md#source-code) describes the layout of the code of an experiment and how its tasks run.

## Tools and style

`pyproject.toml` holds the settings of Ruff in `[tool.ruff]` and of Pyright in `[tool.pyright]`, and is the reference for them. The command below runs the tools on `src/` from the root of the repository.

| Command | Action |
|---------|--------|
| `uv run poe format-code` | Runs the format check of Ruff Format, the linter Ruff Check and the type checker Pyright, without changing files |

| Identifier | Rule |
|------------|------|
| `VAL-PY-1` | Ruff Format is the formatter. |
| `VAL-PY-2` | Ruff Check is the linter, with the rules in [Lint rules](#lint-rules). Every violation it reports is resolved. |
| `VAL-PY-3` | Pyright in strict mode is the type checker. New and changed code passes it with no errors. |
| `VAL-PY-4` | `uv run poe format-code` passes before every commit. |
| `VAL-PY-5` | Lines are at most 85 columns long, strings use double quotes, and the target version is Python 3.11 (`py311`), the minimum that `requires-python` in `pyproject.toml` sets. |
| `VAL-PY-6` | Imports are absolute. Ruff's `I` rule groups and sorts them, so they are never ordered by hand. |
| `VAL-PY-7` | `from __future__ import annotations` is the first import of every file that defines a dataclass, or whose type hints reference its own class or use `X \| None` unions. |
| `VAL-PY-8` | One blank line goes before every `if`, `for` and `try` statement that is not the first statement of its block. The rule applies to statements, not to comprehensions or expressions. |

### Lint rules

Ruff Check runs its default rules and the rule sets below, which `[tool.ruff.lint]` in `pyproject.toml` selects.

| Code | Rule set | What it checks |
|------|----------|----------------|
| `E` | pycodestyle errors | Style errors that the formatter leaves, such as lines longer than 85 columns, comparisons to `None` with `==`, and bare `except` clauses |
| `F` | Pyflakes | Logic errors, such as unused imports and variables, and undefined names |
| `UP` | pyupgrade | Syntax older than Python 3.11, such as `Optional[X]` in place of `X \| None` |
| `I` | isort | The groups and the order of the imports |
| `TID252` | flake8-tidy-imports | Relative imports, which `ban-relative-imports = "all"` forbids |

Ruff Check ignores the rule below.

| Code | Rule set | Reason |
|------|----------|--------|
| `N999` | pep8-naming | It rejects file names that are not lowercase, and a file is named after its class, as `VAL-PY-22` sets |

## Naming

| Identifier | Rule |
|------------|------|
| `VAL-PY-9` | Variable names describe their purpose. Single-letter names are not allowed. An abbreviation is allowed only when it stays descriptive and clear in its context. |
| `VAL-PY-10` | Module-private helpers and constants start with `_`. |

## Data classes

| Identifier | Rule |
|------------|------|
| `VAL-PY-11` | Every class that holds data, such as a domain entity, is a `@dataclass`. |
| `VAL-PY-12` | A dataclass that represents an immutable value uses `@dataclass(frozen=True)`. A dataclass stays mutable only when the code builds it step by step. |
| `VAL-PY-13` | A mutable field default never uses a bare mutable literal or an inline `field(default_factory=list)`. It uses a private module-level factory named `_default_<field_name>`, defined above the class and passed to `field(default_factory=...)`. A built-in with no mutable state of its own, such as `tuple`, needs no factory. |
| `VAL-PY-14` | A default that depends on other fields is computed in `__post_init__`, with `object.__setattr__` when the dataclass is frozen. |

This is an example of a field default that follows `VAL-PY-13`.

```python
from __future__ import annotations

from dataclasses import dataclass, field


def _default_stop_ids() -> list[str]:
    return []


@dataclass
class BusRoute:
    route_id: str
    stop_ids: list[str] = field(default_factory=_default_stop_ids)
```

## Logging

| Identifier | Rule |
|------------|------|
| `VAL-PY-15` | Code logs through the `logging` module of the standard library, never through `print`. |
| `VAL-PY-16` | Each package of the platform and each experiment uses one logger, named after it with `logging.getLogger`. Its classes share that logger and do not create their own. |

## Architecture of the platform

The packages of `src/platform/` follow the rules of this section.

### Layers

Each package has three layers.

| Layer | Content |
|-------|---------|
| `domain/` | Dataclasses and enums. Domain code holds no I/O, no file or database access, no clients of external systems and no imports of infrastructure. |
| `application/` | Entry points, services, repository ports in `repository_ports/`, and other ports. Application code describes operations and depends on ports, not on concrete infrastructure. |
| `infrastructure/` | Adapters that implement the ports, such as concrete repositories, file readers, and clients of external systems. |

| Identifier | Rule |
|------------|------|
| `VAL-PY-17` | Dependencies point inward, from `infrastructure` to `application` to `domain`, never in the reverse direction. |
| `VAL-PY-18` | The `main()` function of each executable module is its composition root. It builds the adapters and passes them to the application classes through their constructors. |
| `VAL-PY-19` | Application code never builds an adapter. |
| `VAL-PY-20` | Services and entry points depend only on ports and other services, never on adapters. |

This is an example of a composition root that follows `VAL-PY-18`.

```python
def main() -> None:
    route_repository = Csv_Route(ROUTES_PATH)
    route_service = Service_Route(route_repository)
    ImportRoutes(service=route_service).run()
```

### Class names

The kind of a class comes first in its name and its subject second, such as `Repository_Route`, never `Route_Repository`. A file name matches its class, so a folder listing groups the classes by kind.

| Identifier | Rule |
|------------|------|
| `VAL-PY-21` | A class name puts its kind first and its subject second. The reversed form appears nowhere in the code or the documentation. |
| `VAL-PY-22` | A file holds one class and has its name, such as `Repository_Route.py` for `Repository_Route`. |
| `VAL-PY-23` | A service name starts with `Service_`, such as `Service_Route`. |
| `VAL-PY-24` | A repository port name starts with `Repository_`, such as `Repository_Route`. |
| `VAL-PY-25` | An adapter name puts the technology it uses in the place of the kind, and keeps the subject of the port it implements, such as `Csv_Route` for `Repository_Route`. |
| `VAL-PY-26` | An entry point is named after the operation it performs, such as `ImportRoutes`, and exposes a public `run()` method. |

### Repository ports

A repository port is an abstract class in `application/repository_ports/`. It describes the operations that the application needs on one aggregate.

```python
class Repository_Route(ABC):
    @abstractmethod
    def create(self, route: BusRoute) -> None:
        """Store the route without overwriting a route already stored."""
        ...
```

| Identifier | Rule |
|------------|------|
| `VAL-PY-27` | Each aggregate has one repository, not one per table or file. Stored data gets its own repository only when application code reads or writes it on its own. |
| `VAL-PY-28` | A repository reads and writes only the stored data that its aggregate owns. Data that links two aggregates belongs to the repository that owns the relationship, which writes it in the same method call. |
| `VAL-PY-29` | Every port method matches an operation that the application performs. A port has no speculative methods. |
| `VAL-PY-30` | Every abstract method documents the behavior that its signature cannot express, such as conflict handling, return values, ordering and idempotency. |
| `VAL-PY-31` | A repository port depends only on domain types and application ports. It holds no storage details, such as SQL, table names, file paths or file formats, and no concrete infrastructure types. |

### Adapters

| Identifier | Rule |
|------------|------|
| `VAL-PY-32` | An adapter inherits from the port it implements. |
| `VAL-PY-33` | Adapters are the only components that know storage details, such as SQL, table names, file paths and file formats. |
| `VAL-PY-34` | A concrete repository never calls another repository and coordinates nothing beyond its aggregate. |
| `VAL-PY-35` | Files, connections and cursors open in context managers, so they close deterministically. |
| `VAL-PY-36` | An adapter that runs SQL keeps each statement inside the method that runs it, not in a module-level constant. |
| `VAL-PY-37` | An adapter that runs SQL passes values as parameters and never interpolates them into the SQL string. |

### Services

A service performs a high-level operation on complex data, and coordinates repositories or other services.

| Identifier | Rule |
|------------|------|
| `VAL-PY-38` | A service knows which repositories or services to call and in what order. It knows no storage details. |
| `VAL-PY-39` | A service receives repository ports or other services through its constructor. |
| `VAL-PY-40` | A service is optional. An entry point calls a repository directly when the operation needs no coordination. |
| `VAL-PY-41` | A read-only service stays read-only, even when one of its dependencies has write methods. |
| `VAL-PY-42` | A service that caches data in memory loads it once at startup, and has no invalidation or write methods. |

### Entry points

An entry point is an application class with a public `run()` method, called from `main()`.

| Identifier | Rule |
|------------|------|
| `VAL-PY-43` | The constructor of an entry point logs one banner with the name of its operation. |
| `VAL-PY-44` | `run()` logs how many inputs it found, the progress of the stored items or iterations, and a summary at the end. |
| `VAL-PY-45` | The docstring of every `run()` states whether the method is idempotent and explains the mechanism. When the method is not idempotent, the docstring says so. |

### Idempotency

Every executable module runs again after a crash, or by accident, without duplicating, corrupting or overwriting recorded facts. Each module uses the mechanism that matches the data it stores.

| Mechanism | When to use it | How it works |
|-----------|----------------|--------------|
| Deterministic ID | A record is a complete fact from the moment it is written | `uuid5(namespace, natural_key)` gives the same ID to the same natural key, and the write skips a record whose ID is already stored. The mechanism never updates a stored record |
| Completion flag | A record exists before an expensive or non-idempotent stage ends | A status field marks the stage as done. The code checks the flag before it repeats the work, and updates only the flag after the stage succeeds |

| Identifier | Rule |
|------------|------|
| `VAL-PY-46` | Recorded facts are never overwritten. |
| `VAL-PY-47` | A completion flag records the state of the processing, and never replaces or deletes facts stored elsewhere. |

### Concurrency

| Identifier | Rule |
|------------|------|
| `VAL-PY-48` | Worker threads and processes only compute. They never access a repository or another adapter. |
| `VAL-PY-49` | Workers return their results to the main thread, which stores them one after another. |
| `VAL-PY-50` | Two writes never run at the same time through a shared connection or file. |
