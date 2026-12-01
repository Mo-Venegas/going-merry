"""Server checks (optional, "features": {"server": true}). The original install ran these over ssh against its home
server; a general version reads nothing until you point it somewhere. Each function keeps its name and shape, so the
Server panel and the header stats work the moment you fill them in. See docs/Server Panel.md."""
import time

def errors_check():
    """Count error-level log lines on your server in the last 24 h. Fill in for your setup; returns None until then."""
    return None

def readonly_check():
    """Count paths this app's account can write that it shouldn't. Fill in for your setup; returns None until then."""
    return None

def checker_loop():
    while True:
        for fn in (errors_check, readonly_check):
            try:
                fn()
            except Exception:  # noqa: BLE001
                pass
        time.sleep(3600)
