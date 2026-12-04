import logging
import threading
import time
import typing as t
import uuid
from collections.abc import Callable, Mapping

import typing_extensions as te

from flame_hub._base_client import BaseKwargs
from flame_hub._core_client import (
    CoreBaseModel,
    CoreClient,
    Node,
    NodeComponent,
    NodeComponentName,
    NodeComponentReport,
    NodeComponentStatus,
)
from flame_hub._defaults import DEFAULT_NODE_STATUS_INTERVAL, DEFAULT_NODE_STATUS_PROBE_TIMEOUT

logger = logging.getLogger(__name__)

# The Hub rejects longer messages.
_MESSAGE_MAX_LENGTH = 1024


class NodeComponentProbeResult(CoreBaseModel):
    """What a probe found out about a component. ``latency`` defaults to the time the probe took, in milliseconds."""

    status: NodeComponentStatus = "ok"
    version: str | None = None
    message: str | None = None
    latency: float | None = None
    uptime: int | None = None
    checks_total: int | None = None
    checks_successful: int | None = None


NodeComponentProbe: t.TypeAlias = Callable[[], NodeComponentProbeResult | None]
"""Checks one component, e.g. by requesting its health endpoint. Returning :any:`None` means the component is ``ok``;
raising an exception means it is in ``error``, with the exception as message."""


def _truncate(message: str) -> str:
    return message if len(message) <= _MESSAGE_MAX_LENGTH else message[: _MESSAGE_MAX_LENGTH - 3] + "..."


class _ProbeCall(object):
    """One probe call on its own daemon thread. A probe cannot be cancelled, and a daemon thread is not joined at
    interpreter exit, so a probe that never returns does not keep the host process alive."""

    def __init__(self, name: NodeComponentName, probe: NodeComponentProbe):
        self.result: NodeComponentProbeResult | None = None
        self.error: Exception | None = None
        self.latency = 0.0
        self.done = threading.Event()

        threading.Thread(target=self._run, args=(probe,), name=f"node-status-probe-{name}", daemon=True).start()

    def _run(self, probe: NodeComponentProbe):
        started = time.perf_counter()

        try:
            self.result = probe()
        except Exception as e:
            self.error = e
        finally:
            self.latency = (time.perf_counter() - started) * 1000
            self.done.set()


class _ProbeRunner(object):
    """Runs probes in parallel, together bounded by ``timeout`` seconds. A probe still running from an earlier call is
    not started again, so a hanging probe occupies at most one thread."""

    def __init__(self, probes: Mapping[NodeComponentName, NodeComponentProbe], timeout: float):
        if not probes:
            raise ValueError("'probes' must name at least one component.")
        if timeout <= 0:
            raise ValueError("'probe_timeout' must be greater than 0.")

        self.probes = dict(probes)
        self.timeout = timeout
        self._in_flight: dict[NodeComponentName, _ProbeCall] = {}

    def run(self) -> list[NodeComponentReport]:
        calls: dict[NodeComponentName, _ProbeCall] = {}
        busy: list[NodeComponentName] = []

        for name, probe in self.probes.items():
            previous = self._in_flight.get(name)

            if previous is not None and not previous.done.is_set():
                busy.append(name)
                continue

            calls[name] = self._in_flight[name] = _ProbeCall(name, probe)

        deadline = time.monotonic() + self.timeout
        for call in calls.values():
            call.done.wait(max(0.0, deadline - time.monotonic()))

        reports = []

        for name in self.probes:
            if name in busy:
                reports.append(self._error(name, "The previous probe is still running."))
                continue

            call = calls[name]

            if not call.done.is_set():
                reports.append(self._error(name, f"The probe timed out after {self.timeout} seconds."))
                continue

            if call.error is not None:
                reports.append(self._error(name, f"{type(call.error).__name__}: {call.error}"))
                continue

            fields = (call.result or NodeComponentProbeResult()).model_dump(by_alias=False)
            if fields["latency"] is None:
                fields["latency"] = call.latency
            if fields["message"] is not None:
                fields["message"] = _truncate(fields["message"])

            reports.append(NodeComponentReport(name=name, **fields))

        return reports

    @staticmethod
    def _error(name: NodeComponentName, message: str) -> NodeComponentReport:
        return NodeComponentReport(name=name, status="error", message=_truncate(message))


ReportT = t.TypeVar("ReportT")


class _IntervalReporter(t.Generic[ReportT]):
    """Calls :py:meth:`report` once on :py:meth:`start` and then every ``interval`` seconds on a daemon thread until
    :py:meth:`stop` is called. A failed report is logged and retried on the next tick; it never raises into the host
    application."""

    def __init__(self, probes: Mapping[NodeComponentName, NodeComponentProbe], interval: float, probe_timeout: float):
        if interval <= 0:
            raise ValueError("'interval' must be greater than 0.")

        self.interval = interval
        self._probes = _ProbeRunner(probes, probe_timeout)
        # Every run owns its stop event, so a worker that outlives a timed-out stop() still ends after its report.
        self._stopped = threading.Event()
        self._thread: threading.Thread | None = None

    def report(self) -> ReportT:
        """Run the probes and send one report. Raises if the Hub request fails."""
        raise NotImplementedError

    def report_once(self) -> ReportT | None:
        """Send one report. Returns :any:`None` and logs the error if the report failed."""
        try:
            return self.report()
        except Exception:
            logger.exception("Reporting the node status failed, retrying in %s seconds.", self.interval)
            return None

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self):
        """Start reporting in the background. Does nothing if the reporter is already running."""
        if self.running:
            return

        self._stopped = threading.Event()
        self._thread = threading.Thread(target=self._run, args=(self._stopped,), name=type(self).__name__, daemon=True)
        self._thread.start()

    def stop(self, timeout: float | None = None):
        """Stop reporting and wait up to ``timeout`` seconds for a report in flight to finish."""
        self._stopped.set()

        if self._thread is not None:
            self._thread.join(timeout)
            self._thread = None

    def close(self):
        """Stop reporting. A probe still running is abandoned; its daemon thread does not delay process exit."""
        self.stop()

    def _run(self, stopped: threading.Event):
        while not stopped.is_set():
            self.report_once()
            stopped.wait(self.interval)

    def __enter__(self) -> te.Self:
        self.start()
        return self

    def __exit__(self, *args):
        self.close()


