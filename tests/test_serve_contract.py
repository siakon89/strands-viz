import ast
import inspect
import json
import typing
from pathlib import Path

import pytest
from builders import agent, graph, swarm
from pydantic import BaseModel, TypeAdapter
from strands import tool

import strands_viz
from strands_viz import VizPlugin
from strands_viz.models import events as plugin_events
from strands_viz.models import topology as plugin_topology
from strands_viz.serve.models import events as serve_events
from strands_viz.serve.models import topology as serve_topology
from strands_viz.storage import runs_dir

SERVE_EVENT = TypeAdapter(serve_events.RunEvent)
SRC = Path(strands_viz.__file__).parent


@tool
def lookup(topic: str) -> str:
    """Look something up."""
    return f"facts about {topic}"


def always(state) -> bool:
    """The edge is always taken."""
    return True


def scenarios(plugin):
    yield graph(
        (
            "a",
            agent("a", ("tool", "lookup", {"topic": "owls"}), "done", tools=[lookup]),
        ),
        "b",
        edges=[("a", "b", always)],
        plugins=[plugin],
    )
    yield swarm(
        agent(
            "a",
            ("tool", "handoff_to_agent", {"agent_name": "b", "message": "over to you"}),
            "x",
        ),
        agent("b", "final"),
        plugins=[plugin],
    )
    yield graph(
        "start",
        ("team", swarm(agent("s1", "inner"))),
        edges=[("start", "team")],
        plugins=[plugin],
    )
    yield graph(
        ("boom", agent("boom", RuntimeError("model exploded"))), plugins=[plugin]
    )


def test_every_line_the_plugin_writes_is_valid_for_the_viewer(tmp_path):
    seen = set()
    for workflow in scenarios(VizPlugin(tmp_path)):
        try:
            workflow("go")
        except RuntimeError:
            pass  # the failing node makes its Graph raise; its run file is still written
    files = list(runs_dir(tmp_path).glob("*.jsonl"))

    assert (
        len(files) == 4
    )  # one run file per workflow; the nested Swarm has no plugin of its own
    for file in files:
        for line in file.read_text().splitlines():
            seen.add(SERVE_EVENT.validate_python(json.loads(line)).type)

    assert seen == {
        "run_started", "node_started", "tool_started", "tool_finished",
        "model_finished", "node_finished", "handoff", "run_finished",
    }  # fmt: skip


def models_of(module):
    return {
        name: cls
        for name, cls in inspect.getmembers(module, inspect.isclass)
        if issubclass(cls, BaseModel) and cls.__module__ == module.__name__
    }


def shape(model):
    """Each field name with its type, written the same for both model sets."""
    return {
        name: str(field.annotation)
        .replace("strands_viz.serve.models.", "")
        .replace("strands_viz.models.", "")
        for name, field in model.model_fields.items()
    }


@pytest.mark.parametrize(
    ("plugin_module", "serve_module"),
    [(plugin_events, serve_events), (plugin_topology, serve_topology)],
    ids=["events", "topology"],
)
def test_the_viewer_models_have_the_same_fields_as_the_plugin_models(
    plugin_module, serve_module
):
    plugin_models, serve_models = models_of(plugin_module), models_of(serve_module)

    assert set(plugin_models) == set(serve_models)
    for name, model in plugin_models.items():
        assert shape(serve_models[name]) == shape(model), name


def test_the_viewer_reads_every_event_the_plugin_writes():
    def names(union):
        return {
            member.__name__ for member in typing.get_args(typing.get_args(union)[0])
        }

    assert names(plugin_events.RunEvent) == names(serve_events.RunEvent)


def imported_modules(file):
    package = ".".join(file.relative_to(SRC.parent).with_suffix("").parts)
    if file.name != "__init__.py":
        package = package.rsplit(".", 1)[0]
    for node in ast.walk(ast.parse(file.read_text())):
        if isinstance(node, ast.Import):
            yield from (alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = package.rsplit(".", node.level - 1)[0] if node.level else ""
            yield ".".join(part for part in (base, node.module) if part)


def test_the_viewer_imports_nothing_from_the_plugin():
    allowed = "strands_viz.serve"

    for file in (SRC / "serve").rglob("*.py"):
        for module in imported_modules(file):
            if module == "strands_viz" or module.startswith("strands_viz."):
                assert module.startswith(allowed), (
                    f"{file.relative_to(SRC)} imports {module}"
                )
