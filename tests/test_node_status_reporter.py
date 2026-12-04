import json
import threading
import uuid
from datetime import datetime, timezone

import httpx2 as httpx
import pytest

from flame_hub import CoreClient, NodeStatusReporter, NodeComponentStatusReporter
from flame_hub.models import NodeComponentReport

NODE_ID = str(uuid.uuid4())


def component_json(name: str, status: str) -> dict:
    now = datetime.now(timezone.utc).isoformat()
    return {
        "id": str(uuid.uuid4()),
        "nodeId": NODE_ID,
        "name": name,
        "version": None,
        "status": status,
        "message": None,
        "latency": None,
        "uptime": None,
        "checksTotal": None,
        "checksSuccessful": None,
        "reportedAt": now,
        "createdAt": now,
        "updatedAt": now,
    }


class FakeHub:
    """Records every status request and answers like the Hub, or with 503 while ``failing`` is set."""

    def __init__(self):
        self.requests: list[httpx.Request] = []
        self.failing = False
        self.reported = threading.Event()

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        self.reported.set()

        if self.failing:
            return httpx.Response(
                503, json={"message": "unavailable", "statusCode": 503, "code": "service_unavailable"}
            )

        body = json.loads(request.content)

        if request.url.path.endswith(f"/nodes/{NODE_ID}/status"):
            data = [component_json(c["name"], c["status"]) for c in body["components"]]
            return httpx.Response(200, json={"data": data, "meta": {"total": len(data)}})

        name = request.url.path.split("/")[-2]
        return httpx.Response(200, json={"data": component_json(name, body["status"]), "meta": {}})

    def client(self) -> CoreClient:
        return CoreClient(client=httpx.Client(base_url="http://hub/core/", transport=httpx.MockTransport(self.handle)))


@pytest.fixture()
def hub():
    return FakeHub()


def test_snapshot_reporter_sends_version_and_components(hub):
    reporter = NodeStatusReporter(
        hub.client(),
        NODE_ID,
        collect=lambda: [NodeComponentReport(name="storage", status="ok", latency=1.5)],
        version="1.2.3",
    )

    components = reporter.report()

    request = hub.requests[-1]
    assert request.method == "PUT"
    assert request.url.path == f"/core/nodes/{NODE_ID}/status"
    assert json.loads(request.content) == {
        "version": "1.2.3",
        "components": [{"name": "storage", "status": "ok", "latency": 1.5}],
    }
    assert [(c.name, c.status) for c in components] == [("storage", "ok")]


def test_component_reporter_sends_name_in_path_only(hub):
    reporter = NodeComponentStatusReporter(
        hub.client(),
        NODE_ID,
        collect=lambda: NodeComponentReport(name="storage", status="error", message="disk full"),
    )

    component = reporter.report()

    request = hub.requests[-1]
    assert request.method == "PUT"
    assert request.url.path == f"/core/nodes/{NODE_ID}/components/storage/status"
    assert json.loads(request.content) == {"status": "error", "message": "disk full"}
    assert component.name == "storage"
    assert component.status == "error"


def test_failed_report_is_logged_not_raised(hub, caplog):
    hub.failing = True
    reporter = NodeStatusReporter(hub.client(), NODE_ID, collect=lambda: [NodeComponentReport(name="a", status="ok")])

    assert reporter.report_once() is None
    assert "Reporting the node status failed" in caplog.text


def test_failing_collect_is_logged_not_raised(hub, caplog):
    def collect():
        raise RuntimeError("probe crashed")

    reporter = NodeStatusReporter(hub.client(), NODE_ID, collect=collect)

    assert reporter.report_once() is None
    assert "probe crashed" in caplog.text
    assert hub.requests == []


def test_reporter_reports_on_start_and_repeats_until_stopped(hub):
    hub.failing = True  # a failure must not end the loop
    reporter = NodeComponentStatusReporter(
        hub.client(),
        NODE_ID,
        collect=lambda: NodeComponentReport(name="storage", status="ok"),
        interval=0.01,
    )

    with reporter:
        assert reporter.running
        assert hub.reported.wait(1)
        for _ in range(100):
            if len(hub.requests) >= 3:
                break
            hub.reported.clear()
            hub.reported.wait(1)

    assert not reporter.running
    assert len(hub.requests) >= 3

    count = len(hub.requests)
    hub.reported.clear()
    assert not hub.reported.wait(0.05)
    assert len(hub.requests) == count


def test_start_is_idempotent(hub):
    reporter = NodeStatusReporter(hub.client(), NODE_ID, collect=list, interval=60)
    reporter.start()
    thread = reporter._thread
    reporter.start()

    assert reporter._thread is thread
    reporter.stop()


@pytest.mark.parametrize("interval", [0, -1])
def test_interval_must_be_positive(hub, interval):
    with pytest.raises(ValueError):
        NodeStatusReporter(hub.client(), NODE_ID, collect=list, interval=interval)


def test_restart_after_timed_out_stop_runs_one_loop(hub):
    release = threading.Event()
    calls = []

    def collect():
        calls.append(threading.current_thread())
        release.wait(1)
        return [NodeComponentReport(name="storage", status="ok")]

    reporter = NodeStatusReporter(hub.client(), NODE_ID, collect=collect, interval=0.01)
    reporter.start()
    while not calls:
        threading.Event().wait(0.001)
    old = calls[0]

    reporter.stop(timeout=0)  # the old report is still in flight
    reporter.start()
    release.set()
    old.join(1)

    assert not old.is_alive()
    reporter.stop()