class NodeStatusReporter(_IntervalReporter[list[NodeComponent]]):
    """Periodically probes the components of a node and reports them together as a snapshot with
    :py:meth:`.CoreClient.report_node_status`.

    The probes are written by the application, e.g. as requests to the health endpoints of the node's services. They
    run in parallel; a probe that raises or exceeds ``probe_timeout`` reports its component as ``error``, so the other
    components are still reported. A snapshot replaces the node's component set, so name every component the node
    runs. A component reporting only itself uses :py:class:`.NodeComponentStatusReporter`.

    Parameters
    ----------
    core_client : :py:class:`.CoreClient`
        The client to report with. It must authenticate as the node's own client, either on its own or through
        ``auth``.
    node_id : :py:class:`.Node` | :py:class:`~uuid.UUID` | :py:class:`str`
        The node to report for.
    probes : :py:class:`~collections.abc.Mapping`\\[:py:type:`~flame_hub.types.NodeComponentName`, :py:type:`~flame_hub.types.NodeComponentProbe`]
        One probe per component.
    version : :py:class:`str`, optional
        The node's deployed version.
    interval : :py:class:`float`
        Seconds between two reports, defaults to :py:const:`~flame_hub._defaults.DEFAULT_NODE_STATUS_INTERVAL`.
    probe_timeout : :py:class:`float`
        Seconds a probe may take, defaults to :py:const:`~flame_hub._defaults.DEFAULT_NODE_STATUS_PROBE_TIMEOUT`.
    **params : :py:obj:`~typing.Unpack` [:py:class:`.BaseKwargs`]
        Passed to every report request, e.g. ``auth``.
    """

    def __init__(
        self,
        core_client: CoreClient,
        node_id: Node | uuid.UUID | str,
        probes: Mapping[NodeComponentName, NodeComponentProbe],
        version: str | None = None,
        interval: float = DEFAULT_NODE_STATUS_INTERVAL,
        probe_timeout: float = DEFAULT_NODE_STATUS_PROBE_TIMEOUT,
        **params: te.Unpack[BaseKwargs],
    ):
        super().__init__(probes, interval, probe_timeout)
        self.core_client = core_client
        self.node_id = node_id
        self.version = version
        self.params = params

    def report(self) -> list[NodeComponent]:
        return self.core_client.report_node_status(
            self.node_id, self._probes.run(), version=self.version, **self.params
        )


class NodeComponentStatusReporter(_IntervalReporter[NodeComponent]):
    """Periodically reports the status of a single node component with
    :py:meth:`.CoreClient.report_node_component_status`, leaving the node's other components untouched.

    Parameters
    ----------
    core_client : :py:class:`.CoreClient`
        The client to report with. It must authenticate as the node's own client, either on its own or through
        ``auth``.
    node_id : :py:class:`.Node` | :py:class:`~uuid.UUID` | :py:class:`str`
        The node the component belongs to.
    name : :py:type:`~flame_hub.types.NodeComponentName`
        The component to report.
    probe : :py:type:`~flame_hub.types.NodeComponentProbe`, optional
        Checks the component. Without a probe the component reports ``ok`` while the reporter runs.
    interval : :py:class:`float`
        Seconds between two reports, defaults to :py:const:`~flame_hub._defaults.DEFAULT_NODE_STATUS_INTERVAL`.
    probe_timeout : :py:class:`float`
        Seconds the probe may take, defaults to :py:const:`~flame_hub._defaults.DEFAULT_NODE_STATUS_PROBE_TIMEOUT`.
    **params : :py:obj:`~typing.Unpack` [:py:class:`.BaseKwargs`]
        Passed to every report request, e.g. ``auth``.
    """

    def __init__(
        self,
        core_client: CoreClient,
        node_id: Node | uuid.UUID | str,
        name: NodeComponentName,
        probe: NodeComponentProbe | None = None,
        interval: float = DEFAULT_NODE_STATUS_INTERVAL,
        probe_timeout: float = DEFAULT_NODE_STATUS_PROBE_TIMEOUT,
        **params: te.Unpack[BaseKwargs],
    ):
        super().__init__({name: probe or (lambda: None)}, interval, probe_timeout)
        self.core_client = core_client
        self.node_id = node_id
        self.name = name
        self.params = params

    def report(self) -> NodeComponent:
        (component,) = self._probes.run()

        return self.core_client.report_node_component_status(
            self.node_id,
            component.name,
            component.status,
            version=component.version,
            message=component.message,
            latency=component.latency,
            uptime=component.uptime,
            checks_total=component.checks_total,
            checks_successful=component.checks_successful,
            **self.params,
        )
