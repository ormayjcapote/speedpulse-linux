"""Multi-stage Ping/Jitter/Download/Upload engine using Cloudflare Speed + Demo simulator."""

from __future__ import annotations

import math
import os
import random
import threading
import time
import urllib.error
import urllib.request
from typing import Callable, List, Tuple

USER_AGENT = "SpeedPulse-CachyOS/1.0"
CF_PING_URL = "https://speed.cloudflare.com/__down?bytes=0"
CF_DOWN_URL = "https://speed.cloudflare.com/__down?bytes=25000000"
CF_UP_URL = "https://speed.cloudflare.com/__up"


def compute_ping_and_jitter(samples_ms: List[float]) -> Tuple[float, float]:
    """Return (median_ping_ms, mean_absolute_jitter_ms)."""
    if not samples_ms:
        return 0.0, 0.0
    ordered = sorted(samples_ms)
    mid = len(ordered) // 2
    ping = ordered[mid] if len(ordered) % 2 == 1 else (ordered[mid - 1] + ordered[mid]) / 2.0
    if len(samples_ms) < 2:
        return round(ping, 1), 0.0
    diffs = [abs(b - a) for a, b in zip(samples_ms, samples_ms[1:])]
    jitter = sum(diffs) / len(diffs)
    return round(ping, 1), round(jitter, 1)


class SpeedTestRunner:
    """Runs Ping/Jitter, Download, and Upload tests with live progress callbacks."""

    def __init__(self, demo_mode: bool = False) -> None:
        self.demo_mode = demo_mode
        self._cancel = threading.Event()

    def cancel(self) -> None:
        self._cancel.set()

    def run(
        self,
        on_phase: Callable[[str], None],
        on_sample: Callable[[str, float], None],
        on_ping: Callable[[float, float], None],
        on_done: Callable[[float, float, float, float, str], None],
        on_error: Callable[[str], None],
    ) -> None:
        self._cancel.clear()
        if self.demo_mode:
            self._run_demo(on_phase, on_sample, on_ping, on_done)
            return

        try:
            # 1) Ping & Jitter
            on_phase("ping")
            rtts: List[float] = []
            for _ in range(6):
                if self._cancel.is_set():
                    return
                t0 = time.perf_counter()
                req = urllib.request.Request(CF_PING_URL, headers={"User-Agent": USER_AGENT})
                with urllib.request.urlopen(req, timeout=6.0) as resp:
                    resp.read(16)
                rtts.append((time.perf_counter() - t0) * 1000.0)
                p, j = compute_ping_and_jitter(rtts)
                on_ping(p, j)
            ping_ms, jitter_ms = compute_ping_and_jitter(rtts)

            # 2) Download (up to 7s or 25 MB)
            on_phase("download")
            dl_mbps = self._measure_download(on_sample)
            if self._cancel.is_set():
                return

            # 3) Upload (4 chunks of 2 MB, up to 6s)
            on_phase("upload")
            ul_mbps = self._measure_upload(on_sample)
            if self._cancel.is_set():
                return

            on_done(dl_mbps, ul_mbps, ping_ms, jitter_ms, "Cloudflare Edge")
        except (urllib.error.URLError, OSError) as exc:
            if not self._cancel.is_set():
                on_error(str(exc))

    def _measure_download(self, on_sample: Callable[[str, float], None]) -> float:
        req = urllib.request.Request(CF_DOWN_URL, headers={"User-Agent": USER_AGENT})
        total_bytes = 0
        start = time.perf_counter()
        last_emit = start
        latest_mbps = 0.0
        with urllib.request.urlopen(req, timeout=12.0) as resp:
            while not self._cancel.is_set():
                chunk = resp.read(131072)
                if not chunk:
                    break
                total_bytes += len(chunk)
                now = time.perf_counter()
                elapsed = now - start
                if elapsed > 0.08:
                    latest_mbps = (total_bytes * 8.0) / (elapsed * 1_000_000.0)
                    if now - last_emit >= 0.12:
                        on_sample("download", latest_mbps)
                        last_emit = now
                if elapsed >= 6.5:
                    break
        elapsed = max(0.05, time.perf_counter() - start)
        final_mbps = (total_bytes * 8.0) / (elapsed * 1_000_000.0)
        on_sample("download", final_mbps)
        return round(final_mbps, 2)

    def _measure_upload(self, on_sample: Callable[[str, float], None]) -> float:
        payload = os.urandom(1_500_000)
        total_bytes = 0
        start = time.perf_counter()
        for _ in range(4):
            if self._cancel.is_set():
                return 0.0
            req = urllib.request.Request(
                CF_UP_URL,
                data=payload,
                method="POST",
                headers={"User-Agent": USER_AGENT, "Content-Type": "application/octet-stream"},
            )
            with urllib.request.urlopen(req, timeout=10.0) as resp:
                resp.read(64)
            total_bytes += len(payload)
            elapsed = max(0.05, time.perf_counter() - start)
            mbps = (total_bytes * 8.0) / (elapsed * 1_000_000.0)
            on_sample("upload", mbps)
            if elapsed >= 5.5:
                break
        elapsed = max(0.05, time.perf_counter() - start)
        final_mbps = (total_bytes * 8.0) / (elapsed * 1_000_000.0)
        return round(final_mbps, 2)

    def _run_demo(self, on_phase, on_sample, on_ping, on_done) -> None:
        on_phase("ping")
        samples = []
        for _ in range(5):
            if self._cancel.is_set():
                return
            samples.append(random.uniform(11.0, 16.5))
            p, j = compute_ping_and_jitter(samples)
            on_ping(p, j)
            time.sleep(0.14)
        ping_ms, jitter_ms = compute_ping_and_jitter(samples)

        on_phase("download")
        peak_dl = random.uniform(340.0, 520.0)
        dl_final = peak_dl
        for i in range(1, 22):
            if self._cancel.is_set():
                return
            ramp = 1.0 - math.exp(-i / 4.5)
            dl_final = peak_dl * ramp + random.uniform(-12.0, 12.0)
            on_sample("download", max(1.0, dl_final))
            time.sleep(0.09)

        on_phase("upload")
        peak_ul = peak_dl * random.uniform(0.45, 0.72)
        ul_final = peak_ul
        for i in range(1, 18):
            if self._cancel.is_set():
                return
            ramp = 1.0 - math.exp(-i / 4.0)
            ul_final = peak_ul * ramp + random.uniform(-8.0, 8.0)
            on_sample("upload", max(1.0, ul_final))
            time.sleep(0.09)

        on_done(round(dl_final, 2), round(ul_final, 2), ping_ms, jitter_ms, "CachyOS Demo Edge")
