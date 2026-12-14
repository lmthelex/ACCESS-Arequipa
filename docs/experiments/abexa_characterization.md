# Characterization of the Abexa telemetry platform

| Field | Value |
| --- | --- |
| Name | `abexa_characterization` |
| Status | Proposed |
| Code | `src/experiments/abexa_characterization/` |
| Data | `data/experiments/abexa_characterization/`, not tracked by git |

## Problem

A telemetry provider monitors the buses that operate in Arequipa through a commercial GPS fleet platform hosted on Abexa Cloud. The platform shows its data through many panels, such as live maps, route histories and reports. This experiment identifies the data sources behind those panels, the attributes each source holds, whether each attribute is measured by the device or derived by the platform, and how position records behave over time.

The project reconstructs bus motion from GPS data to build the diesel baseline, so it needs the attributes that the device measures, at a known sampling rate, and not the values that the platform computes from them. Identifying the data sources before any bulk extraction avoids extracting the same data twice under different layouts, and avoids missing data that no panel displays in full.

The experiment answers which data sources feed the panels of the platform, and which attributes, provenance and timing each source has. The hypothesis is that the panels are different views over a small number of shared data sources.

### Data layout

The data folder of the experiment holds the credentials, the inputs and the outputs.

```text
data/experiments/abexa_characterization/
├── credentials.yaml       # Account used to log in to the platform
├── inputs/
│   ├── exports/           # Files exported from the panels, named <panel_name>.<extension>
│   ├── har/               # One HAR file per panel, named <panel_name>.har
│   └── panels.md          # Inventory of the menu entries of the platform
└── outputs/
    ├── field_classes.yaml # Class of every field, confirmed by hand
    ├── report.md          # Data sources, fields, comparison between panels and timing
    └── validation.md      # Validation of every HAR file
```

The `credentials.yaml` holds the account used to log in to the platform. No task reads it.

| Field | Content |
| --- | --- |
| `url` | Address of the login page of the platform |
| `user` | User name of the account |
| `password` | Password of the account |

### Data inputs

The only source is the web interface of the platform, reached with a user account of the telemetry provider. A written authorization from the provider grants read-only consultation and export, recording of the browser traffic, processing by an AI assistant, and a throttled extraction outside operating hours. It forbids changing any configuration or record, sending commands to vehicles or devices, sharing raw data, and using the data to evaluate drivers.

The experiment takes three inputs:

- One HAR file per panel in `inputs/har/`, recorded by the browser while the panel loads. Each file holds the requests that the panel sends and the responses it receives. The responses can carry vehicle identifiers, positions, speed, heading, timestamps, device signals such as ignition, report aggregates such as trips, stops and mileage, and driver assignments.
- The files that the panels export in `inputs/exports/`, such as report spreadsheets.
- The panel inventory in `inputs/panels.md`, a table with the number, menu path, HAR file, status and notes of every menu entry of the platform.

The responses can hold personal data, such as driver names, identity document numbers, phone numbers and user accounts. The credentials and all the data stay in the data folder of the experiment, which git ignores, so the repository never publishes them. The report replaces the values of personal fields with their type and pattern, and this document contains no personal data.

### Data outputs

The experiment generates three files in `outputs/`:

- `validation.md` states, for every HAR file, whether it is a valid HAR file, whether the responses keep their bodies, whether any cookie, authorization header or credential field remains, which response formats it holds, and how many WebSocket messages it records.
- `report.md` holds the data sources found, the panels that use each one, the fields of every source with type, share of empty values and value pattern, the comparison between panels, the timing of position records, and the data sources that the scripts of the platform reference but no panel calls.
- `field_classes.yaml` holds one entry per field found, with its data source, its class and a status that is proposed or confirmed. The analysis adds each new field with a proposed class and never overwrites an existing entry, so the classes confirmed by hand persist across runs.

The table below lists the classes of the fields.

| Class | Meaning |
| --- | --- |
| `measured` | A value that the device measures, such as position, speed or ignition |
| `derived` | A value that the platform computes from other values, such as mileage or trip duration |
| `configuration` | A value that a user of the platform sets, such as a geofence or a vehicle label |
| `identifier` | A key that links records, such as the identifier of a vehicle or a device |
| `personal` | A value that identifies a person, such as a driver name or a phone number |

## Planification

A person opens every panel of the platform while the browser records its network traffic, and two tasks analyze the recordings offline. The recordings hold what the platform sends to the browser, including fields that no panel displays, so they reveal the data sources directly. The panels and their exports show only the values that the platform displays, after its processing. An automated browser reaches the same traffic, but it can trigger commands that change records, which the authorization forbids. A person who decides every click keeps the access read-only without extra tooling.

### Phase 1. Preparation

