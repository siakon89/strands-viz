import json
import logging
import os
import threading
import time

import pytest
from fastapi.testclient import TestClient
from run_files import run_finished, write_run
from serve_fakes import InMemoryRepository, run_events

from strands_viz.models.events import NodeStarted, ToolStarted
from strands_viz.serve.app import create_app
from strands_viz.serve.models.settings import ServeSettings
from strands_viz.serve.repository.json_run_repository import JsonRunRepository
from strands_viz.storage import runs_dir


def client_for(root, **settings):
    return TestClient(create_app(JsonRunRepository(root), ServeSettings(**settings)), base_url="http://localhost")


def sse(client, url, headers=None):
    """Collect the messages of an SSE response until it closes, as dicts of their fields."""
    out, cur = [], {}
    with client.stream("GET", url, headers=headers or {}) as r:
        assert r.status_code == 200
        for line in r.iter_lines():
            if line == "":
                if cur:
                    out.append(cur)
                    cur = {}
            else:
                key, _, value = line.partition(": ")
                cur[key or "comment"] = value
    return out


def test_list_runs(tmp_path):
    write_run(tmp_path, "r1")
    (runs_dir(tmp_path) / "garbage.jsonl").write_text("not json\n")

    body = client_for(tmp_path).get("/api/runs").json()

    assert [r["run_id"] for r in body] == ["r1"]
    assert set(body[0]) == {"run_id", "pattern", "status", "started_at", "ended_at", "duration_ms", "node_count", "total_tokens"}


def test_get_run_and_errors(tmp_path):
    write_run(tmp_path, "r1")
    client = client_for(tmp_path)

    body = client.get("/api/runs/r1").json()
    assert body["summary"]["status"] == "completed"
    assert [e["seq"] for e in body["events"]] == list(range(len(body["events"])))

    assert client.get("/api/runs/missing").status_code == 404
    assert client.get("/api/health").json() == {"ok": True, "runs_dir": str(runs_dir(tmp_path).resolve())}


def test_a_run_with_an_invalid_line_is_a_422_that_names_the_line(tmp_path):
    path = write_run(tmp_path, "r1", finish=False)
    with open(path, "a") as f:
        f.write("{broken}\n")

    response = client_for(tmp_path).get("/api/runs/r1")

    assert response.status_code == 422
    assert "Run r1, line 6" in response.json()["detail"]


def test_a_run_with_no_events_yet_is_not_found(tmp_path):
    runs_dir(tmp_path).mkdir(parents=True)
    (runs_dir(tmp_path) / "r1.jsonl").write_text("")

    assert client_for(tmp_path).get("/api/runs/r1").status_code == 404


def test_run_id_cannot_escape_the_runs_folder(tmp_path):
    runs_dir(tmp_path).mkdir(parents=True)
    (runs_dir(tmp_path).parent / "secret.jsonl").write_text("{}\n")

    assert client_for(tmp_path).get("/api/runs/..%2Fsecret").status_code == 404


@pytest.mark.parametrize("host", ["localhost", "localhost:8765", "127.0.0.1", "127.0.0.1:8765"])
def test_local_hosts_are_accepted(tmp_path, host):
    assert client_for(tmp_path).get("/api/health", headers={"host": host}).status_code == 200


@pytest.mark.parametrize("host", ["evil.example.com", "evil.example.com:8765", "localhost.evil.com", "192.168.1.5:8765"])
def test_other_hosts_are_refused_so_dns_rebinding_cannot_read_runs(tmp_path, host):
    write_run(tmp_path, "r1")
    client = client_for(tmp_path)

    for url in ("/api/health", "/api/runs", "/api/runs/r1", "/api/runs/r1/stream"):
        assert client.get(url, headers={"host": host}).status_code == 400, url


