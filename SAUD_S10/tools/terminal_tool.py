"""Restricted terminal tool.
Only a small allowlist of non-destructive executable commands is supported and execution is confined to the workspace.
Shell built-ins, package installation, PowerShell/cmd nesting, chaining and redirection are blocked.
"""
from __future__ import annotations
import os, shlex, subprocess
ALLOWED={"git","git.exe","python","python.exe","py","py.exe","where","where.exe","findstr","findstr.exe"}
GIT_SUBCOMMANDS={"status","diff","log","show","branch","rev-parse"}
BLOCK_CHARS={"&","|",">","<",";","`"}
class TerminalBlocked(Exception):pass

def _validate(command):
    if any(ch in command for ch in BLOCK_CHARS):raise TerminalBlocked("shell chaining/redirection blocked")
    args=shlex.split(command,posix=False)
    if not args:raise TerminalBlocked("empty command")
    exe=args[0].strip('"').lower()
    if exe not in ALLOWED:raise TerminalBlocked(f"command not allowed: {exe}")
    if exe in {"git","git.exe"} and (len(args)<2 or args[1].lower() not in GIT_SUBCOMMANDS):raise TerminalBlocked("git subcommand not allowed")
    if exe in {"python","python.exe","py","py.exe"}:
        allowed={"--version","-V","-VV"}
        if len(args)>1 and args[1] not in allowed:raise TerminalBlocked("arbitrary Python execution blocked; use restricted Python tool")
    return args

def run_terminal(command,workspace,timeout=15):
    args=_validate(command);root=os.path.realpath(workspace);os.makedirs(root,exist_ok=True)
    r=subprocess.run(args,cwd=root,capture_output=True,text=True,timeout=timeout,shell=False)
    return {"ok":r.returncode==0,"stdout":r.stdout[-8000:],"stderr":r.stderr[-4000:],"returncode":r.returncode}
