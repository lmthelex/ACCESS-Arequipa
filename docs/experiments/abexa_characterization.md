# Characterization of the Abexa telemetry platform

| Field | Value |
| --- | --- |
| Name | `abexa_characterization` |
| Status | Running |
| Code | `src/experiments/abexa_characterization/` |
| Data | `data/experiments/abexa_characterization/`, not tracked by git |

## Problem

A telemetry provider monitors the buses that operate in Arequipa through a commercial GPS fleet platform hosted on Abexa Cloud. The home page of the platform has one button per panel, eight in all, and some panels are not in production use. The platform labels the panels as modules. Each panel shows the data of the fleet through views, such as a live map, a route history or a report. This experiment identifies the data sources behind those panels, the attributes each source holds, whether each attribute is measured by the device or derived by the platform, and how position records behave over time.

The project reconstructs bus motion from GPS data to build the diesel baseline, so it needs the attributes that the device measures, at a known sampling rate, and not the values that the platform computes from them. Identifying the data sources before any bulk extraction avoids extracting the same data twice under different layouts, and avoids missing data that no panel displays in full.

The experiment answers which data sources feed the panels of the platform, and which attributes, provenance and timing each source has. The hypothesis is that the panels are different views over a small number of shared data sources.

### Data layout

The data folder of the experiment holds the credentials, the inputs and the outputs.

```text
data/experiments/abexa_characterization/
├── credentials.yaml       # Account used to log in to the platform
├── inputs/
│   ├── exports/           # Files exported from the panels, named <panel_name>_<export_name>.<extension>
│   ├── har/               # One HAR file per panel, named <panel_name>.har
│   └── panels.md          # Inventory of the panels of the platform
└── outputs/
    ├── field_classes.toml # Class of every field, confirmed by hand
    ├── report.md          # Data sources, fields, comparison between panels and timing
    └── validation.md      # Validation of every HAR file
```

Each panel has a unique name, `<panel_name>`, which is the code on its button in snake_case. Each export of a panel has a snake_case name, `<export_name>`, unique within its panel.

The `credentials.yaml` holds the account used to log in to the platform. No task reads it.

| Field | Content |
| --- | --- |
| `url` | Address of the login page of the platform |
| `user` | User name of the account |
| `password` | Password of the account |

### Data inputs

The only source is the web interface of the platform, reached with a user account of the telemetry provider. A written authorization from the provider grants read-only consultation and export, recording of the browser traffic, processing by an AI assistant, and a throttled extraction outside operating hours. It forbids changing any configuration or record, sending commands to vehicles or devices, sharing raw data, and using the data to evaluate drivers.

The experiment takes three inputs:

- One HAR file per panel in `inputs/har/`, recorded by the browser while a person uses the panel. Each file holds the requests that the panel sends and the responses it receives. The responses can carry vehicle identifiers, positions, speed, heading, timestamps, device signals such as ignition, report aggregates such as trips, stops and mileage, and driver assignments.
- The files that the panels export in `inputs/exports/`, such as report spreadsheets.
- The panel inventory in `inputs/panels.md`, a table with the number in the order of the home page, the button, the panel name, the status and the notes of every panel.

The responses can hold personal data, such as driver names, identity document numbers, phone numbers and user accounts. The credentials and all the data stay in the data folder of the experiment, which git ignores, so the repository never publishes them. The report replaces the values of personal fields with their type and pattern, and this document contains no personal data.

### Data outputs

The experiment generates three files in `outputs/`:

- `validation.md` states, for every HAR file, whether it passes, how many requests and data responses it holds, which response formats it holds, and how many WebSocket connections and messages it records. A HAR file fails when it is not a valid HAR file, when a response lacks its body, or when it keeps a cookie, an authorization header or a login credential. The tokens that the platform sends in addresses, headers, response bodies or WebSocket messages raise warnings, since every recording holds them.
- `report.md` holds the data sources found, the panels that use each one, the fields of every source with type, share of empty values and value pattern, the comparison between panels, the timing of position records, and the data sources and dispatch values that the scripts of the platform reference but no panel calls.
- `field_classes.toml` holds one entry per field found, with its data source, its class and a status that is proposed or confirmed. The analysis proposes a class from the name, the type and the values of the field, and leaves the class empty when no rule matches. It adds each new field and never overwrites an existing entry, so the classes confirmed by hand persist across runs. The file is TOML because the standard library of Python reads it and the experiment declares no dependencies.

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
4. Create `inputs/panels.md` with a table whose columns are number, button, panel name, status and notes, and list every panel of the home page in it, in the order of the home page.
5. Choose the pilot panel, preferably one in production use that shows positions over time.

### Phase 2. Pilot recording

1. Open a private window of a Chromium-based browser, such as Brave or Google Chrome, so extensions add no traffic and nothing persists. In Brave, the window is a private window without Tor.
2. Turn off the content blocker of the browser for the platform, such as Brave Shields, so the record holds every request of the platform.
3. Open the developer tools on the Network tab, and turn on Preserve log and Disable cache. Preserve log keeps the record across full page reloads and redirects.
4. Log in to the platform with the account in `credentials.yaml`. The home page shows one button per panel.
5. On the home page, clear the network log with the Clear network log button of the Network toolbar, so the record holds no login request and covers only the next panel.
6. Open the panel with its button. When the panel opens in a new tab, open the developer tools in that tab as in step 3, and reload the page.
7. Use every view of the panel. Load its data, open the detail views and tooltips, and change each filter once. When a view asks for a vehicle and a day, use the vehicle and the day of the pilot in every panel, so the analysis can match position records across panels. Skip every action that sends a command or saves a change, which the authorization forbids.
8. Save every export that the panel offers in `inputs/exports/` as `<panel_name>_<export_name>.<extension>`.
9. Export the record with the Export HAR (sanitized) button of the Network toolbar, which leaves out cookies and authorization headers, and save it as `inputs/har/<panel_name>.har`.
10. Set the status of the panel in `inputs/panels.md` to recorded.