def test_stream_replays_finished_run_and_ends(tmp_path):
    write_run(tmp_path, "r1")

    messages = sse(client_for(tmp_path), "/api/runs/r1/stream")

    data = [json.loads(m["data"]) for m in messages if "event" not in m]
    assert next(d["type"] for d in data) == "run_started" and data[-1]["type"] == "run_finished"
    assert [m["id"] for m in messages if "id" in m] == [str(i) for i in range(len(data))]
    assert messages[-1]["event"] == "end" and json.loads(messages[-1]["data"]) == {"reason": "finished"}


def test_stream_resumes_after_last_event_id(tmp_path):
    write_run(tmp_path, "r1")

    messages = sse(client_for(tmp_path), "/api/runs/r1/stream", headers={"Last-Event-ID": "2"})

    ids = [int(m["id"]) for m in messages if "id" in m]
    assert ids[0] == 3 and ids == sorted(ids)


def test_stream_follows_live_run(tmp_path):
    path = write_run(tmp_path, "r1", finish=False)
    seen_before = len(JsonRunRepository(tmp_path).events("r1"))

    def finish_later():
        time.sleep(0.5)
        with open(path, "a") as f:
            f.write(NodeStarted(run_id="r1", seq=seen_before, node_id="c", input=None).model_dump_json() + "\n")
            f.write(run_finished("r1", seq=seen_before + 1).model_dump_json() + "\n")

    threading.Thread(target=finish_later).start()
    messages = sse(client_for(tmp_path, poll_s=0.05), "/api/runs/r1/stream")

    types = [json.loads(m["data"])["type"] for m in messages if "event" not in m]
    assert types[-2:] == ["node_started", "run_finished"]
    assert len(types) == seen_before + 2


def test_stream_of_abandoned_run_ends_as_stale(tmp_path):
    write_run(tmp_path, "r1", finish=False)

    messages = sse(client_for(tmp_path, stale_after=0.5, poll_s=0.05), "/api/runs/r1/stream")

    assert messages[-1]["event"] == "end" and json.loads(messages[-1]["data"]) == {"reason": "stale"}


def test_stream_sends_keep_alive_comments_while_idle(tmp_path):
    write_run(tmp_path, "r1", finish=False)

    messages = sse(client_for(tmp_path, stale_after=0.6, keepalive_s=0.1, poll_s=0.02), "/api/runs/r1/stream")

    assert {"comment": "keep-alive"} in messages


def test_stream_of_a_run_with_an_invalid_line_ends_as_corrupt_without_reconnecting(tmp_path):
    path = write_run(tmp_path, "r1", finish=False)
    with open(path, "a") as f:
        f.write("{broken}\n")

    messages = sse(client_for(tmp_path), "/api/runs/r1/stream")

    end = json.loads(messages[-1]["data"])
    assert messages[-1]["event"] == "end" and end["reason"] == "corrupt"
    assert "Run r1, line 6" in end["detail"]


def test_the_api_does_not_serve_a_ui(tmp_path):
    assert client_for(tmp_path).get("/").status_code == 404


def test_cors_origin_is_allowed_only_when_configured(tmp_path):
    origin = {"origin": "http://localhost:5173"}
    closed = client_for(tmp_path).get("/api/health", headers=origin)
    opened = TestClient(
        create_app(JsonRunRepository(tmp_path), cors_origins=["http://localhost:5173"]), base_url="http://localhost"
    ).get("/api/health", headers=origin)

    assert "access-control-allow-origin" not in closed.headers
    assert opened.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_openapi_describes_every_route_with_its_response_models(tmp_path):
    schema = client_for(tmp_path).get("/api/openapi.json").json()

    assert set(schema["paths"]) == {"/api/health", "/api/runs", "/api/runs/{run_id}", "/api/runs/{run_id}/stream"}
    assert {"Health", "RunSummary", "RunDetail", "ErrorResponse"} <= set(schema["components"]["schemas"])
    get_run = schema["paths"]["/api/runs/{run_id}"]["get"]["responses"]
    assert get_run["200"]["content"]["application/json"]["schema"] == {"$ref": "#/components/schemas/RunDetail"}
    assert get_run["404"]["content"]["application/json"]["schema"] == {"$ref": "#/components/schemas/ErrorResponse"}
    assert get_run["422"]["content"]["application/json"]["schema"] == {"$ref": "#/components/schemas/ErrorResponse"}
    stream = schema["paths"]["/api/runs/{run_id}/stream"]["get"]["responses"]
    assert "text/event-stream" in stream["200"]["content"]


