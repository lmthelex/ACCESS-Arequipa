# Instructions for Claude

## Documentation map

- `docs/general/repository_layout.md` describes the folder layout of the repository.
- `docs/general/experiment_template.md` is the template for every experiment document.
- `docs/platform/` documents the platform in `src/platform/`.
- `docs/sites/` documents the sites in `sites/`.
- `docs/experiments/` holds one public document per experiment.

## Repository layout

Every change that adds, moves, renames or removes a folder, or a file at the repository root, updates `docs/general/repository_layout.md` in the same change.

## Experiments

An experiment is a flexible piece of work that pursues a specific aim without following the research or engineering guidelines. Each experiment has a short snake_case name that describes it, such as `abexa_characterization`, and uses that name in three places:

- `docs/experiments/<name>.md` describes the whole experiment and starts from the template in `docs/general/experiment_template.md`, adapted to the needs of the experiment.
- `src/experiments/<name>/` holds its code.
- `data/experiments/<name>/` holds its raw data and outputs, which git ignores.

The repository is public, so an experiment document is written in generic terms. It never contains raw data, personal data, credentials, or internal details of third-party systems such as endpoint paths.

Experiment code is self-contained and follows the same coding standards as the platform source code. Platform code in `src/platform/` never imports experiment code. Every script of an experiment runs through a Poe task in `pyproject.toml`, in the group `experiments`, named `<name>_<script>`, as `docs/general/experiment_template.md` describes.

## Redaction profile

These rules apply to every Markdown file of the repository and to agent prompts. Code and YAML are exempt from the punctuation rules.

### Content

- Documentation describes the current state of the repository and the project, in the present tense.
- Documentation never mentions past states, past decisions, migrations or renames, such as a folder that held a file before a change.
- Documentation never announces future work. Words such as planned, will, yet, soon, now, no longer and previously do not describe the state of the repository.
- A reason explains a choice through the constraints that hold today, never through the history that led to it.
- A folder or section without content is described by what it holds, and the repository layout marks the folder as empty.
- Documentation is as generic as possible. It holds what is needed to use or change the repository, and leaves out people, events and one-off details.
- A fact lives in one document. Other documents link to it instead of repeating it.
- An experiment document describes its experiment as it stands, including its results and its conclusion.

### Structure

- Every document starts with a level 1 title and one paragraph that states what the document covers.
- Titles are in sentence case, and sections go from the general to the specific.
- Steps are numbered lists. Fields, commands and rules are tables with a header row and one item per row.
- A rule that reviews cite carries an identifier, such as `VAL-CODE-1`.
- Paths, file names, commands, IDs and field names go in backticks. Commands and examples go in fenced blocks with a language tag.
- Links between documents are relative, with an anchor when they point at a section.

### Sentences

- Sentences are short, active and declarative, with one idea each. Steps use the imperative.
- Documentation never describes its audience.
- A thing has one name across all documents, such as work package, management site or experiment. The sites are called sites, never slides.
- Files, documentation and agent prompts never use the em dash, and use the colon only to introduce a list.
- Bold marks only the lead term of a numbered step, such as **Load.** Filler words, such as simply, just and very, do not appear.
- Documentation files use snake_case names.
