"""Constants and validation helpers for the WeMo Crockpot integration."""
from __future__ import annotations

import ipaddress
import re
from typing import Any

DOMAIN = "wemo_crockpot"

DEFAULT_SCAN_INTERVAL = 30

# Hardware timer bounds (minutes)
MIN_TIMER_MINUTES = 0
MAX_TIMER_MINUTES = 1440  # 24 hours
DEFAULT_MAX_TIMER_MINUTES = MAX_TIMER_MINUTES
MIN_CONFIGURABLE_MAX_TIMER_MINUTES = 30

# Crock-Pot firmware returns 65535 (0xFFFF) when timer/cooked time is unset
SENTINEL_UNSET_TIME = 65535

# Options keys
CONF_MAX_TIMER_MINUTES = "max_timer_minutes"
CONF_REQUIRE_TIMER_FOR_HEAT = "require_timer_for_heat"

# Service constants
SERVICE_SET_COOKING = "set_cooking"
ATTR_MODE = "mode"
ATTR_TIMER_MINUTES = "timer_minutes"

# Crockpot mode values (from pywemo CrockPotMode enum)
MODE_OFF = 0
MODE_WARM = 50
MODE_LOW = 51
MODE_HIGH = 52

# Modes that actively cook at high/low heat
HEATING_MODES = frozenset({MODE_LOW, MODE_HIGH})

# Mode display names mapped to values
MODES: dict[int, str] = {
    MODE_OFF: "Off",
    MODE_WARM: "Warm",
    MODE_LOW: "Low",
    MODE_HIGH: "High",
}

# Reverse mapping: display name to numeric value
MODE_TO_VALUE: dict[str, int] = {name: value for value, name in MODES.items()}

# Strict RFC 1123 hostname pattern (no schemes, paths, ports, userinfo, or whitespace)
_HOSTNAME_RE = re.compile(
    r"^(?=.{1,253}$)[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?"
    r"(?:\.[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?)*$"
)


def validate_host(host: str) -> str:
    """Validate and normalize a host IP address or local hostname.

    Prevents URL injection / SSRF when constructing device description URLs.
    Raises ValueError if the host is not a valid IP address or RFC 1123 hostname.
    """
    if not isinstance(host, str):
        raise ValueError("Host must be a string")

    cleaned = host.strip()
    if not cleaned:
        raise ValueError("Host cannot be empty")

    # Reject characters that could alter URL structure
    if any(ch in cleaned for ch in ("/", "\\", "@", "?", "#", " ", "\t", "\r", "\n")):
        raise ValueError("Host contains invalid URL characters")

    # Accept valid IPv4 or IPv6 addresses
    try:
        ip = ipaddress.ip_address(cleaned)
        return str(ip)
    except ValueError:
        pass

    # Otherwise require a strict RFC 1123 hostname (no port suffix)
    if ":" in cleaned or not _HOSTNAME_RE.match(cleaned):
        raise ValueError(f"Invalid host: {cleaned!r}")

    return cleaned


def format_setup_url(host: str, port: int) -> str:
    """Safely format the WeMo UPnP setup.xml URL for a validated host and port."""
    normalized_host = validate_host(host)
    if not isinstance(port, int) or not (1 <= port <= 65535):
        raise ValueError(f"Invalid port: {port!r}")

    try:
        ip = ipaddress.ip_address(normalized_host)
        if isinstance(ip, ipaddress.IPv6Address):
            return f"http://[{normalized_host}]:{port}/setup.xml"
    except ValueError:
        pass

    return f"http://{normalized_host}:{port}/setup.xml"


def normalize_time_value(value: Any) -> int:
    """Normalize a pywemo CrockPot time attribute, converting 0xFFFF sentinel to 0."""
    if value is None:
        return 0
    try:
        minutes = int(value)
    except (TypeError, ValueError):
        return 0
    if minutes == SENTINEL_UNSET_TIME or minutes < 0:
        return 0
    return minutes


def is_crockpot_device(device: Any, crockpot_cls: type | None = None) -> bool:
    """Return True if the discovered pywemo device is a WeMo Crock-Pot."""
    if device is None:
        return False

    if crockpot_cls is not None and isinstance(device, crockpot_cls):
        return True

    # Fallback check: must expose update_settings and identify as a Crock-Pot
    if not hasattr(device, "update_settings"):
        return False

    for attr in ("model_name", "device_type"):
        val = getattr(device, attr, None)
        if isinstance(val, str) and "crock" in val.lower():
            return True

    return False
