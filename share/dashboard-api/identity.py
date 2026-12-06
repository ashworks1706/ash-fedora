"""Who may use the API: this machine's Tailscale owner, from the dashboard or web terminal pages.

`tailscale serve` adds the Tailscale-User-Login header to every request it forwards.
Read once at start; restart the service after changing the Tailscale login.
"""
import os

from common import tailscale_status

_ts = tailscale_status()
HOST = os.environ.get("DASHBOARD_HOST") or (_ts.get("Self", {}).get("DNSName") or "").rstrip(".")
OWNER = os.environ.get("DASHBOARD_OWNER") or \
    _ts.get("User", {}).get(str(_ts.get("Self", {}).get("UserID")), {}).get("LoginName", "")
ORIGIN = f"https://{HOST}"
ORIGINS = {ORIGIN, ORIGIN + ":8445"}  # the dashboard and the web terminal
