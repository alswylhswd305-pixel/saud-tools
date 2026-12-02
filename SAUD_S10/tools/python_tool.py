"""Restricted Python runner for small deterministic calculations/tests.
IMPORTANT: this is *not* an OS security sandbox. It uses AST policy + isolated Python
mode + a dedicated working directory + timeout. Untrusted code should use a real VM/
container before being granted system access.
"""
from __future__ import annotations
import ast, os, subprocess, sys, tempfile

SAFE_MODULES = {"math", "json", "re", "statistics", "collections", "itertools", "functools",
                "datetime", "decimal", "fractions", "random", "string"}
BANNED_NAMES = {"open", "eval", "exec", "compile", "input", "breakpoint", "__import__", "globals",
                "locals", "vars", "getattr", "setattr", "delattr", "help", "exit", "quit"}
BANNED_MODULES = {"os", "sys", "subprocess", "pathlib", "shutil", "socket", "urllib", "requests", "http",
                  "ctypes", "pickle", "marshal", "importlib", "builtins", "multiprocessing", "threading"}

class SecurityBlocked(Exception): pass


def check_code(code):
    try:
        tree = ast.parse(code)
    except SyntaxError:
        raise
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for n in node.names:
                root = n.name.split(".")[0]
                if root not in SAFE_MODULES: raise SecurityBlocked(f"import not allowed: {n.name}")
        elif isinstance(node, ast.ImportFrom):
            root = (node.module or "").split(".")[0]
            if root not in SAFE_MODULES: raise SecurityBlocked(f"import not allowed: {node.module}")
        elif isinstance(node, ast.Name) and node.id in BANNED_NAMES:
            raise SecurityBlocked(f"name not allowed: {node.id}")
        elif isinstance(node, ast.Attribute):
            if node.attr.startswith("__") or node.attr in {"system", "popen", "remove", "unlink", "rmdir", "rmtree", "write_text", "write_bytes"}:
                raise SecurityBlocked(f"attribute not allowed: {node.attr}")
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            low = node.value.lower()
            if any(m in low for m in ("subprocess", "__import__", "site-packages")):
                raise SecurityBlocked("suspicious dynamic-code string")
    return True


def run_python(code, sandbox_dir, timeout=20):
    try:
        check_code(code)
    except (SecurityBlocked, SyntaxError) as e:
        return {"ok": False, "error": f"Security/Syntax policy: {e}", "stdout": "", "stderr": "", "returncode": -1}
    os.makedirs(sandbox_dir, exist_ok=True)
    run_dir = tempfile.mkdtemp(prefix="run_", dir=sandbox_dir)
    path = os.path.join(run_dir, "task.py")
    with open(path, "w", encoding="utf-8") as f: f.write(code)
    env = {"PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}
    try:
        r = subprocess.run([sys.executable, "-I", path], capture_output=True, text=True,
                           timeout=timeout, cwd=run_dir, env=env)
        return {"ok": r.returncode == 0, "stdout": r.stdout[-5000:], "stderr": r.stderr[-2500:],
                "returncode": r.returncode, "isolation": "python-isolated+ast-policy (not OS sandbox)"}
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "timeout", "stdout": "", "stderr": "", "returncode": -1}
    finally:
        try:
            import shutil; shutil.rmtree(run_dir, ignore_errors=True)
        except Exception: pass
