from contextlib import contextmanager
import os
from pathlib import Path
from tempfile import TemporaryDirectory


@contextmanager
def staged_path(path):
    """Replace the destination only after the caller has finished writing the draft."""
    target = Path(path).resolve()
    if target.exists() and (not target.is_file() or not os.access(target, os.W_OK)):
        raise PermissionError(f"Not a writable file: {target}")
    with TemporaryDirectory(dir=target.parent, prefix=".basher-save-") as folder:
        draft = Path(folder) / target.name
        yield draft
        if target.exists():
            draft.chmod(target.stat().st_mode & 0o777)
        draft.replace(target)
