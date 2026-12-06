"""Links that open-url (local-bin) saved while the laptop was locked, and finishing a login.

open-url writes "time<TAB>url" lines to LINKS_FILE.
"""
import os
import re
import urllib.error
import urllib.parse
import urllib.request

from common import read

LINKS_FILE = os.path.expanduser("~/.cache/open-url/links.tsv")
LOOPBACK = {"localhost", "127.0.0.1", "::1"}


def recent(limit=8):
    """Links open-url sent here while you were away, newest first."""
    rows = []
    for line in read(LINKS_FILE).splitlines()[-limit:]:
        t, _, url = line.partition("\t")
        if t.isdigit() and url:
            rows.append({"t": int(t), "url": url})
    return rows[::-1]


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def finish_callback(url):
    """Open a login's http://localhost:PORT/... callback from the laptop itself: on the
    Mac, localhost is the Mac. Loopback only, and redirects aren't followed."""
    parsed = urllib.parse.urlsplit(url.strip())
    if parsed.scheme != "http" or parsed.hostname not in LOOPBACK:
        return 400, {"error": "only http://localhost:PORT/... addresses"}
    opener = urllib.request.build_opener(_NoRedirect)
    try:
        with opener.open(url.strip(), timeout=15) as r:
            code, body = r.status, r.read(2000)
    except urllib.error.HTTPError as e:
        code, body = e.code, e.read(2000)
    except (urllib.error.URLError, OSError) as e:
        return 502, {"error": f"nothing answered there ({getattr(e, 'reason', e)}); the login may have timed out"}
    html = re.sub(r"(?is)<(head|style|script)\b.*?</\1>", " ", body.decode(errors="replace"))
    text = " ".join(re.sub(r"<[^>]+>", " ", html).split())
    return 200, {"ok": code < 400, "status": code, "text": text[:300]}
