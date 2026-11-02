# strands-viz design

Record and visualize Strands Agents multi-agent workflows.

## Goal

`pip install strands-viz`, add one plugin to a `Graph` or `Swarm`, run `strands-viz serve`, and watch the workflow in the browser.

## Decisions

- **Events:** one standard schema (pydantic models in `src/strands_viz/models/events.py`, version 1). A Strands plugin emits it from hooks. The viewer and server never import the user's agent code or know which model is used.
- **Storage:** one JSONL file per run, `.strands-viz/runs/<run_id>.jsonl`, inside the project. The first line is `run_started` with the topology. Override the folder with `STRANDS_VIZ_DIR`: a path named `.strands-viz` is used as is, any other path is a project and gets `<path>/.strands-viz/`. Folders are `0700`, files `0600`, and `.strands-viz/.gitignore` (`*`) is created when missing. Text values longer than `max_chars` (default 20,000) are cut with a marker.
- **Viewer:** live runs (tail the file) and history (reopen past runs from the folder).
- **Patterns:** Graph and Swarm. Graph topology is read up front. Swarm edges are drawn as `handoff` events arrive.
- **Node panel (click a box):** input and output text, tool calls, errors, timing, tokens and model, upstream and downstream dependencies, edge conditions.

## Parts and status

| Part | Status |
| --- | --- |
| Plugin, event schema, JSONL writer (`src/strands_viz`) | Done, tested (`tests/`) |
| Server: list runs, read a run, tail a live run (SSE), `strands-viz serve` (`serve/`, `cli.py`) | Done, tested (`tests/serve/`, `test_app.py`, `test_cli.py`) |
| Frontend (`frontend/`): run list, graph that grows with Swarm handoffs, node panel, event log, stuck detection | Built, 15 tests, checked against the live API through the Vite proxy. Not yet looked at in a browser. |
| Docker: `docker-compose.yml` with two services, both built from GitHub: `api` (`Dockerfile` at the repo root) and `ui` (`frontend/Dockerfile`: builds the UI, serves it on nginx and forwards `/api/` to `api`). `docker-compose.local.yml` builds from a clone instead. | Written. Image logic checked outside Docker; `docker compose build` itself not run yet: it builds the code pushed to GitHub, so it needs a push first. |

## Running the viewer

Like Airflow: one compose file, nothing to generate. A user needs only that file: its `build.context` entries are GitHub URLs (`https://github.com/siakon89/strands-viz.git#<ref>` for `api`, `...#<ref>:frontend` for `ui`), so Compose downloads the repo and builds both images from it.

- Your workflows: `pip install strands-viz`, add `VizPlugin()`. Runs go to `./.strands-viz/runs/`.
- The viewer: `docker compose up` next to the compose file, then open http://localhost:8765. The first run downloads the source and builds both images. `STRANDS_VIZ_REF` picks the branch, tag or commit (default `main`); `-f docker-compose.local.yml` builds from a clone. The UI container publishes the port; the API container is only reachable from it. nginx sets the `Host` header to the name the browser used, which the API requires to be `localhost` or `127.0.0.1`.
- `STRANDS_VIZ_DIR` picks another project (its `.strands-viz/` is mounted read-only into `api` at `/data/.strands-viz`), `STRANDS_VIZ_PORT` another host port. The port is bound to `127.0.0.1`.
- The `api` image installs the package with the `serve` extra (`pip install ".[serve]"`), so it includes strands-agents. The Python package serves the API only; it does not include or serve the UI.
- Without Docker: `strands-viz serve` for the API and `npm run dev` in `frontend/` for the UI with hot reload (it proxies `/api` to port 8765).

## API (`strands-viz serve`, default `127.0.0.1:8765`)

The API follows FastAPI's layout for bigger applications. It is split in layers.

```
serve/
  app.py               create_app(repository, settings): middleware and the pieces below
  errors.py            RunNotFoundError, CorruptRunError
  models/              the viewer's own models: the events of a run file as it reads them
                       (events.py, topology.py), what it serves (runs.py, stream.py, api.py)
                       and its settings (settings.py)
  repository/          data retrieval from the run files, no rules
    run_files.py         where run files are: the folder, valid run ids, listing, mtime
    jsonl_file.py        raw lines: first, last (any length), from an offset
    event_decoder.py     one line to an event model, or CorruptRunError naming it
    event_cursor.py      the events written since the last poll
    run_repository.py    the interface (a Protocol) the services use
    json_run_repository.py  the implementation over the JSONL files
  services/            business rules, over the RunRepository interface
    run_summarizer.py    status (running, incomplete), totals
    run_list_service.py  newest first; a run that cannot be read is left out and logged
    run_detail_service.py  a run's summary and all its events
    run_stream_service.py  replay, follow, keep-alive, and why a stream ends
  api/                 routes and paths, each calling one service
    health.py            GET /api/health
    runs.py              GET /api/runs, /api/runs/{id}
    stream.py            GET /api/runs/{id}/stream (SSE)
    dependencies.py      builds the services for each request
    errors.py            RunNotFoundError to 404, CorruptRunError to 422
    responses.py         the error and SSE responses shown in OpenAPI
```

