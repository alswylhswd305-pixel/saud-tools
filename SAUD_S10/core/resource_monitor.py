"""Small, dependency-light resource monitor for S10.
Returns best-effort metrics. GPU metrics use nvidia-smi when available.
"""
from __future__ import annotations
import os, subprocess, time


def _gpu_snapshot():
    try:
        cmd = [
            "nvidia-smi",
            "--query-gpu=name,memory.total,memory.used,utilization.gpu,temperature.gpu",
            "--format=csv,noheader,nounits",
        ]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=2, check=False)
        if r.returncode != 0 or not r.stdout.strip():
            return []
        out = []
        for line in r.stdout.strip().splitlines():
            parts = [p.strip() for p in line.split(",")]
            if len(parts) >= 5:
                out.append({
                    "name": parts[0],
                    "vram_total_mb": int(float(parts[1])),
                    "vram_used_mb": int(float(parts[2])),
                    "gpu_percent": float(parts[3]),
                    "temperature_c": float(parts[4]),
                })
        return out
    except Exception:
        return []


def snapshot():
    data = {"ts": time.time(), "cpu_percent": None, "ram_percent": None,
            "ram_used_gb": None, "ram_total_gb": None, "disk_free_gb": None,
            "gpus": _gpu_snapshot()}
    try:
        import psutil
        vm = psutil.virtual_memory()
        data["cpu_percent"] = psutil.cpu_percent(interval=0.05)
        data["ram_percent"] = vm.percent
        data["ram_used_gb"] = round((vm.total - vm.available) / (1024**3), 2)
        data["ram_total_gb"] = round(vm.total / (1024**3), 2)
        try:
            du = psutil.disk_usage(os.getcwd())
            data["disk_free_gb"] = round(du.free / (1024**3), 2)
        except Exception:
            pass
    except Exception:
        pass
    return data
