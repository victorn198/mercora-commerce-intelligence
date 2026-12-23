"""Publish a *validated* group of files, retaining the previous group on normal I/O errors."""

from __future__ import annotations

import os
import shutil
import tempfile
from contextlib import ExitStack, contextmanager
from pathlib import Path


@contextmanager
def writer_lock(path: Path):
    """Single writer per directory. A killed writer leaves an inspectable lock."""
    try:
        handle = path.open("x", encoding="utf-8")
    except FileExistsError as exc:
        raise RuntimeError(f"Another writer or a stale lock exists: {path}") from exc
    try:
        with handle:
            handle.write(f"pid={os.getpid()}\n")
        yield
    finally:
        path.unlink(missing_ok=True)


def publish_files(replacements: list[tuple[Path, Path]]) -> None:
    """Stage on the destination filesystem; replace each path without unlinking its old file."""
    destinations = [dst for _, dst in replacements]
    if len(set(destinations)) != len(destinations):
        raise ValueError("Output paths must not overlap")
    with ExitStack() as stack:
        backups: dict[Path, Path | None] = {}
        for dst in destinations:
            if dst.is_symlink() or (dst.exists() and not dst.is_file()):
                raise ValueError(f"Output is not a regular file: {dst}")
            backup = None
            if dst.exists():
                backup_dir = Path(
                    stack.enter_context(tempfile.TemporaryDirectory(dir=dst.parent))
                )
                backup = backup_dir / dst.name
                try:
                    os.link(dst, backup)
                except OSError:
                    shutil.copy2(dst, backup)
            backups[dst] = backup
        installed = []
        try:
            for src, dst in replacements:
                os.replace(src, dst)
                installed.append(dst)
        except BaseException:
            for dst in reversed(installed):
                if backups[dst] is None:
                    dst.unlink()
                else:
                    os.replace(backups[dst], dst)
            raise
