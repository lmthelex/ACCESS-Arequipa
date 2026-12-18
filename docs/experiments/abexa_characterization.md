# Characterization of the Abexa telemetry platform

| Field | Value |
| --- | --- |
| Name | `abexa_characterization` |
| Status | Running |
| Code | `src/experiments/abexa_characterization/` |
| Data | `data/experiments/abexa_characterization/`, not tracked by git |

## Problem

A telemetry provider monitors the buses that operate in Arequipa through a commercial GPS fleet platform hosted on Abexa Cloud. The home page of the platform opens eight modules, and each module groups several submodules, such as a live map, a replay of positions or a report. The data behind those modules is not characterized. Nothing states which modules hold which data, which attributes the devices measure, and which ones the platform derives.

The project reconstructs the trajectories of the buses from their positions. The position history of a bus mixes production time, in which the bus runs a trip of its route, with non-production time, such as runs between the garage and the terminals, waits at a terminal and moves between routes. The trajectories need both apart. Without a record of when each trip starts and ends, the split comes from an estimate on the positions, which adds a cleaning step with its own error.

The platform marks a bus as logged in and as in service, but how a bus logs in and how it gets the in-service mark are unknown. The detailed mileage submodule of T-GOA lists the trips of every bus, each with its start and, when the trip is completed, its end, which abstracts both marks. Its trips separate production time from non-production time only as far as they agree with the positions of the buses.

The experiment answers three questions:

- Which data does the platform hold, and which part of it do the devices measure?
- Which modules hold data that the project needs, and can that data be obtained without a browser?
- How far do the trips of the detailed mileage agree with the positions of the buses?

The experiment tests one hypothesis per question:

- Every attribute of the platform derives from the position records of the devices or from values that users of the platform set.
- An automated client that sends the same requests as the browser downloads the data of the useful modules.
- The trips of the detailed mileage are reliable. One GPS track backs each trip, the trips of a bus never overlap, every trip ends at a plausible time, and most of the active time of each GPS track falls within a trip.

The table below defines the terms that the document uses.

| Term | Meaning |
| --- | --- |
| Module | One of the eight sections that the home page of the platform opens, such as T-GOA or T-REG |
| Submodule | A view inside a module, such as the replay or the detailed mileage of T-GOA |
| GPS track | The position records of one device on one day, as the replay submodule of T-GOA returns them |
| Trip | One row of the detailed mileage submodule of T-GOA, with its bus, route, direction, status, start and end |
| Completed trip | A trip with a start and an end |
| Truncated trip | A trip with a start and no end |
| Production time | Time in which a bus runs a trip of its route |
| Non-production time | Any other time of a bus with its device on |

### Data layout

