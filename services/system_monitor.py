"""System monitoring service for CPU, RAM, GPU, Disk."""

import psutil
import os
import time
from typing import Dict, Optional


class SystemMonitor:
    """Real-time system resource monitoring."""

    def __init__(self):
        self._cpu_count = psutil.cpu_count(logical=True) or 1
        # Prime CPU so later calls with interval=None are non-blocking and meaningful
        psutil.cpu_percent(interval=0.05)
        self._gpu_cache: Optional[Dict] = None
        self._gpu_cache_time: float = 0.0
        self._gpu_cache_ttl: float = 15.0

    def get_cpu_usage(self) -> float:
        return psutil.cpu_percent(interval=None)

    def get_cpu_info(self) -> Dict:
        freq = psutil.cpu_freq()
        return {
            "usage_percent": self.get_cpu_usage(),
            "cores_physical": psutil.cpu_count(logical=False) or 0,
            "cores_logical": self._cpu_count,
            "frequency_mhz": round(freq.current, 0) if freq else 0,
        }

    def get_ram_usage(self) -> Dict:
        mem = psutil.virtual_memory()
        return {
            "total_gb": round(mem.total / (1024 ** 3), 2),
            "used_gb": round(mem.used / (1024 ** 3), 2),
            "available_gb": round(mem.available / (1024 ** 3), 2),
            "usage_percent": mem.percent,
            "free_gb": round(mem.free / (1024 ** 3), 2),
        }

    def get_disk_usage(self, path: str = None) -> Dict:
        path = path or os.environ.get("SystemDrive", "C:") + "\\"
        usage = psutil.disk_usage(path)
        return {
            "total_gb": round(usage.total / (1024 ** 3), 2),
            "used_gb": round(usage.used / (1024 ** 3), 2),
            "free_gb": round(usage.free / (1024 ** 3), 2),
            "usage_percent": usage.percent,
            "path": path,
        }

    def get_gpu_usage(self) -> Optional[Dict]:
        now = time.monotonic()
        if self._gpu_cache is not None and (now - self._gpu_cache_time) < self._gpu_cache_ttl:
            return self._gpu_cache
        try:
            import subprocess
            result = subprocess.run(
                ["nvidia-smi", "--query-gpu=utilization.gpu,memory.used,memory.total,name",
                 "--format=csv,noheader,nounits"],
                capture_output=True, text=True, timeout=3,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            if result.returncode == 0:
                parts = result.stdout.strip().split(", ")
                if len(parts) >= 4:
                    self._gpu_cache = {
                        "usage_percent": float(parts[0]),
                        "memory_used_mb": float(parts[1]),
                        "memory_total_mb": float(parts[2]),
                        "name": parts[3],
                    }
                    self._gpu_cache_time = now
                    return self._gpu_cache
        except Exception:
            pass
        self._gpu_cache = {"usage_percent": 0, "memory_used_mb": 0, "memory_total_mb": 0, "name": "N/A"}
        self._gpu_cache_time = now
        return self._gpu_cache

    def get_process_count(self) -> int:
        return len(psutil.pids())

    def get_full_stats(self) -> Dict:
        return {
            "cpu": self.get_cpu_info(),
            "ram": self.get_ram_usage(),
            "disk": self.get_disk_usage(),
            "gpu": self.get_gpu_usage(),
            "process_count": self.get_process_count(),
        }

    def get_network_stats(self) -> Dict:
        net = psutil.net_io_counters()
        return {
            "bytes_sent_mb": round(net.bytes_sent / (1024 ** 2), 2),
            "bytes_recv_mb": round(net.bytes_recv / (1024 ** 2), 2),
        }
