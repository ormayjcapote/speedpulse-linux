"""Application entrypoint for SpeedPulse on CachyOS Linux."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, Gtk  # noqa: E402

from speedpulse import __app_id__  # noqa: E402
from speedpulse.config import AppConfig  # noqa: E402
from speedpulse.window import SpeedPulseWindow  # noqa: E402

ICONS_DIR = Path(__file__).resolve().parent.parent / "assets" / "icons"


class SpeedPulseApplication(Adw.Application):
    def __init__(self, demo: bool = False, lang: str | None = None) -> None:
        super().__init__(application_id=__app_id__, flags=Gio.ApplicationFlags.FLAGS_NONE)
        self.demo = demo
        self.lang = lang
        self._window: SpeedPulseWindow | None = None

    def do_activate(self) -> None:
        if self._window is None:
            disp = Gdk.Display.get_default()
            if disp is not None:
                Gtk.IconTheme.get_for_display(disp).add_search_path(str(ICONS_DIR))
            cfg = AppConfig.load()
            if self.demo:
                cfg.demo_mode = True
            if self.lang in ("es", "en"):
                cfg.language = self.lang
            self._window = SpeedPulseWindow(self, cfg)
            self._window.set_icon_name(__app_id__)
        self._window.present()


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="speedpulse-linux")
    p.add_argument("--demo", action="store_true")
    p.add_argument("--lang", choices=("es", "en"), default=None)
    args, rem = p.parse_known_args(argv)
    return SpeedPulseApplication(demo=args.demo, lang=args.lang).run([sys.argv[0], *rem])
