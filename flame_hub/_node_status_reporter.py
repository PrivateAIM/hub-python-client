import logging
import threading
import typing as t
import uuid

import typing_extensions as te

from flame_hub._base_client import BaseKwargs
from flame_hub._core_client import CoreClient, Node, NodeComponent, NodeComponentReport
from flame_hub._defaults import DEFAULT_NODE_STATUS_INTERVAL

logger = logging.getLogger(__name__)

ReportT = t.TypeVar("ReportT")


class _IntervalReporter(t.Generic[ReportT]):
    """Calls :py:meth:`report` once on :py:meth:`start` and then every ``interval`` seconds on a daemon thread until
    :py:meth:`stop` is called. A failed report is logged and retried on the next tick; it never raises into the host
    application."""

    def __init__(self, interval: float = DEFAULT_NODE_STATUS_INTERVAL):
        if interval <= 0:
            raise ValueError("'interval' must be greater than 0.")

        self.interval = interval
        # Every run owns its stop event, so a worker that outlives a timed-out stop() still ends after its report.
        self._stopped = threading.Event()
        self._thread: threading.Thread | None = None

    def report(self) -> ReportT:
        """Collect and send one report. Raises on failure."""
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

    def _run(self, stopped: threading.Event):
        while not stopped.is_set():
            self.report_once()
            stopped.wait(self.interval)

    def __enter__(self) -> te.Self:
        self.start()
        return self

    def __exit__(self, *args):
        self.stop()


class NodeStatusReporter(_IntervalReporter[list[NodeComponent]]):
    """Periodically reports a status snapshot of all components of a node with
    :py:meth:`.CoreClient.report_node_status`.

    A snapshot replaces the node's component set, so use this reporter only where the status of every component is
    known (e.g. in the node adapter). A component reporting only itself uses :py:class:`.NodeComponentStatusReporter`.

    Parameters
    ----------
    core_client : :py:class:`.CoreClient`
        The client to report with. It must authenticate as the node's own client, either on its own or through
        ``auth``.
    node_id : :py:class:`.Node` | :py:class:`~uuid.UUID` | :py:class:`str`
        The node to report for.
    collect : :py:class:`~typing.Callable`\\[[], :py:class:`list`\\[:py:class:`.NodeComponentReport`]]
        Called before every report and returns the current status of all components.
    version : :py:class:`str`, optional
        The node's deployed version.
    interval : :py:class:`float`
        Seconds between two reports, defaults to :py:const:`~flame_hub._defaults.DEFAULT_NODE_STATUS_INTERVAL`.
    **params : :py:obj:`~typing.Unpack` [:py:class:`.BaseKwargs`]
        Passed to every report request, e.g. ``auth``.
    """

    def __init__(
        self,
        core_client: CoreClient,
        node_id: Node | uuid.UUID | str,
        collect: t.Callable[[], list[NodeComponentReport]],
        version: str | None = None,
        interval: float = DEFAULT_NODE_STATUS_INTERVAL,
        **params: te.Unpack[BaseKwargs],
    ):
        super().__init__(interval)
        self.core_client = core_client
        self.node_id = node_id
        self.collect = collect
        self.version = version
        self.params = params

    def report(self) -> list[NodeComponent]:
        return self.core_client.report_node_status(self.node_id, self.collect(), version=self.version, **self.params)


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
    collect : :py:class:`~typing.Callable`\\[[], :py:class:`.NodeComponentReport`]
        Called before every report and returns the component's current status. The report's ``name`` names the
        component.
    interval : :py:class:`float`
        Seconds between two reports, defaults to :py:const:`~flame_hub._defaults.DEFAULT_NODE_STATUS_INTERVAL`.
    **params : :py:obj:`~typing.Unpack` [:py:class:`.BaseKwargs`]
        Passed to every report request, e.g. ``auth``.
    """

    def __init__(
        self,
        core_client: CoreClient,
        node_id: Node | uuid.UUID | str,
        collect: t.Callable[[], NodeComponentReport],
        interval: float = DEFAULT_NODE_STATUS_INTERVAL,
        **params: te.Unpack[BaseKwargs],
    ):
        super().__init__(interval)
        self.core_client = core_client
        self.node_id = node_id
        self.collect = collect
        self.params = params

    def report(self) -> NodeComponent:
        component = self.collect()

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