### Phase 3. Tooling

1. Write `validate.py` in the code folder of the experiment, and register it as the Poe task `abexa_characterization_validate`. It reads every HAR file in `inputs/har/` and writes `outputs/validation.md`, with the content in [Data outputs](#data-outputs).
2. Run the validation task on the pilot HAR file. When it reports missing bodies or sensitive data, repeat phase 2.
3. Write `analyze.py` in the code folder of the experiment, and register it as the Poe task `abexa_characterization_analyze`. It takes the name of the panel from each file name, and processes the HAR files and the exports in the stages below.
   1. It discards static assets, such as images, styles, fonts and map tiles, and keeps the scripts for the reference scan.
   2. It groups the requests into data sources by method and path, with identifiers and dates replaced by placeholders, and with the dispatch parameter of server-rendered pages when there is one.
   3. It decodes JSON, XML, HTML tables, partial page updates, delimited text, exported files and WebSocket messages. In delimited text, it detects the separators of sections, records and columns. It turns an object keyed by identifiers or time ranges into a list of records.
   4. It infers the fields of every data source, with type, share of empty values, value pattern and timestamp format.
   5. It compares the panels. Panels that call the same data source share it. Position records from different sources are matched on vehicle and timestamp, and each pair of sources is classified as identical, subset, transformed, derived or independent.
   6. It measures the interval between consecutive position records of each vehicle, and the format and offset of the timestamps.
   7. It scans the scripts of the platform for references to data sources that no HAR file records, and for values of the dispatch parameters that no call uses.
   8. It hides the values of every secret, such as a token, of every field classed as personal or proposed as personal, and of every field that shares an identifying value with a hidden field. An identifying value is a number of six digits or more, a value of two words or more, or an email address, and never a date, a time or a decimal number. The report shows the type and the pattern of a hidden field, and shows an example value of any other field only when the example holds no word.
4. Run the analysis task on the pilot HAR file with `--panel <panel_name>`, and review the structure of the report.

### Phase 4. Full recording

1. Mark as skipped, with the reason, the panels that hold no data of the fleet.
2. Record every other panel with steps 5 to 10 of phase 2, starting from the home page each time.
3. Set the status of every panel that fails to record to failed, with the reason.
4. Run the validation task on all HAR files, and record again every panel that fails.

### Phase 5. Analysis and classification

1. Run the analysis task on all HAR files.
2. Review `outputs/field_classes.toml`. Confirm or correct the class of every proposed field, starting with the fields proposed as personal, fill the empty classes, and set its status to confirmed.
3. Run the analysis task again, so the report applies the confirmed classes.

### Phase 6. Results

1. Write the results section of this document from `outputs/report.md`, in generic terms and without data source paths.
2. Write the limitations and the conclusion, and set the status to concluded.

## Execution

The tasks run from the root of the repository, in the order of the table.

| Order | Command | Action |
| --- | --- | --- |
| 1 | `uv run poe abexa_characterization_validate` | Validates the HAR files and writes `outputs/validation.md`. It exits with an error when any HAR file fails, and not on warnings |
| 2 | `uv run poe abexa_characterization_analyze` | Analyzes the HAR files and the exports, updates `outputs/field_classes.toml` and writes `outputs/report.md`. It exits with an error when a value or a field name that the report shows holds a value of a hidden field as a whole token, and hides that value in the report |

Both tasks take the parameters below.

| Parameter | Meaning | Accepted values | Default |
| --- | --- | --- | --- |
| `--inputs` | Folder that holds `har/` and `exports/` | Path to a folder | `data/experiments/abexa_characterization/inputs` |
| `--outputs` | Folder where the task writes its files | Path to a folder | `data/experiments/abexa_characterization/outputs` |

The analysis task also takes the parameter below.

| Parameter | Meaning | Accepted values | Default |
| --- | --- | --- | --- |
| `--panel` | Restricts the analysis to the HAR file and the exports of one panel | A panel name | All panels |

Poe passes the parameters after the task name to the script.

```bash
uv run poe abexa_characterization_analyze --panel <panel_name>
```

## Results

This section holds the findings of the experiment, and is empty while the status is proposed or running.

## Limitations

The design of the experiment has the limitations below.

- A few vehicles and days reveal the structure of the data, not its quality over time. Sampling, gaps and retention across the fleet need a larger extraction.
- Only the data that the platform sends to the browser is visible. Data that stays on the server, such as the raw messages of the devices, is out of reach.
- Fields that no panel requests remain unknown, except those that the script reference scan reveals.
- Skipped panels, such as those out of production use, reveal no data sources.

This section also holds the limitations found during the execution.

## Conclusion

This section holds what the experiment shows and what it changes in the project, and is empty while the status is proposed or running.
