import json
import subprocess
import sys
import threading
import uuid
from datetime import datetime, timezone

import httpx2 as httpx
import pytest

from flame_hub import CoreClient, NodeStatusReporter, NodeComponentStatusReporter
from flame_hub.models import NodeComponentProbeResult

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


def test_snapshot_reporter_sends_version_and_probed_components(hub):
    reporter = NodeStatusReporter(
        hub.client(),
        NODE_ID,
        probes={
            "storage": lambda: NodeComponentProbeResult(latency=1.5, version="0.5.1"),
            "messenger": lambda: None,
        },
        version="1.2.3",
    )

    components = reporter.report()

    request = hub.requests[-1]
    body = json.loads(request.content)
    assert request.method == "PUT"
    assert request.url.path == f"/core/nodes/{NODE_ID}/status"
    assert body["version"] == "1.2.3"
    assert body["components"][0] == {"name": "storage", "status": "ok", "latency": 1.5, "version": "0.5.1"}
    # Without an own latency, the probe's duration is reported.
    assert body["components"][1]["name"] == "messenger"
    assert body["components"][1]["status"] == "ok"
    assert body["components"][1]["latency"] >= 0
    assert [(c.name, c.status) for c in components] == [("storage", "ok"), ("messenger", "ok")]
    reporter.close()


def test_raising_probe_reports_error_and_others_still_report(hub):
    def probe_storage():
        raise ConnectionError("connection refused")

    reporter = NodeStatusReporter(hub.client(), NODE_ID, probes={"storage": probe_storage, "messenger": lambda: None})

    reporter.report()

    storage, messenger = json.loads(hub.requests[-1].content)["components"]
    assert storage == {"name": "storage", "status": "error", "message": "ConnectionError: connection refused"}
    assert messenger["status"] == "ok"
    reporter.close()


def test_slow_probe_times_out_and_is_not_started_twice(hub):
    release = threading.Event()
    starts = []

    def probe_storage():
        starts.append(1)
        release.wait(2)

    reporter = NodeStatusReporter(
        hub.client(), NODE_ID, probes={"storage": probe_storage, "messenger": lambda: None}, probe_timeout=0.05
    )

    reporter.report()
    storage, messenger = json.loads(hub.requests[-1].content)["components"]
    assert storage["status"] == "error"
    assert "timed out" in storage["message"]
    assert messenger["status"] == "ok"

    reporter.report()
    storage, _ = json.loads(hub.requests[-1].content)["components"]
    assert storage["status"] == "error"
    assert "still running" in storage["message"]
    assert len(starts) == 1

    release.set()
    reporter.close()


def test_long_message_is_truncated(hub):
    def probe_storage():
        raise RuntimeError("x" * 5000)

    reporter = NodeStatusReporter(hub.client(), NODE_ID, probes={"storage": probe_storage})

    reporter.report()

    (storage,) = json.loads(hub.requests[-1].content)["components"]
    assert len(storage["message"]) == 1024
    reporter.close()


def test_component_reporter_sends_name_in_path_only(hub):
    reporter = NodeComponentStatusReporter(
        hub.client(),
        NODE_ID,
        "storage",
        probe=lambda: NodeComponentProbeResult(status="error", message="disk full", latency=2.0),
    )

    component = reporter.report()

    request = hub.requests[-1]
    assert request.method == "PUT"
    assert request.url.path == f"/core/nodes/{NODE_ID}/components/storage/status"
    assert json.loads(request.content) == {"status": "error", "message": "disk full", "latency": 2.0}
    assert component.name == "storage"
    assert component.status == "error"
    reporter.close()


def test_component_reporter_without_probe_reports_ok(hub):
    reporter = NodeComponentStatusReporter(hub.client(), NODE_ID, "storage")

    reporter.report()

    assert json.loads(hub.requests[-1].content)["status"] == "ok"
    reporter.close()


def test_failed_report_is_logged_not_raised(hub, caplog):
    hub.failing = True
    reporter = NodeStatusReporter(hub.client(), NODE_ID, probes={"storage": lambda: None})

    assert reporter.report_once() is None
    assert "Reporting the node status failed" in caplog.text
    reporter.close()


def test_reporter_reports_on_start_and_repeats_until_stopped(hub):
    hub.failing = True  # a failure must not end the loop
    reporter = NodeComponentStatusReporter(hub.client(), NODE_ID, "storage", interval=0.01)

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
    reporter = NodeStatusReporter(hub.client(), NODE_ID, probes={"storage": lambda: None}, interval=60)
    reporter.start()
    thread = reporter._thread
    reporter.start()

    assert reporter._thread is thread
    reporter.close()


def test_restart_after_timed_out_stop_runs_one_loop(hub):
    release = threading.Event()
    calls = []

    def probe():
        calls.append(threading.current_thread())
        release.wait(1)

    reporter = NodeComponentStatusReporter(hub.client(), NODE_ID, "storage", probe=probe, interval=0.01)
    reporter.start()
    while not calls:
        threading.Event().wait(0.001)
    loop = reporter._thread

    reporter.stop(timeout=0)  # the old report is still in flight
    reporter.start()
    release.set()
    loop.join(2)

    assert not loop.is_alive()
    reporter.close()


@pytest.mark.parametrize(
    "kwargs",
    [{"interval": 0}, {"interval": -1}, {"probe_timeout": 0}, {"probes": {}}],
)
def test_invalid_arguments(hub, kwargs):
    with pytest.raises(ValueError):
        NodeStatusReporter(hub.client(), NODE_ID, **({"probes": {"storage": lambda: None}} | kwargs))


HUNG_PROBE_SCRIPT = """
import threading
import httpx2 as httpx
from flame_hub import CoreClient, NodeStatusReporter

def handle(request):
    return httpx.Response(503, json={"message": "unavailable", "statusCode": 503, "code": "service_unavailable"})

client = CoreClient(client=httpx.Client(base_url="http://hub/core/", transport=httpx.MockTransport(handle)))
reporter = NodeStatusReporter(client, "n1", probes={"storage": threading.Event().wait}, probe_timeout=0.05)
reporter.report_once()
reporter.close()
print("closed")
"""


def test_hung_probe_does_not_block_process_exit():
    # A probe that never returns must not keep the interpreter alive at exit.
    result = subprocess.run([sys.executable, "-c", HUNG_PROBE_SCRIPT], capture_output=True, text=True, timeout=30)

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "closed"