1. Set the status of this document to running.
2. Create `credentials.yaml` in the data folder of the experiment, with the fields in [Data layout](#data-layout).
3. Create the folders `inputs/exports/`, `inputs/har/` and `outputs/` in the data folder of the experiment.
4. Create `inputs/panels.md` with a table whose columns are number, menu path, HAR file, status and notes.
5. Choose one vehicle and one service day with complete operation. Every recording uses them.

### Phase 2. Pilot recording

1. Open a private window of Google Chrome, so extensions add no traffic and nothing persists.
2. Open the developer tools on the Network tab, and turn on Preserve log and Disable cache. Preserve log keeps the record across full page reloads.
3. Log in to the platform with the account in `credentials.yaml`.
4. Clear the network log, so the record holds no login request and covers only the next panel.
5. Open a panel that shows positions over time, such as the route history.
6. Select the vehicle and the service day, load the data, open the detail views and tooltips, and change one filter once.
7. Export the record with Export HAR (sanitized), which leaves out cookies and authorization headers, and save it as `inputs/har/01_<panel>.har`.
8. Add the panel to `inputs/panels.md`.

### Phase 3. Tooling

1. Write `validate.py` in the code folder of the experiment, and register it as the Poe task `abexa_characterization_validate`. It reads every HAR file in `inputs/har/` and writes `outputs/validation.md`, with the content in [Data outputs](#data-outputs).
2. Run the validation task on the pilot HAR file. When it reports missing bodies or sensitive data, repeat phase 2.
3. Write `analyze.py` in the code folder of the experiment, and register it as the Poe task `abexa_characterization_analyze`. It takes the number and name of the panel from each file name, and processes the HAR files and the exports in the stages below.
   1. It discards static assets, such as images, styles, fonts and map tiles, and keeps the scripts for the reference scan.
   2. It groups the requests into data sources by method and path, with identifiers and dates replaced by placeholders, and with the dispatch parameter of server-rendered pages when there is one.
   3. It decodes JSON, XML, HTML tables, partial page updates, exported files and WebSocket messages.
   4. It infers the fields of every data source, with type, share of empty values, value pattern and timestamp format.
   5. It compares the panels. Panels that call the same data source share it. Position records from different sources are matched on vehicle and timestamp, and each pair of sources is classified as identical, subset, transformed, derived or independent.
   6. It measures the interval between consecutive position records of the vehicle, and the format and offset of the timestamps.
   7. It scans the scripts of the platform for references to data sources that no HAR file records.
   8. It replaces the value of every field classed as personal, or that looks personal by name or value pattern, with its type and pattern.
4. Run the analysis task on the pilot HAR file with `--panel 01`, and review the structure of the report.

### Phase 4. Full recording

1. List every menu entry of the platform in `inputs/panels.md` with its menu path, before recording any other panel.
2. Mark the command panels, and the configuration panels that only hold forms, as skipped, with the reason.
3. Record every other entry with steps 4 to 8 of phase 2, opening the entry at step 5 and numbering the files in menu order. The pilot HAR file takes the number of its entry.
4. When a panel offers an export, save the exported file in `inputs/exports/` with the number and name of its panel.
5. Set the status of every entry to recorded, skipped or failed, with the reason for the last two.
6. Run the validation task on all HAR files, and record again every panel that fails.

### Phase 5. Analysis and classification

1. Run the analysis task on all HAR files.
2. Review `outputs/field_classes.yaml`. Confirm or correct the class of every proposed field, starting with the fields proposed as personal, and set its status to confirmed.
3. Run the analysis task again, so the report applies the confirmed classes.

### Phase 6. Results

1. Write the results section of this document from `outputs/report.md`, in generic terms and without data source paths.
2. Write the limitations and the conclusion, and set the status to concluded.

## Execution

The tasks run from the root of the repository, in the order of the table.

| Order | Command | Action |
| --- | --- | --- |
| 1 | `uv run poe abexa_characterization_validate` | Validates the HAR files and writes `outputs/validation.md`. It exits with an error when any HAR file fails |
| 2 | `uv run poe abexa_characterization_analyze` | Analyzes the HAR files and the exports, updates `outputs/field_classes.yaml` and writes `outputs/report.md`. It exits with an error when the report contains a value of a field classed as personal |

Both tasks take the parameters below.

| Parameter | Meaning | Accepted values | Default |
| --- | --- | --- | --- |
| `--inputs` | Folder that holds `har/` and `exports/` | Path to a folder | `data/experiments/abexa_characterization/inputs` |
| `--outputs` | Folder where the task writes its files | Path to a folder | `data/experiments/abexa_characterization/outputs` |

The analysis task also takes the parameter below.

| Parameter | Meaning | Accepted values | Default |
| --- | --- | --- | --- |
| `--panel` | Restricts the analysis to the HAR files and exports whose name starts with this number | Two-digit panel number | All panels |

Poe passes the parameters after the task name to the script.

```bash
uv run poe abexa_characterization_analyze --panel 01
```

## Results

This section holds the findings of the experiment, and is empty while the status is proposed or running.

## Limitations

The design of the experiment has the limitations below.

- One vehicle and one service day reveal the structure of the data, not its quality over time. Sampling, gaps and retention across the fleet need a larger extraction.
- Only the data that the platform sends to the browser is visible. Data that stays on the server, such as the raw messages of the devices, is out of reach.
- Fields that no panel requests remain unknown, except those that the script reference scan reveals.

This section also holds the limitations found during the execution.

## Conclusion

This section holds what the experiment shows and what it changes in the project, and is empty while the status is proposed or running.
