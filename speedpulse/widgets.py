"""60 FPS Apple-style Cairo Speedometer Gauge & Live Throughput Sparkline for SpeedPulse."""

from __future__ import annotations

import math
from collections import deque
from typing import Deque, Optional

import cairo
import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gdk, Gtk  # noqa: E402


def _speed_to_fraction(mbps: float) -> float:
    """Non-linear Apple-style speedometer scale (0..1000 Mbps feels smooth across 10–1000 Mbps)."""
    if mbps <= 0:
        return 0.0
    # Logarithmic mapping: 0 -> 0.0, 50 -> 0.45, 250 -> 0.72, 1000 -> 1.0
    return max(0.0, min(1.0, math.log1p(mbps / 12.0) / math.log1p(1000.0 / 12.0)))


class SpeedometerGauge(Gtk.DrawingArea):
    """Smooth 60 FPS Apple-aesthetic circular arc speedometer gauge."""

    def __init__(self, size: int = 250) -> None:
        super().__init__()
        self.set_content_width(size)
        self.set_content_height(size)
        self.set_draw_func(self._on_draw)

        self._target_mbps = 0.0
        self._display_mbps = 0.0
        self._phase = "idle"
        self._phase_label = "Listo"
        self._dark = True
        self._last_us: Optional[int] = None
        self.add_tick_callback(self._on_tick)

    def set_theme(self, dark: bool) -> None:
        self._dark = dark
        self.queue_draw()

    def set_value(self, mbps: float, phase: str, label: str) -> None:
        self._target_mbps = max(0.0, float(mbps))
        self._phase = phase
        self._phase_label = label

    def _on_tick(self, _w: Gtk.Widget, clock: Gdk.FrameClock) -> bool:
        now = clock.get_frame_time()
        dt = 1.0 / 60.0 if self._last_us is None else max(0.001, min(0.05, (now - self._last_us) / 1e6))
        self._last_us = now
        self._display_mbps += (self._target_mbps - self._display_mbps) * min(1.0, dt * 9.0)
        self.queue_draw()
        return True

    def _on_draw(self, _a: Gtk.DrawingArea, cr: cairo.Context, width: int, height: int) -> None:
        cr.set_antialias(cairo.ANTIALIAS_BEST)
        cx, cy = width / 2.0, height / 2.0
        r = min(width, height) * 0.42

        start_a = math.radians(135.0)
        sweep_total = math.radians(270.0)
        end_a = start_a + sweep_total

        # Track arc
        cr.set_line_width(16.0)
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.set_source_rgba(1.0, 1.0, 1.0, 0.09) if self._dark else cr.set_source_rgba(0.0, 0.0, 0.0, 0.08)
        cr.arc(cx, cy, r, start_a, end_a)
        cr.stroke()

        # Accent colors: Cyan/Blue for Download, Apple Green for Upload
        if self._phase == "upload":
            c1, c2 = (0.19, 0.82, 0.35), (0.35, 0.90, 0.65)
        else:
            c1, c2 = (0.04, 0.52, 1.0), (0.35, 0.78, 0.98)

        frac = _speed_to_fraction(self._display_mbps)
        if frac > 0.005:
            cur_end = start_a + sweep_total * frac
            # Glow halo
            cr.set_line_width(26.0)
            cr.set_source_rgba(c1[0], c1[1], c1[2], 0.16)
            cr.arc(cx, cy, r, start_a, cur_end)
            cr.stroke()

            grad = cairo.LinearGradient(cx - r, cy + r, cx + r, cy - r)
            grad.add_color_stop_rgb(0.0, *c1)
            grad.add_color_stop_rgb(1.0, *c2)
            cr.set_line_width(16.0)
            cr.set_source(grad)
            cr.arc(cx, cy, r, start_a, cur_end)
            cr.stroke()

            # Luminous tip dot
            tx = cx + math.cos(cur_end) * r
            ty = cy + math.sin(cur_end) * r
            cr.arc(tx, ty, 6.0, 0, 2 * math.pi)
            cr.set_source_rgb(1.0, 1.0, 1.0)
            cr.fill()

        # Scale ticks (0, 25, 100, 250, 500, 1000)
        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        cr.set_font_size(10.5)
        for mark in (0, 25, 100, 250, 500, 1000):
            mf = _speed_to_fraction(float(mark))
            ang = start_a + sweep_total * mf
            mx = cx + math.cos(ang) * (r - 24)
            my = cy + math.sin(ang) * (r - 24)
            lbl = f"{mark}"
            ext = cr.text_extents(lbl)
            cr.set_source_rgba(0.9, 0.92, 0.96, 0.42) if self._dark else cr.set_source_rgba(0.15, 0.15, 0.2, 0.45)
            cr.move_to(mx - ext.width / 2.0, my + ext.height / 2.0)
            cr.show_text(lbl)

        # Center large tabular Mbps readout
        val_txt = f"{self._display_mbps:.1f}" if self._display_mbps < 100 else f"{int(round(self._display_mbps))}"
        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(46.0)
        ext = cr.text_extents(val_txt)
        cr.set_source_rgb(0.96, 0.97, 0.99) if self._dark else cr.set_source_rgb(0.11, 0.11, 0.13)
        cr.move_to(cx - ext.width / 2.0 - ext.x_bearing, cy + 4)
        cr.show_text(val_txt)

        cr.set_font_size(14.5)
        u_ext = cr.text_extents("Mbps")
        cr.set_source_rgba(0.85, 0.88, 0.95, 0.55) if self._dark else cr.set_source_rgba(0.15, 0.15, 0.2, 0.55)
        cr.move_to(cx - u_ext.width / 2.0, cy + 28)
        cr.show_text("Mbps")

        # Bottom phase caption
        cr.set_font_size(12.0)
        p_ext = cr.text_extents(self._phase_label)
        cr.set_source_rgb(*c2) if self._phase in ("download", "upload") else (
            cr.set_source_rgba(0.85, 0.88, 0.95, 0.65) if self._dark else cr.set_source_rgba(0.15, 0.15, 0.2, 0.65)
        )
        cr.move_to(cx - p_ext.width / 2.0, cy + r * 0.82)
        cr.show_text(self._phase_label)


