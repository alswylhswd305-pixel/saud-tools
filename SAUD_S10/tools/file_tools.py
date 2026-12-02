"""Workspace-confined filesystem tools with automatic versioned backups."""
from __future__ import annotations
import os, shutil, time, hashlib

class WorkspaceError(Exception): pass


def _resolve(root, path):
    root_r = os.path.realpath(root)
    full = os.path.realpath(os.path.join(root_r, path))
    try:
        common = os.path.commonpath([root_r, full])
    except ValueError:
        raise WorkspaceError(f"Path escapes workspace: {path}")
    if os.path.normcase(common) != os.path.normcase(root_r):
        raise WorkspaceError(f"Path escapes workspace: {path}")
    return full


def safe_read(root, path, max_bytes=2_000_000):
    full = _resolve(root, path)
    if not os.path.isfile(full): raise WorkspaceError(f"Not a file: {path}")
    if os.path.getsize(full) > max_bytes: raise WorkspaceError(f"File too large for text read: {path}")
    with open(full, encoding="utf-8", errors="replace") as f: return f.read()


def safe_write(root, path, content, backups_dir):
    full = _resolve(root, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    backup = None
    if os.path.exists(full):
        os.makedirs(backups_dir, exist_ok=True)
        stamp = time.strftime("%Y%m%d_%H%M%S")
        rel = os.path.relpath(full, root).replace("..", "_").replace(os.sep, "__")
        digest = hashlib.sha1(full.encode("utf-8", "ignore")).hexdigest()[:8]
        backup = os.path.join(backups_dir, f"{rel}.{digest}.{stamp}.bak")
        shutil.copy2(full, backup)
    with open(full, "w", encoding="utf-8") as f: f.write(content)
    return full if backup is None else {"path": full, "backup": backup}