The data folder of the experiment follows [Data](../general/experiment_template.md#data). It holds the settings, the inputs and the outputs.

```text
data/experiments/abexa_characterization/
├── settings/
│   ├── credentials.yaml          # Account used to log in to the platform
│   └── platform.toml             # Details of the platform that the data tasks read
├── inputs/
│   ├── browser/                  # Files that a person saves from the browser
│   │   ├── exports/              # Files exported from the modules, named <module_name>_<export_name>.<extension>
│   │   ├── har/                  # HAR files, named <module_name>.har or <submodule_name>.har
│   │   └── modules.md            # Inventory of the modules of the platform
│   └── downloads/                # Replies that data_download saves, one folder per day
│       └── <yyyy-mm-dd>/
│           ├── control_points/   # Control points of each route, named route-<id>.json
│           ├── positions/        # GPS track of each device, named device-<id>.json
│           ├── trips/            # Trips of each route and status, named route-<id>_status-<id>.json
│           └── vehicles.json     # Vehicles of the fleet and their devices
└── outputs/
    ├── characterization.md       # Data useful for bus trajectories and its characteristics
    ├── data_consistency/         # Checks of the trips, as <days>.md, <days>.csv and <days>.png
    ├── data_download/            # Log of the downloads, as <days>.log
    ├── har_analyze/
    │   ├── field_classes.toml    # Class of every field
    │   └── report.md             # Data sources, fields, comparison between modules and timing
    └── har_validation/
        └── validation.md         # Validation of every HAR file
```

Each module has a unique name, `<module_name>`, which is the code on its button in snake_case. A submodule has a snake_case name, `<submodule_name>`, after its label. Each export of a module has a snake_case name, `<export_name>`, unique within its module. The name `<days>` is the day of a run, or its first and last days joined by an underscore, each as `yyyy-mm-dd`.

The `credentials.yaml` holds the account used to log in to the platform. The task `data_download` reads the user and the password from it.

| Field | Content |
| --- | --- |
| `url` | Address of the login page of the platform |
| `user` | User name of the account |
| `password` | Password of the account |

The `platform.toml` holds every detail of the platform that the tasks `data_download` and `data_consistency` need, so their code holds none.

| Table | Content |
| --- | --- |
| `window` | Time zone, and the hours in which a download runs |
| `client` | Pause between two requests, timeout, and headers of every request |
| `login` | Steps of the login, each with its address, its form and the pattern that shows a refusal |
| `parts` | Parts of a download, each with the pages it opens and the requests it sends for every day |
| `fields` | Names of the fields that `data_consistency` reads |

### Data inputs

The only source is the web interface of the platform, reached with a user account of the telemetry provider. A written authorization from the provider grants read-only consultation and export, recording of the browser traffic, processing by an AI assistant, and a throttled extraction outside operating hours. It forbids changing any configuration or record, sending commands to vehicles or devices, sharing raw data, and using the data to evaluate drivers.

The experiment takes the inputs below.

| Input | Folder | Content |
| --- | --- | --- |
| HAR files | `inputs/browser/har/` | The requests that a module or a submodule sends while a person uses it, and the responses it receives. The responses carry vehicle identifiers, positions, speed, timestamps, report aggregates such as trips, stops and mileage, registries of vehicles, routes and stops, and driver assignments |
| Exports | `inputs/browser/exports/` | The files that the modules export, such as report spreadsheets |
| Module inventory | `inputs/browser/modules.md` | A table with the number in the order of the home page, the button, the module name, the status and the notes of every module |
| Trips | `inputs/downloads/<yyyy-mm-dd>/trips/` | The trips of each route and status on one day, with bus number, plate, route, direction, start, end, scheduled and traveled km, device, and the name of the concession holder |
| GPS tracks | `inputs/downloads/<yyyy-mm-dd>/positions/` | The position records of each device on one day, with time, coordinates, speed, route, service number, record status, reporting interval, battery level, accuracy, and the names of the driver and of the owner |
| Control points | `inputs/downloads/<yyyy-mm-dd>/control_points/` | The control points of each route, with direction, type, coordinates and radius. The terminals are the control points of the terminal type |
| Vehicles | `inputs/downloads/<yyyy-mm-dd>/vehicles.json` | The vehicles of the fleet, with bus number, plate and device |

The inputs hold personal data, such as the names of drivers, owners and concession holders, identity document numbers, phone numbers and user accounts. The credentials and all the data stay in the data folder of the experiment, which git ignores, so the repository never publishes them. The tasks never print a name. The report replaces the values of personal fields with their type and pattern, the dashboard identifies a bus by its number and plate, and this document contains no personal data.

### Data outputs

The experiment generates the files below in `outputs/`:

- `har_validation/validation.md` states, for every HAR file, whether it passes, how many requests and data responses it holds, which response formats it holds, and how many WebSocket connections and messages it records. A HAR file fails when it is not a valid HAR file, when a response lacks its body, or when it keeps a cookie, an authorization header or a login credential. The tokens that the platform sends in addresses, headers, response bodies or WebSocket messages raise warnings, since every recording holds them.
- `har_analyze/report.md` holds the data sources found, the modules that use each one, the fields of every source with type, share of empty values and value pattern, the comparison between modules, the timing of position records, and the data sources and dispatch values that the scripts of the platform reference but no module calls.
- `har_analyze/field_classes.toml` holds one entry per field found, with its data source, its class and a status that is proposed or confirmed. The analysis proposes a class from the name, the type and the values of the field, and leaves the class empty when no rule matches. It adds each new field and never overwrites an existing entry, so the confirmed classes persist across runs. The file is TOML because the standard library of Python reads it.
- `characterization.md` answers which data of the platform serves to reconstruct the spatio-temporal trajectories of the buses, and which characteristics that data has. It names the data sources and their parameters, so it stays in the data folder.
- `data_download/<days>.log` holds the events of every run of the download over those days, with their time, such as the opening of each session, the progress, the failed replies and the counts of saved and kept replies. A rerun appends its events.
- `data_consistency/<days>.md` holds the result of each check of the trips over the days, with the trips or GPS tracks that fail it.
- `data_consistency/<days>.csv` holds one row per trip, with its bus, route, direction, status, start, end, GPS tracks and excess time.
- `data_consistency/<days>.png` is a dashboard of the checks, drawn with matplotlib, with the four parts in the table below.

| Part | Content | Expected result |
| --- | --- | --- |
| Trips with many GPS tracks | A table of the trips that two or more GPS tracks back, with bus number, plate, route, day and GPS tracks | Empty |
| Overlapping trips | A table with one row per group of trips of the same bus that overlap | Empty |
| Excess trip time | A box plot of the duration of every trip minus the median duration of the completed trips of its route and direction | Values close to zero, with few outliers |
| Km outside trips | A box plot of the km that each GPS track covers outside every completed trip | Values close to zero |

The table below lists the classes of the fields.

| Class | Meaning |
| --- | --- |
| `measured` | A value that the device measures, such as position, speed or ignition |
| `derived` | A value that the platform computes from other values, such as mileage or trip duration |
| `configuration` | A value that a user of the platform sets, such as a geofence or a vehicle label |
| `identifier` | A key that links records, such as the identifier of a vehicle or a device |
| `personal` | A value that identifies a person, such as a driver name or a phone number |

## Planification

The experiment runs in three phases, one per question.

In phase 1, a person opens every module while the browser records its network traffic, and two tasks analyze the recordings offline. The recordings hold what the platform sends to the browser, including fields that no module displays, so they reveal the data sources directly. The modules and their exports show only the values that the platform displays, after its processing. An automated browser reaches the same traffic, but it can trigger commands that change records, which the authorization forbids. A person who decides every click keeps the access read-only without extra tooling.

In phase 2, a person reviews the modules, since the value of a field depends on the needs of the project and not on its structure. An automated client then downloads the trips and the GPS tracks. Exporting them by hand takes one query per device and day, more than a hundred per day of the fleet. The client sends only the read requests that its settings list, waits between two requests and runs outside operating hours, which the authorization allows.

In phase 3, a task compares the trips with the GPS tracks over the largest range of days that the platform keeps. The platform appears to keep a short range of days, and failures that are rare in one day appear only over many days.

### Phase 1. Characterization of the modules

#### Subphase 1.1. Preparation

1. Set the status of this document to running.
2. Create `settings/credentials.yaml` in the data folder of the experiment, readable only by its owner, with the fields in [Data layout](#data-layout).
3. Create `inputs/browser/modules.md` with a table whose columns are number, button, module name, status and notes, and list every module of the home page in it, in its order.
4. Choose the pilot module, preferably one in production use that shows positions over time.

#### Subphase 1.2. Pilot recording

1. Record the pilot module in a private window of a Chromium-based browser, with the content blocker off, and with Preserve log and Disable cache on. Clear the network log on the home page, so the recording covers the module only.
2. Use every submodule of the module. Load its data, open the detail views and tooltips, and change each filter once. Use the vehicle and the day of the pilot in every module, so the analysis can match position records across modules. Skip every action that sends a command or saves a change.
3. Save every export of the module in `inputs/browser/exports/`, and the sanitized HAR file as `inputs/browser/har/<module_name>.har`.
4. Set the status of the module in `inputs/browser/modules.md` to recorded.

#### Subphase 1.3. Tooling

1. Write the task `har_validation`, and register it as the Poe task `abexa_characterization_har_validation`. It reads every HAR file in `inputs/browser/har/` and writes `outputs/har_validation/validation.md`.
2. Run the validation on the pilot HAR file, and repeat subphase 1.2 when it fails.
3. Write the task `har_analyze`, and register it as the Poe task `abexa_characterization_har_analyze`. It takes the name of the module from each file name, and runs the stages below.
   1. It discards static assets, and keeps the scripts of the platform for the reference scan.
   2. It groups the requests into data sources by method and path, with identifiers and dates replaced by placeholders.
   3. It decodes JSON, XML, HTML tables, partial page updates, delimited text, exported files and WebSocket messages.
   4. It infers the fields of every data source, with type, share of empty values, value pattern and timestamp format.
   5. It compares the modules, and classifies each pair of position sources as identical, subset, transformed, derived or independent.
   6. It measures the interval between consecutive position records of each vehicle, and the format and offset of the timestamps.
   7. It scans the scripts of the platform for data sources that no HAR file records.
   8. It hides the values of every secret, of every personal field, and of every field that shares an identifying value with a hidden field.
4. Run the analysis on the pilot HAR file with `--module <module_name>`, and review the structure of the report.

#### Subphase 1.4. Full recording

1. Set the status of the modules that hold no data of the fleet to skipped, with the reason.
2. Record every other module as in subphase 1.2, starting from the home page each time.
3. Run the validation on all HAR files, record again every module that fails, and set the status of a module that fails again to failed, with the reason.

#### Subphase 1.5. Analysis and classification

1. Run the analysis on all HAR files.
2. Review `outputs/har_analyze/field_classes.toml`. Confirm or correct the proposed class of every field, starting with the fields proposed as personal, and fill the empty classes.
3. Run the analysis again, so the report applies the confirmed classes.
4. Write `outputs/characterization.md` from the report and the HAR files, with the data useful for bus trajectories and its characteristics.

### Phase 2. Selection of the modules

#### Subphase 2.1. Review of the modules

1. Open every recorded module and its submodules, and compare what they show with the report and with `outputs/characterization.md`.
2. Select the modules whose data the project needs, and write the reason of each decision in the notes of `inputs/browser/modules.md`.
3. In T-GOA, review the submodules that mark buses as logged in and as in service, and the detailed mileage, which lists the trips with their start and end.

#### Subphase 2.2. Recording of the trips and the GPS tracks

1. Record the detailed mileage and the replay submodules of T-GOA for one bus and one day, and save each HAR file as `inputs/browser/har/<submodule_name>.har`, with its exports.
2. Run the validation and the analysis on both HAR files, and find the requests behind the trips and the GPS tracks.
3. Compare the trips of the bus with its GPS track by sight, on the replay map.

#### Subphase 2.3. Automated download

1. Record the login of the platform and the opening of T-GOA, find the steps of the session, and delete the recordings, since they hold the password.
2. Write `settings/platform.toml`, readable only by its owner, with the tables in [Data layout](#data-layout).
3. Write the task `data_download`, and register it as the Poe task `abexa_characterization_data_download`. For each part of the settings, it logs in, opens the pages of the part, and saves the reply of every request for every day in `inputs/downloads/<yyyy-mm-dd>/`. It sends only the requests that the settings list, refuses any request that looks like a write, waits between two requests, accepts only days that are over, and runs only inside the hours of the settings. It skips every reply that is already saved, so a rerun goes on where the last run stopped.
4. Run the download with `--check` on one day, which saves one reply of each request at any hour, and review the replies.
5. Download one full day.
6. Write the task `data_consistency`, and register it as the Poe task `abexa_characterization_data_consistency`. It compares the trips of the downloaded days with the GPS tracks of their devices.
7. Run the comparison on the downloaded day.

### Phase 3. Reliability of the trips

#### Subphase 3.1. Download of the range

1. In the detailed mileage of T-GOA, find the oldest day that still returns trips.
2. Run the download from that day to the last day that is over, inside the allowed hours. Run it again on the next nights until the log shows every reply saved.

#### Subphase 3.2. Checks of the trips

1. Add matplotlib to the dependencies of the experiments in `pyproject.toml`.
2. Extend the task `data_consistency` with the checks in the table below, and with the dashboard in [Data outputs](#data-outputs).
3. Run the task on the whole range, and review the dashboard.
4. Write the results of phase 3, the limitations and the conclusion, and set the status of this document to concluded.

| Check | Rule | Failures listed |
| --- | --- | --- |
| Single GPS track | Each trip has one GPS track behind it, the track of the device that the trip names, with records between the start and the end of the trip. One GPS track can back many trips | Trips without a GPS track, and trips with two or more |
| No overlap | No two trips of the same bus share any time | Groups of overlapping trips |
| Plausible end | The excess time of a trip, its duration minus the median duration of the completed trips of its route and direction, stays below the upper whisker of the box plot, 1.5 times the interquartile range above the third quartile. A truncated trip has no end, so it fails | Trips above the whisker, and truncated trips |
| Time within trips | More than half of the active time of each GPS track of a bus with trips on that day falls within its completed trips. The active time sums the intervals between consecutive records that lie at most 5 min apart, which leaves out the hours in which a stopped device reports every 30 min | GPS tracks at or below half |

## Execution

The tasks run from the root of the repository, in the order of the table.

| Order | Command | Action |
| --- | --- | --- |
| 1 | `uv run poe abexa_characterization_har_validation` | Validates the HAR files and writes `outputs/har_validation/validation.md`. It exits with an error when any HAR file fails, and not on warnings |
| 2 | `uv run poe abexa_characterization_har_analyze` | Analyzes the HAR files and the exports, updates `outputs/har_analyze/field_classes.toml` and writes `outputs/har_analyze/report.md`. It exits with an error when a value or a field name that the report shows holds a value of a hidden field as a whole token, and hides that value in the report |
| 3 | `uv run poe abexa_characterization_data_download` | Downloads the trips, the GPS tracks, the control points and the vehicles of the days asked, and appends its log to `outputs/data_download/<days>.log`. It exits with an error outside the allowed hours, for a day that is not over, and after five failed replies in a row |
| 4 | `uv run poe abexa_characterization_data_consistency` | Checks the trips of the days asked against their GPS tracks, and writes `outputs/data_consistency/<days>.md` and `<days>.csv` |

The tasks `har_validation` and `har_analyze` take the parameters below.

| Parameter | Meaning | Accepted values | Default |
| --- | --- | --- | --- |
| `--inputs` | Folder that holds `har/` and `exports/` | Path to a folder | `data/experiments/abexa_characterization/inputs/browser` |
| `--outputs` | Folder where the task writes its files | Path to a folder | The folder of the task in `data/experiments/abexa_characterization/outputs/` |
| `--module` | Restricts the analysis to the HAR file and the exports of one module, in `har_analyze` only | A module name | All modules |

The tasks `data_download` and `data_consistency` take the parameters below. Each needs either `--day` or `--range`.

| Parameter | Meaning | Accepted values | Default |
| --- | --- | --- | --- |
| `--day` | One day | A date as `yyyy-mm-dd` | None |
| `--range` | First and last day, both included | Two dates as `yyyy-mm-dd` | None |
| `--downloads` | Folder of the downloads, one folder per day | Path to a folder | `data/experiments/abexa_characterization/inputs/downloads` |
| `--settings` | Details of the platform | Path to a TOML file | `data/experiments/abexa_characterization/settings/platform.toml` |
| `--outputs` | Folder where the task writes its files | Path to a folder | The folder of the task in `data/experiments/abexa_characterization/outputs/` |
| `--credentials` | Account of the platform, in `data_download` only | Path to a YAML file | `data/experiments/abexa_characterization/settings/credentials.yaml` |
| `--check` | Saves one reply of each request of the first day, at any hour, in `data_download` only | A flag | Off |

Poe passes the parameters after the task name to the script.

```bash
uv run poe abexa_characterization_har_analyze --module <module_name>
uv run poe abexa_characterization_data_download --range <first_day> <last_day>
uv run poe abexa_characterization_data_consistency --range <first_day> <last_day>
```

## Results

### Phase 1

The recordings cover three of the eight modules during one afternoon, between 16:27 and 16:52 local time. The other five modules are skipped, since they hold no data useful to the project. All three HAR files pass the validation.

| Module | Role | Requests | Data responses | WebSocket messages |
| --- | --- | --- | --- | --- |
| T-GOA | Fleet monitoring, replay and reports | 3,409 | 369 | 541 |
| T-REC | Dispatch of departures | 684 | 104 | 55 |
| T-REG | Registry of vehicles, devices, routes and stops | 1,673 | 259 | 74 |

The analysis finds 325 data sources with 2,826 fields. After the review of subphase 1.5, 49 fields are measured, 822 derived, 1,217 configuration, 475 identifier and 263 personal. Modules share 26 data sources. The monitoring module calls 22 data sources of the dispatch module, the monitoring and registry modules share 3, and one WebSocket feeds all three modules.

The hypothesis of phase 1 holds. Every measured field belongs to the position records of the devices, and no module holds an engine, fuel or ignition signal. Every other field is derived from those records, or holds a value that users of the platform set, such as registries, identifiers and personal data.

#### Data useful for trajectories

Five groups of data serve to reconstruct the spatio-temporal trajectories of the buses.

| Group | Content | Use |
| --- | --- | --- |
| Position history | Records of one vehicle, or of a list of vehicles, within a time window, with time, coordinates, speed, route, service number, record status, accuracy and battery level | Main source of the trajectories |
| Live positions | A stream with one record per vehicle about every 10 s, and snapshots of the latest position of every vehicle of a route | Continuous collection and check of latency |
| Vehicles and devices | 384 vehicles with class, brand, model, year, fuel, gross and curb mass, dimensions, axles and seats, 269 devices with type, model and app version, and the assignment of devices to vehicles | Link between positions and vehicles, and parameters of the vehicle model |
| Network geometry | 8 routes in 16 directions with polylines and corridor polygons, 191 control points with radius and order, and 11,030 stops | Map matching and segmentation |
| Trips | Departures with scheduled and actual times at every control point, and trips and kilometers per vehicle and day | Segmentation into trips and validation |

#### Characteristics of the position data

The history and live services return the same records. Where two services hold the same vehicle and time, the positions are equal.

| Characteristic | Value |
| --- | --- |
| Device | Budget Android smartphones that run the app of the platform, powered by the vehicle, in 269 of 271 devices |
| Sampling | Median interval of 8 to 10 s, and 99% of the intervals of the history at 10 s or less |
| Gaps | Intervals over 60 s are 0.3% of the intervals and 29% to 36% of the covered time, mostly while the vehicle stands still |
| Coordinates | Decimal degrees with 5 decimals, about 1 m, and one history service swaps latitude and longitude |
| Time | Local time, UTC-5, without offset, to the second, in day, month and year order |
| Latency | The newest records reach the browser within seconds of their time |
| Speed | Kilometers per hour from the device, with a correlation of 0.94 and a median difference of 2 km/h with the speed implied by consecutive positions, and 31% of the records at zero |
| Heading | Empty in the history, and a compass point in the live snapshots |
| Accuracy | A value with median 1.9 and an undocumented unit, in the history of one vehicle only |
| Record status | Records sent live, and records recovered after a loss of connection, 0.1% of the history |
| Reporting interval | A configured interval of 8 s, and of 1,800 s on stationary records only |
| Integrity | No duplicate times and no records out of order within one response |
| Volume | About 3,000 records and 1.4 MB per vehicle and day, about 400 bytes per record |
| Query limit | The replay submodule limits a query to 7 days |
| Fleet | 142 vehicles of 6 routes in the monitoring module, of which 71 to 86 report during the recording |
| Not available | Altitude, ignition, odometer, fuel, engine signals and satellites |

### Phase 2

The review selects two modules. T-GOA holds everything related to the positions, such as the live map, the replay, the trips and the mileage. T-REG holds the registries of the route definitions, of the vehicles, and of the stops of each route. T-REC is left out.

How a bus logs in and how it gets the in-service mark remain unknown. The detailed mileage of T-GOA gives, for every bus, route and day, the trips with their direction, start, end and traveled km, and a status of completed or truncated. For the pilot bus and day, its 8 trips match the GPS track on the replay map.

The hypothesis of phase 2 holds. The task `data_download` logs in with the account of the experiment, opens the pages of T-GOA, and downloads the trips, the GPS tracks, the control points and the vehicles of a day without a browser. The download of one full day saves 157 replies, about 230 MB, with no failed reply.

The comparison of that day gives the first measures of the reliability of the trips, in the table below.

| Measure | Value |
| --- | --- |
| Trips | 806 completed trips of 111 buses on 6 routes, and 17 truncated trips |
| Buses with trips on more than one route | 64 of 111 |
| Completed trips that pass every check of the comparison | 85% |
| Departure from the origin terminal against the start | Median 0.4 min late, and 80% of the trips between 0.8 min early and 1.6 min late |
| Arrival at the destination terminal against the end | Median 0.0 min, and 80% of the trips between 0.7 min early and 0.7 min late |
| GPS km against the km of the trip | Median 100.3% |
| GPS km within completed trips | 93.5% |
| Trips that end between 02:30 and 02:31 of the next day | 28, 3.5%, none with an arrival at the destination terminal in its GPS track |
| GPS km outside every completed trip | 466 km before the first or after the last trip of a bus, 304 km between trips, 143 km after the start of a truncated trip, and 9 km of buses without trips |

The service number of the position records marks the working day of a bus, not its trips. It is set in 99.98% of the records within completed trips, and in 94.5% of the moving records outside them.

## Limitations

The design of the experiment has the limitations below.

- Only the data that the platform sends to the browser is visible. Data that stays on the server, such as the raw messages of the devices, is out of reach.
- Fields that no module requests remain unknown, except those that the script reference scan reveals.
- Skipped modules, such as those out of production use, reveal no data sources.
- The checks of phase 3 measure how far the trips agree with the GPS tracks, not the rules by which the platform logs a bus in, marks it as in service, or opens and closes a trip.
- Phase 3 covers only the days that the platform keeps.

The execution adds the limitations below.

- The live stream holds less than one minute of messages, so its continuity over hours is unmeasured.
- Whether the time of a position record is the time of the device or of the server is unknown.
- The review of subphase 1.5 applies rules on names, position series and value shapes, run by an AI assistant, instead of a person who checks each of the 2,826 fields. Unnamed columns of delimited text take their class from the shape of their values.
- A download of one day misses the trips of the day before that end after midnight, and the records after midnight of the trips that end on the next day.

## Conclusion

The platform records bus positions from smartphones every 8 to 10 s, with the speed of the device, in local time. A history service returns these records per vehicle or per list of vehicles, for a time window of up to seven days, and it is the source of the trajectories of the project. The vehicle registry gives the class, fuel, mass and dimensions of every vehicle, the network geometry gives routes, control points and stops, and the trip records give the departures and passages that split a trajectory into trips. The platform measures no engine or fuel signal, so the diesel baseline relies on the reconstructed motion and on the vehicle registry.

T-GOA and T-REG hold the data that the project needs, and an automated client downloads it without a browser, throttled and outside operating hours as the authorization requires. On the day downloaded, the completed trips start and end within about a minute of the GPS tracks and cover 93.5% of the GPS km, so they separate most production time from non-production time. The last trip of a bus can end at a closing time instead of at its arrival, truncated trips have no end, and part of the movement of the buses falls outside every trip. Phase 3 measures how often these cases occur over the days that the platform keeps.
