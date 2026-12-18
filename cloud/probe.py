"""Optional anonymous release check. Reads no local application files or credentials."""
import os
import re
import sys
from urllib import error, request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import system_http


def compare(host):
    if not re.fullmatch(r"[a-z0-9-]+\.[a-z0-9-]+\.workers\.dev", host):
        raise ValueError("Only supply the public Worker hostname, without a path or keys")
    url = f"https://{host}/v1/notes"

    class NoRedirect(request.HTTPRedirectHandler):
        def redirect_request(self, *args):
            return None

    def old():
        req = request.Request(url, headers={"Content-Type": "application/json"})
        with request.build_opener(NoRedirect).open(req, timeout=12) as response:
            return response.status

    def new():
        system_http.exchange(url, None, None)
        return 200

    def status(fetch):
        try:
            return fetch()
        except error.HTTPError as exc:
            return exc.code
        except OSError as exc:
            return f"{type(exc).__name__} ({getattr(exc, 'winerror', None)})"

    previous = status(old)
    current = status(new)
    print(f"Anonymous GET v1.1.0: {previous}")
    print(f"Anonymous GET v1.1.1: {current}")
    if current != 401:
        raise RuntimeError("Expected the Worker to reject the anonymous GET with 401")


if __name__ == "__main__":
    compare(os.environ["WORKER_HOST"].strip())
