import importlib
import sys

import pytest
import uvicorn
from fastapi.testclient import TestClient

from strands_viz.cli import main
from strands_viz.storage import runs_dir


@pytest.fixture
def served(monkeypatch):
    """What `main(["serve", ...])` hands to uvicorn."""
    calls = []
    monkeypatch.setattr(uvicorn, "run", lambda app, **options: calls.append((app, options)))
    return calls


def test_serve_starts_uvicorn_on_the_local_port_with_the_chosen_folder(tmp_path, served, capsys):
    main(["serve", "--dir", str(tmp_path), "--port", "9999"])

    (app, options), = served
    assert options == {"host": "127.0.0.1", "port": 9999, "log_level": "warning"}
    health = TestClient(app, base_url="http://localhost").get("/api/health").json()
    assert health["runs_dir"] == str(runs_dir(tmp_path).resolve())
    assert capsys.readouterr().out == "strands-viz serving http://127.0.0.1:9999\n"


@pytest.mark.parametrize("host", ["0.0.0.0", "192.168.1.5"])
def test_serving_beyond_this_machine_warns_about_the_missing_authentication(tmp_path, served, capsys, host):
    main(["serve", "--dir", str(tmp_path), "--host", host])

    out = capsys.readouterr().out
    assert f"WARNING: listening on {host}." in out
    assert "no authentication" in out


def test_serving_locally_does_not_warn(tmp_path, served, capsys):
    main(["serve", "--dir", str(tmp_path), "--host", "localhost"])

    assert "WARNING" not in capsys.readouterr().out


def test_cors_origins_can_be_repeated(tmp_path, served):
    main(["serve", "--dir", str(tmp_path), "--cors-origin", "http://localhost:5173", "--cors-origin", "http://localhost:3000"])

    (app, _), = served
    origin = {"origin": "http://localhost:3000"}
    response = TestClient(app, base_url="http://localhost").get("/api/health", headers=origin)
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"


def test_missing_serve_extra_says_how_to_install_it(monkeypatch):
    monkeypatch.setitem(sys.modules, "uvicorn", None)  # makes `import uvicorn` raise ImportError

    with pytest.raises(SystemExit) as error:
        main(["serve"])

    assert str(error.value) == 'Missing dependency (uvicorn). Install with: pip install "strands-viz[serve]"'


def test_missing_fastapi_says_how_to_install_it_too(monkeypatch):
    monkeypatch.setitem(sys.modules, "fastapi", None)

    with pytest.raises(SystemExit) as error:
        main(["serve"])

    assert str(error.value) == 'Missing dependency (fastapi). Install with: pip install "strands-viz[serve]"'


def test_the_command_module_imports_without_the_serve_extra(monkeypatch):
    for module in ("fastapi", "uvicorn"):
        monkeypatch.setitem(sys.modules, module, None)
    monkeypatch.delitem(sys.modules, "strands_viz.cli", raising=False)

    importlib.import_module("strands_viz.cli")


def test_a_command_is_required(capsys):
    with pytest.raises(SystemExit) as error:
        main([])

    assert error.value.code == 2
    assert "required: command" in capsys.readouterr().err


def test_help_lists_the_serve_options(capsys):
    with pytest.raises(SystemExit) as error:
        main(["serve", "--help"])

    assert error.value.code == 0
    out = capsys.readouterr().out
    assert all(option in out for option in ("--dir", "--host", "--port", "--cors-origin"))