def test_docs_are_under_api_so_a_proxy_that_forwards_api_serves_them(tmp_path):
    client = client_for(tmp_path)

    assert client.get("/api/docs").status_code == 200
    assert client.get("/docs").status_code == 404
    assert client.get("/openapi.json").status_code == 404


def test_errors_have_the_error_response_shape(tmp_path):
    client = client_for(tmp_path)

    assert client.get("/api/runs/missing").json() == {"detail": "Run not found: missing"}


def test_negative_from_seq_is_rejected(tmp_path):
    write_run(tmp_path, "r1")

    assert client_for(tmp_path).get("/api/runs/r1/stream?from_seq=-1").status_code == 422


def test_a_last_event_id_that_is_not_a_number_is_ignored(tmp_path):
    write_run(tmp_path, "r1")

    messages = sse(client_for(tmp_path), "/api/runs/r1/stream", headers={"Last-Event-ID": "abc"})

    assert next(m["id"] for m in messages if "id" in m) == "0"


def test_from_seq_and_last_event_id_use_the_later_one(tmp_path):
    write_run(tmp_path, "r1")

    messages = sse(client_for(tmp_path), "/api/runs/r1/stream?from_seq=4", headers={"Last-Event-ID": "2"})

    assert next(m["id"] for m in messages if "id" in m) == "4"


def test_the_api_works_over_any_repository():
    repository = InMemoryRepository(location="memory")
    repository.add("r1", run_events("r1"))
    client = TestClient(create_app(repository), base_url="http://localhost")

    assert client.get("/api/health").json() == {"ok": True, "runs_dir": "memory"}
    assert [r["run_id"] for r in client.get("/api/runs").json()] == ["r1"]
    assert client.get("/api/runs/r1").json()["summary"]["status"] == "completed"
    assert client.get("/api/runs/other").status_code == 404
    assert client.get("/api/runs/other/stream").status_code == 404
    messages = sse(client, "/api/runs/r1/stream", headers={"Last-Event-ID": "1"})
    assert [m["id"] for m in messages if "id" in m] == ["2", "3", "4", "5"]
    assert messages[-1]["event"] == "end"


def test_a_run_whose_last_line_is_over_64kb_is_still_listed(tmp_path):
    path = write_run(tmp_path, "big", finish=False)
    big = ToolStarted(run_id="big", seq=99, node_id="a", tool_use_id="t", tool_name="x", input="x" * 200_000)
    with open(path, "a") as f:
        f.write(big.model_dump_json() + "\n")

    (summary,) = client_for(tmp_path).get("/api/runs").json()

    assert (summary["run_id"], summary["status"]) == ("big", "running")


def test_the_run_id_is_the_file_name(tmp_path):
    path = write_run(tmp_path, "original")
    path.rename(path.with_name("renamed.jsonl"))
    client = client_for(tmp_path)

    assert [r["run_id"] for r in client.get("/api/runs").json()] == ["renamed"]
    assert client.get("/api/runs/renamed").json()["summary"]["run_id"] == "renamed"
    assert client.get("/api/runs/original").status_code == 404


@pytest.mark.skipif(os.geteuid() == 0, reason="root can read any file")
def test_a_run_file_the_server_cannot_read_is_reported_not_hidden(tmp_path, caplog):
    write_run(tmp_path, "good")
    write_run(tmp_path, "other-users").chmod(0o000)

    with caplog.at_level(logging.WARNING):
        listed = client_for(tmp_path).get("/api/runs").json()

    assert [r["run_id"] for r in listed] == ["good"]
    assert "Permission denied" in caplog.text and "other-users.jsonl" in caplog.text
