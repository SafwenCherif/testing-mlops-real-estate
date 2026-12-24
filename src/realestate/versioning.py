"""Data versioning with DVC (and optionally a Git commit of the pointer)."""
import logging
import os
import subprocess
import sys

from . import config

log = logging.getLogger(__name__)


def _run(*args, check=True):
    result = subprocess.run(args, cwd=config.ROOT, capture_output=True, text=True)
    log.info("$ %s\n%s", " ".join(args[-3:]), (result.stdout + result.stderr).strip())
    if check and result.returncode:
        raise RuntimeError(f"{' '.join(args)} failed with code {result.returncode}")
    return result


def pointer_hash():
    pointer = config.SNAPSHOT.with_name(config.SNAPSHOT.name + ".dvc")
    if not pointer.exists():
        return None
    for line in pointer.read_text().splitlines():
        if "md5:" in line:
            return line.split("md5:")[1].strip()
    return None


def version_data():
    """`dvc add` the snapshot, report whether the data changed, then push."""
    dvc = (sys.executable, "-m", "dvc")
    before = pointer_hash()
    _run(*dvc, "add", str(config.SNAPSHOT.relative_to(config.ROOT)))
    after = pointer_hash()
    if before == after:
        log.info("DVC: data unchanged (%s)", after)
    else:
        log.info("DVC: new data version %s -> %s", before, after)
    _run(*dvc, "push")  # a backup that silently fails is worse than a failed task
    if before != after and os.getenv("DVC_GIT_COMMIT") == "1":
        pointer = f"{config.SNAPSHOT.relative_to(config.ROOT)}.dvc"
        _run("git", "add", pointer, str(config.DATA_DIR.relative_to(config.ROOT) / ".gitignore"))
        _run("git", "commit", "-m", f"Project: data version {after[:8]}", check=False)
    return after
