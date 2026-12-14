# ACCESS-Arequipa

Digital Twin for Public Transport Fleet Electrification in Arequipa

## Project overview

This project aims to develop a digital twin of a public transportation bus fleet in Arequipa-Peru, to support the transition from conventional diesel-powered vehicles to zero-emission transportation technologies.

The digital twin will replicate the real-world operating conditions of a diesel bus fleet, using historical and monitored operational data as the foundation for a simulation environment based on Eclipse SUMO.

## General documentation index

The documents that apply to the whole repository are in `docs/general`.

| Document | Content |
|----------|---------|
| [repository_layout.md](docs/general/repository_layout.md) | The folder layout of the repository, from the top level to the inside of each folder |
| [experiment_template.md](docs/general/experiment_template.md) | The template of the experiment documents, its sections, and how the scripts of an experiment run |

## Management site index

The management site lives in `sites/management`. It opens on a welcome page that leads to the management documentation at `/management/`, with the tabs Methodology, Generalities, WBS and Schedule. Its documentation is in `docs/sites`.

| Document | Content |
|----------|---------|
| [installation.md](docs/sites/installation.md) | Installs the tools on Linux and Windows and sets the environment variables |
| [tech_stack.md](docs/sites/tech_stack.md) | The tools of the site, the commands to run, build and test it, and how the pieces fit |
| [deploy.md](docs/sites/deploy.md) | How the site is checked, built and published on GitHub Pages, and the `SITE_BASE` variable |
| [data_files.md](docs/sites/data_files.md) | The YAML files in `data/management`, their fields and the validation rules |
| [coding_standards.md](docs/sites/coding_standards.md) | The rules for the code of the site |