class ThroughputSparkline(Gtk.DrawingArea):
    """Real-time live throughput wave graph."""

    def __init__(self) -> None:
        super().__init__()
        self.set_content_height(64)
        self.set_hexpand(True)
        self.set_draw_func(self._on_draw)
        self._vals: Deque[float] = deque(maxlen=40)
        self._color = (0.04, 0.52, 1.0)

    def clear(self) -> None:
        self._vals.clear()
        self.queue_draw()

    def push(self, mbps: float, is_upload: bool = False) -> None:
        self._color = (0.19, 0.82, 0.35) if is_upload else (0.04, 0.52, 1.0)
        self._vals.append(max(0.0, float(mbps)))
        self.queue_draw()

    def _on_draw(self, _a: Gtk.DrawingArea, cr: cairo.Context, width: int, height: int) -> None:
        if len(self._vals) < 2:
            return
        cr.set_antialias(cairo.ANTIALIAS_BEST)
        vals = list(self._vals)
        vmax = max(max(vals) * 1.15, 20.0)
        step = width / max(1, len(vals) - 1)
        pts = [(i * step, height - 4 - (v / vmax) * (height - 10)) for i, v in enumerate(vals)]

        cr.move_to(pts[0][0], height)
        for px, py in pts:
            cr.line_to(px, py)
        cr.line_to(pts[-1][0], height)
        cr.close_path()

        g = cairo.LinearGradient(0, 0, 0, height)
        g.add_color_stop_rgba(0.0, *self._color, 0.32)
        g.add_color_stop_rgba(1.0, *self._color, 0.0)
        cr.set_source(g)
        cr.fill()

        cr.move_to(pts[0][0], pts[0][1])
        for px, py in pts[1:]:
            cr.line_to(px, py)
        cr.set_source_rgb(*self._color)
        cr.set_line_width(2.4)
        cr.set_line_join(cairo.LINE_JOIN_ROUND)
        cr.stroke()