Each layer only knows the one below it: api calls services, services call the repository interface, the repository reads files. Services are tested over an in-memory repository, the API over both that and real files.

The viewer's models do not import the plugin's: the JSON line format is the only contract between the two. `tests/test_serve_contract.py` checks that everything the plugin writes is valid for the viewer, that both model sets have the same fields, that the viewer resolves the runs folder like the plugin does (`RunFiles` and `storage.runs_dir` have their own copy of the rule, checked equal), and that `serve/` imports nothing from the plugin.

Interactive documentation is at `/api/docs`, the OpenAPI schema at `/api/openapi.json`. A run with no complete line yet is not found (404), like in the list.

- `GET /api/health`
- `GET /api/runs`: runs, newest first. Each has `run_id`, `pattern`, `status`, `started_at`, `ended_at`, `duration_ms`, `node_count`, `total_tokens`. Status is the one of `run_finished` (`completed`, `failed`, `interrupted`), `running`, or `incomplete` (no `run_finished` and no new event for 5 minutes). A run file that is not valid (not JSON, not a valid event, an unreadable file, a name that is not a run id) is left out of the list and a warning is logged; the other runs are still listed.
- `GET /api/runs/{run_id}`: `{summary, events}`. Every line is validated against the event models; a line that is not valid gives a 422 that names it (`Run <id>, line 6: ...`). `run_id` is the file name.
- `GET /api/runs/{run_id}/stream`: Server-Sent Events. Replays the run, then follows it live. Each message has `id` = the event's `seq`, so a reconnect with `Last-Event-ID` resumes. A final `event: end` (`reason`: `finished`, `stale` or `corrupt`, the last with a `detail` naming the invalid line) means stop reconnecting. A run whose file has not been written to for 5 minutes ends as `stale` right after the replay. After 15 seconds without events the server sends a `: keep-alive` comment, so a proxy with a short idle timeout does not cut the connection; if it does, the client reconnects and resumes.
- The server binds to localhost only. It has no authentication, and runs contain prompts and model output. `--host 0.0.0.0` exposes them, and prints a warning. Only requests with the `Host` header `localhost` or `127.0.0.1` (any port) are accepted, whatever the bind address, so a web page cannot read your runs through DNS rebinding. This means the viewer cannot be reached by another machine's name or address yet.
- Run files are `0600`: the server must run as the user who recorded them (in Docker, as root, which reads them through the read-only mount). A file it cannot read is left out of the list and a warning is logged. CORS is off unless `--cors-origin` is given (the Vite dev server needs `http://localhost:5173`).
- Install the server dependencies with `pip install "strands-viz[serve]"`. The recording plugin needs only `strands-agents`.

## How the plugin works

- Orchestrator hooks (`BeforeMultiAgentInvocationEvent`, `BeforeNodeCallEvent`, `AfterNodeCallEvent`, `AfterMultiAgentInvocationEvent`) give runs, nodes, results, errors, timing and usage.
- At run start the plugin also hooks each node agent (`BeforeInvocationEvent`, `BeforeToolCallEvent`, `AfterToolCallEvent`, `AfterModelCallEvent`) for node input, tool calls and model errors. This happens at run start because Swarm runs plugin init before its nodes exist.
- Swarm handoffs have no hook. The plugin emits `handoff` when the running node changes, with Swarm's `handoff_message`.
- A failure inside the recorder is logged and never breaks the workflow.

## Known limits

- Topology comes from Strands attributes that are not documented public API (`Graph.nodes/edges/entry_points`, `Swarm.nodes/entry_point`). All of it is in `topology.py`.
- Edge conditions are Python functions. The plugin records the name, docstring and source, not a readable rule. "Edge taken" can only be inferred from the target node running.
- Nested Graph or Swarm nodes: only their node-level events are recorded, not the inner nodes.
- One `VizPlugin` can be attached to several orchestrators, nested ones included; each run gets its own file. Each orchestrator records one run at a time.
- An agent is recorded in the run that last started with it. One agent used as a node of two orchestrators that run at the same time has its agent-level events (input, tools, model calls) recorded in only one of the two runs. Strands does not support running one agent from two places at once either: give each orchestrator its own agents.
- An interrupted run and its resume are two unrelated run files. See Next steps in the README.
- A Swarm node whose last turn is a handoff has an empty `output`. The handoff message carries what it said.
- Streamed text is not recorded.
