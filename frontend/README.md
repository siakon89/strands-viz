# strands-viz frontend

React + TypeScript + Vite UI for `strands-viz serve`.

```
npm install
npm run dev      # http://localhost:5173, proxies /api to http://127.0.0.1:8765
npm test         # reducer, layout and Python-fixture contract tests
npm run build
```

Start the API first: `strands-viz serve --dir <project folder or its .strands-viz folder>`. The API serves no UI; this app is served by Vite in development and by nginx in Docker (`Dockerfile`, `nginx.conf`: it forwards `/api/` to the `api` service).

- `src/lib/events.ts`: event types, mirrors `strands_viz/models/events.py`.
- `src/lib/runModel.ts`: pure reducer, events to UI model, plus selectors (status, stuck, edges, dependencies).
- `src/lib/fixtures/`: run files written by the Python plugin, replayed in `fixtures.test.ts`.
- `src/hooks/`: `useRuns` (run list), `useRun` (replay and follow a run over SSE), `useHashRoute`, `useNow`.
- `src/components/`: `RunList`, `RunHeader`, `WorkflowGraph`, `NodeCard`, `NodePanel`, `EventLog`, `StatusBadge`.
