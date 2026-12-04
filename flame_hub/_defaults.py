DEFAULT_AUTH_BASE_URL = "https://auth.privateaim.dev"
"""URL of the auth endpoints of the publicly available Hub instance."""

DEFAULT_CORE_BASE_URL = "https://core.privateaim.dev"
"""URL of the core endpoints of the publicly available Hub instance."""

DEFAULT_STORAGE_BASE_URL = "https://storage.privateaim.dev"
"""URL of the storage endpoints of the publicly available Hub instance."""

DEFAULT_NODE_STATUS_INTERVAL = 60
"""Seconds between two status reports of a reporter. The Hub marks a node offline after five minutes without a
report, so the default tolerates a few failed reports."""

DEFAULT_NODE_STATUS_PROBE_TIMEOUT = 10
"""Seconds a probe of a reporter may take before its component is reported as ``error``."""
