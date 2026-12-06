"""Images pasted into the web terminal: saved to PASTE_DIR, and the path is typed for you."""
import glob
import os
import time

PASTE_DIR = os.path.expanduser("~/.cache/web-paste")
IMAGE_TYPES = {"image/png": "png", "image/jpeg": "jpg", "image/gif": "gif", "image/webp": "webp"}
MAX_IMAGE = 25 * 1024 * 1024
KEEP_DAYS = 7


def save(data, content_type):
    """Save one pasted image; return its path, or None if the type isn't an image."""
    ext = IMAGE_TYPES.get(content_type)
    if not ext:
        return None
    os.makedirs(PASTE_DIR, mode=0o700, exist_ok=True)
    for old in glob.glob(os.path.join(PASTE_DIR, "paste-*")):
        if time.time() - os.path.getmtime(old) > KEEP_DAYS * 86400:
            os.remove(old)
    path = os.path.join(PASTE_DIR, f"paste-{time.strftime('%Y%m%d-%H%M%S')}-{os.urandom(2).hex()}.{ext}")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(data)
    return path
