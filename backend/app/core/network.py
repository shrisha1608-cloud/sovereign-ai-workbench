"""Keeps the server's own connections inside the local network."""
import ipaddress
import socket
from urllib.parse import urlsplit

from app.core.config import settings
from app.core.errors import UnavailableError

def require_local(url: str, setting: str) -> None:
    """Refuse a public address unless ALLOW_EXTERNAL_APIS is on."""
    if settings.ALLOW_EXTERNAL_APIS:
        return
    host = urlsplit(url).hostname or ""
    try:
        addresses = {info[4][0] for info in socket.getaddrinfo(host, None)}
    except OSError:
        raise UnavailableError(f"The address in {setting} cannot be found: {host or url}")
    if not all(ipaddress.ip_address(a.split("%")[0]).is_private for a in addresses):
        raise UnavailableError(f"{setting} points outside the local network. Set ALLOW_EXTERNAL_APIS=true to allow that.")
