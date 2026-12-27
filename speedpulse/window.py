"""Main Apple-inspired GTK4/Libadwaita window for SpeedPulse on CachyOS."""

from __future__ import annotations

import threading
import webbrowser
from pathlib import Path
from typing import List, Optional, Tuple

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, GLib, Gtk  # noqa: E402

from speedpulse import DEVELOPER_PAYPAL_EMAIL, __app_name__, __version__, build_paypal_donate_url  # noqa: E402
from speedpulse.config import (  # noqa: E402
    AppConfig,
    SpeedRecord,
    export_history_csv,
    load_history,
    save_history,
    tr,
)
from speedpulse.engine import SpeedTestRunner  # noqa: E402
from speedpulse.widgets import SpeedometerGauge, ThroughputSparkline  # noqa: E402

ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets" / "icons"

BASE_CSS = """
window, .sp-window { font-family: "SF Pro Display", "Adwaita Sans", "Inter", sans-serif; }
.tabular { font-feature-settings: "tnum" 1; }
.sp-header { min-height: 48px; padding: 4px 12px; box-shadow: none; }
.sp-title { font-size: 17px; font-weight: 700; letter-spacing: -0.02em; }
.sp-sub { font-size: 12px; font-weight: 500; opacity: 0.62; }
.sp-sec { font-size: 10.5px; font-weight: 700; letter-spacing: 0.08em; opacity: 0.52; }
.sp-card { border-radius: 18px; padding: 18px; }
.sp-metric-val { font-size: 28px; font-weight: 800; letter-spacing: -0.03em; font-feature-settings: "tnum" 1; }
.sp-metric-unit { font-size: 12px; font-weight: 600; opacity: 0.58; }
.sp-dl { color: #0A84FF; }
.sp-ul { color: #30D158; }
.sp-ping { color: #FF9F0A; }
.sp-jitter { color: #BF5AF2; }
button.sp-btn { border-radius: 999px; padding: 5px 13px; font-size: 12px; font-weight: 600; min-height: 30px; box-shadow: none; }
button.sp-primary {
    border-radius: 999px; padding: 10px 28px; font-size: 14px; font-weight: 700; min-height: 42px;
    border: none; background-image: linear-gradient(180deg, #1E90FF, #007AFF); color: #FFFFFF;
    box-shadow: 0 5px 16px rgba(10, 132, 255, 0.36);
}
button.sp-primary label { color: #FFFFFF; }
button.sp-donate {
    border-radius: 999px; padding: 5px 13px; font-size: 12px; font-weight: 600; min-height: 30px;
    background-color: rgba(255, 55, 95, 0.14); border: 1px solid rgba(255, 55, 95, 0.35); color: #FF375F;
}
.sp-hist-row { border-radius: 12px; padding: 9px 14px; margin-bottom: 5px; }
.sp-mono { font-family: "SF Mono", "Adwaita Mono", monospace; font-size: 13px; font-weight: 600; }
.sp-seg { border-radius: 12px; padding: 3px; }
button.sp-seg-btn { border-radius: 9px; padding: 6px 12px; font-size: 12px; font-weight: 600; border: none; background: transparent; box-shadow: none; }
button.sp-seg-btn.active { background-color: #0A84FF; color: #FFFFFF; }
button.sp-seg-btn.active label { color: #FFFFFF; }
"""

DARK_CSS = BASE_CSS + """
window, .sp-window { background-color: #121216; color: #F5F5F7; }
.sp-header { background-color: #19191E; border-bottom: 1px solid rgba(255,255,255,0.07); }
.sp-card { background-color: #1D1D23; border: 1px solid rgba(255,255,255,0.085); box-shadow: 0 8px 24px rgba(0,0,0,0.30); }
.sp-hist-row { background-color: rgba(255,255,255,0.04); border: 1px solid rgba(255,255,255,0.06); }
button.sp-btn { background-color: rgba(255,255,255,0.07); border: 1px solid rgba(255,255,255,0.09); color: #F5F5F7; }
.sp-seg { background-color: #131317; border: 1px solid rgba(255,255,255,0.07); }
button.sp-seg-btn:not(.active), button.sp-seg-btn:not(.active) label { color: rgba(245,245,247,0.82); }
"""

LIGHT_CSS = BASE_CSS + """
window, .sp-window { background-color: #F5F5F7; color: #1D1D1F; }
.sp-header { background-color: #FBFBFD; border-bottom: 1px solid rgba(0,0,0,0.07); }
.sp-card { background-color: #FFFFFF; border: 1px solid rgba(0,0,0,0.065); box-shadow: 0 4px 18px rgba(0,0,0,0.045); }
.sp-hist-row { background-color: #F2F2F7; border: 1px solid rgba(0,0,0,0.05); }
button.sp-btn, button.sp-btn label { background-color: #EFEFF4; border: 1px solid rgba(0,0,0,0.07); color: #1D1D1F; }
.sp-seg { background-color: #E6E6EC; }
button.sp-seg-btn:not(.active), button.sp-seg-btn:not(.active) label { color: #1D1D1F; }
"""


class SpeedPulseWindow(Adw.ApplicationWindow):
    def __init__(self, app: Adw.Application, config: AppConfig) -> None:
        super().__init__(application=app, title=tr(config.language, "window_title"))
        self.set_default_size(940, 740)
        self.set_size_request(760, 620)
        self.add_css_class("sp-window")

        self.config = config
        self._history: List[SpeedRecord] = load_history()
        self._runner: Optional[SpeedTestRunner] = None
        self._running = False
        self._phase = "idle"

        self._css = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(), self._css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )

        self._build_ui()
        self._apply_theme(self.config.theme == "dark")
        self._apply_language()
        self._render_history()

    @property
    def lang(self) -> str:
        return self.config.language

    def t(self, key: str, **kw) -> str:
        return tr(self.lang, key, **kw)

    def _build_ui(self) -> None:
        self.toast_overlay = Adw.ToastOverlay()
        self.set_content(self.toast_overlay)
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.toast_overlay.set_child(root)

        hdr = Adw.HeaderBar()
        hdr.add_css_class("sp-header")
        hdr.set_show_end_title_buttons(True)

        tbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        icon_p = ASSETS_DIR / "org.cachyos.speedpulse-64.png"
        if icon_p.exists():
            img = Gtk.Image.new_from_file(str(icon_p))
            img.set_pixel_size(26)
            tbox.append(img)
        tl = Gtk.Label(label=__app_name__)
        tl.add_css_class("sp-title")
        tbox.append(tl)
        hdr.set_title_widget(tbox)

        self.demo_btn = Gtk.Button()
        self.demo_btn.add_css_class("sp-btn")
        self.demo_btn.connect("clicked", self._on_toggle_demo)
        hdr.pack_start(self.demo_btn)

        self.theme_btn = Gtk.Button()
        self.theme_btn.add_css_class("sp-btn")
        self.theme_btn.connect("clicked", self._on_toggle_theme)
        hdr.pack_end(self.theme_btn)

        self.lang_btn = Gtk.Button()
        self.lang_btn.add_css_class("sp-btn")
        self.lang_btn.connect("clicked", self._on_toggle_lang)
        hdr.pack_end(self.lang_btn)

        self.donate_btn = Gtk.Button()
        self.donate_btn.add_css_class("sp-donate")
        self.donate_btn.connect("clicked", lambda _b: self.show_donate_dialog())
        hdr.pack_end(self.donate_btn)
        root.append(hdr)

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_vexpand(True)
        root.append(scroll)

        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
        body.set_margin_top(20)
        body.set_margin_bottom(22)
        body.set_margin_start(24)
        body.set_margin_end(24)
        scroll.set_child(body)

        # Hero Card: Gauge + Sparkline + Start button
        hero = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=24)
        hero.add_css_class("sp-card")
        body.append(hero)

        self.gauge = SpeedometerGauge(size=244)
        self.gauge.set_valign(Gtk.Align.CENTER)
        hero.append(self.gauge)

        hero_r = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        hero_r.set_hexpand(True)
        hero_r.set_valign(Gtk.Align.CENTER)
        hero.append(hero_r)

        # 2x2 Bento Metric Tiles inside Hero
        grid = Gtk.Grid(column_spacing=12, row_spacing=12, column_homogeneous=True)
        dl_box, self.dl_lbl, self.dl_val = self._make_tile("sp-dl", "Mbps")
        ul_box, self.ul_lbl, self.ul_val = self._make_tile("sp-ul", "Mbps")
        ping_box, self.ping_lbl, self.ping_val = self._make_tile("sp-ping", "ms")
        jitter_box, self.jitter_lbl, self.jitter_val = self._make_tile("sp-jitter", "ms")

        grid.attach(dl_box, 0, 0, 1, 1)
        grid.attach(ul_box, 1, 0, 1, 1)
        grid.attach(ping_box, 0, 1, 1, 1)
        grid.attach(jitter_box, 1, 1, 1, 1)
        hero_r.append(grid)

        self.spark = ThroughputSparkline()
        hero_r.append(self.spark)

        btn_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.start_btn = Gtk.Button()
        self.start_btn.add_css_class("sp-primary")
        self.start_btn.connect("clicked", self._on_start_or_stop)
        btn_row.append(self.start_btn)
        hero_r.append(btn_row)

        # History Card
        hist_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        hist_card.add_css_class("sp-card")
        body.append(hist_card)

        hhdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.hist_hdr_lbl = Gtk.Label(xalign=0.0)
        self.hist_hdr_lbl.add_css_class("sp-sec")
        self.hist_hdr_lbl.set_hexpand(True)
        self.export_btn = Gtk.Button()
        self.export_btn.add_css_class("sp-btn")
        self.export_btn.connect("clicked", self._on_export_csv)
        self.clear_btn = Gtk.Button()
        self.clear_btn.add_css_class("sp-btn")
        self.clear_btn.connect("clicked", self._on_clear_history)
        hhdr.append(self.hist_hdr_lbl)
        hhdr.append(self.export_btn)
        hhdr.append(self.clear_btn)
        hist_card.append(hhdr)

        self.hist_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        hist_card.append(self.hist_box)

    def _make_tile(self, accent_cls: str, unit: str) -> Tuple[Gtk.Box, Gtk.Label, Gtk.Label]:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        box.add_css_class("sp-hist-row")
        lbl = Gtk.Label(xalign=0.0)
        lbl.add_css_class("sp-sub")
        vrow = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        val = Gtk.Label(label="—", xalign=0.0)
        val.add_css_class("sp-metric-val")
        val.add_css_class(accent_cls)
        ulbl = Gtk.Label(label=unit, xalign=0.0)
        ulbl.add_css_class("sp-metric-unit")
        ulbl.set_valign(Gtk.Align.END)
        ulbl.set_margin_bottom(4)
        vrow.append(val)
        vrow.append(ulbl)
        box.append(lbl)
        box.append(vrow)
        return box, lbl, val

    def _apply_theme(self, dark: bool) -> None:
        self.config.theme = "dark" if dark else "light"
        Adw.StyleManager.get_default().set_color_scheme(
            Adw.ColorScheme.FORCE_DARK if dark else Adw.ColorScheme.FORCE_LIGHT
        )
        self._css.load_from_string(DARK_CSS if dark else LIGHT_CSS)
        self.gauge.set_theme(dark)
        self.theme_btn.set_label(self.t("btn_theme_light") if dark else self.t("btn_theme_dark"))

    def _apply_language(self) -> None:
        self.set_title(self.t("window_title"))
        self.demo_btn.set_label(self.t("btn_demo_on") if self.config.demo_mode else self.t("btn_demo_off"))
        self.theme_btn.set_label(self.t("btn_theme_light") if self.config.theme == "dark" else self.t("btn_theme_dark"))
        self.lang_btn.set_label(self.t("btn_lang"))
        self.donate_btn.set_label(self.t("btn_donate"))
        self.dl_lbl.set_label(self.t("lbl_download"))
        self.ul_lbl.set_label(self.t("lbl_upload"))
        self.ping_lbl.set_label(self.t("lbl_ping"))
        self.jitter_lbl.set_label(self.t("lbl_jitter"))
        self.start_btn.set_label(self.t("btn_stop") if self._running else self.t("btn_start"))
        self.hist_hdr_lbl.set_label(self.t("sec_history"))
        self.export_btn.set_label(self.t("btn_export"))
        self.clear_btn.set_label(self.t("btn_clear"))
        self.gauge.set_value(self.gauge._target_mbps, self._phase, self.t(f"phase_{self._phase}"))

    def _toast(self, msg: str) -> None:
        toast = Adw.Toast.new(msg)
        toast.set_timeout(3)
        self.toast_overlay.add_toast(toast)

    def _on_toggle_theme(self, _b: Gtk.Button) -> None:
        self._apply_theme(self.config.theme != "dark")
        self.config.save()

    def _on_toggle_lang(self, _b: Gtk.Button) -> None:
        self.config.language = "en" if self.config.language == "es" else "es"
        self.config.save()
        self._apply_language()
        self._render_history()
        self._toast(self.t("toast_lang"))

    def _on_toggle_demo(self, _b: Gtk.Button) -> None:
        self.config.demo_mode = not self.config.demo_mode
        self.config.save()
        self._apply_language()

    def _on_start_or_stop(self, _b: Gtk.Button) -> None:
        if self._running and self._runner:
            self._runner.cancel()
            self._running = False
            self._phase = "idle"
            self.start_btn.set_label(self.t("btn_start"))
            self.gauge.set_value(0.0, "idle", self.t("phase_idle"))
            return

        self._running = True
        self.start_btn.set_label(self.t("btn_stop"))
        self.spark.clear()
        self.dl_val.set_label("—")
        self.ul_val.set_label("—")
        self.ping_val.set_label("—")
        self.jitter_val.set_label("—")

        runner = SpeedTestRunner(demo_mode=self.config.demo_mode)
        self._runner = runner

        def on_phase(ph: str) -> None:
            def _u() -> bool:
                self._phase = ph
                self.gauge.set_value(self.gauge._target_mbps, ph, self.t(f"phase_{ph}"))
                return False

            GLib.idle_add(_u)

        def on_ping(p: float, j: float) -> None:
            def _u() -> bool:
                self.ping_val.set_label(f"{p:.1f}")
                self.jitter_val.set_label(f"{j:.1f}")
                return False

            GLib.idle_add(_u)

        def on_sample(ph: str, mbps: float) -> None:
            def _u() -> bool:
                self.gauge.set_value(mbps, ph, self.t(f"phase_{ph}"))
                self.spark.push(mbps, is_upload=(ph == "upload"))
                if ph == "download":
                    self.dl_val.set_label(f"{mbps:.1f}")
                else:
                    self.ul_val.set_label(f"{mbps:.1f}")
                return False

            GLib.idle_add(_u)

        def on_done(dl: float, ul: float, ping: float, jitter: float, server: str) -> None:
            def _u() -> bool:
                self._running = False
                self._phase = "done"
                self.start_btn.set_label(self.t("btn_start"))
                self.dl_val.set_label(f"{dl:.1f}")
                self.ul_val.set_label(f"{ul:.1f}")
                self.ping_val.set_label(f"{ping:.1f}")
                self.jitter_val.set_label(f"{jitter:.1f}")
                self.gauge.set_value(dl, "download", self.t("phase_done"))
                rec = SpeedRecord.now(dl, ul, ping, jitter, server)
                self._history.insert(0, rec)
                save_history(self._history)
                self._render_history()
                return False

            GLib.idle_add(_u)

        def on_err(err: str) -> None:
            def _u() -> bool:
                self._running = False
                self._phase = "idle"
                self.start_btn.set_label(self.t("btn_start"))
                self.gauge.set_value(0.0, "idle", self.t("phase_idle"))
                self._toast(self.t("toast_err", err=err))
                return False

            GLib.idle_add(_u)

        threading.Thread(
            target=runner.run,
            args=(on_phase, on_sample, on_ping, on_done, on_err),
            daemon=True,
        ).start()

    def _render_history(self) -> None:
        c = self.hist_box.get_first_child()
        while c is not None:
            n = c.get_next_sibling()
            self.hist_box.remove(c)
            c = n

        if not self._history:
            lbl = Gtk.Label(label=self.t("empty_history"), xalign=0.0)
            lbl.add_css_class("sp-sub")
            self.hist_box.append(lbl)
            return

        for rec in self._history[:8]:
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
            row.add_css_class("sp-hist-row")
            ts = Gtk.Label(label=rec.timestamp, xalign=0.0)
            ts.add_css_class("sp-sub")
            ts.add_css_class("tabular")
            ts.set_hexpand(True)
            dl = Gtk.Label(label=f"↓ {rec.download_mbps:.1f} Mbps")
            dl.add_css_class("sp-dl")
            dl.add_css_class("tabular")
            ul = Gtk.Label(label=f"↑ {rec.upload_mbps:.1f} Mbps")
            ul.add_css_class("sp-ul")
            ul.add_css_class("tabular")
            pg = Gtk.Label(label=f"{rec.ping_ms:.1f} ms")
            pg.add_css_class("sp-ping")
            pg.add_css_class("tabular")
            for w in (ts, dl, ul, pg):
                row.append(w)
            self.hist_box.append(row)

    def _on_export_csv(self, _b: Gtk.Button) -> None:
        out = Path.home() / "speedpulse-history.csv"
        if export_history_csv(self._history, out):
            self._toast(self.t("toast_exported", path=str(out)))

    def _on_clear_history(self, _b: Gtk.Button) -> None:
        self._history.clear()
        save_history(self._history)
        self._render_history()
        self._toast(self.t("toast_cleared"))

    def show_donate_dialog(self) -> Gtk.Window:
        dialog = Adw.Window(transient_for=self, modal=True, title=self.t("donate_title"), resizable=False)
        dialog.set_default_size(420, -1)
        dialog.add_css_class("sp-window")
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        dialog.set_content(outer)
        hdr = Adw.HeaderBar()
        hdr.add_css_class("sp-header")
        hdr.set_show_end_title_buttons(True)
        hdr.set_title_widget(Gtk.Label(label=self.t("donate_header")))
        outer.append(hdr)

        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=13)
        body.set_margin_top(18); body.set_margin_bottom(20); body.set_margin_start(22); body.set_margin_end(22)
        outer.append(body)

        icon_p = ASSETS_DIR / "org.cachyos.speedpulse-128.png"
        if icon_p.exists():
            im = Gtk.Image.new_from_file(str(icon_p)); im.set_pixel_size(68); im.set_halign(Gtk.Align.CENTER)
            body.append(im)
        h = Gtk.Label(label=self.t("donate_heading")); h.add_css_class("sp-title"); h.set_halign(Gtk.Align.CENTER)
        d = Gtk.Label(label=self.t("donate_desc"), wrap=True, justify=Gtk.Justification.CENTER); d.add_css_class("sp-sub")
        body.append(h); body.append(d)

        sel: List[Optional[int]] = [5]
        seg = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=3); seg.add_css_class("sp-seg"); seg.set_homogeneous(True)
        btns = []
        def _pick(v):
            sel[0] = v
            for ov, b in btns:
                b.add_css_class("active") if ov == v else b.remove_css_class("active")
        for ov, ol in ((3, "$3"), (5, "$5"), (10, "$10"), (None, self.t("donate_free"))):
            b = Gtk.Button(label=ol); b.add_css_class("sp-seg-btn")
            if ov == 5: b.add_css_class("active")
            b.connect("clicked", lambda _b, v=ov: _pick(v))
            seg.append(b); btns.append((ov, b))
        body.append(seg)

        prow = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10); prow.add_css_class("sp-hist-row")
        em = Gtk.Label(label=DEVELOPER_PAYPAL_EMAIL, xalign=0.0, selectable=True); em.add_css_class("sp-mono"); em.set_hexpand(True)
        cbtn = Gtk.Button(label=self.t("donate_copy")); cbtn.add_css_class("sp-btn")
        cbtn.connect("clicked", lambda _b: (Gdk.Display.get_default().get_clipboard().set(DEVELOPER_PAYPAL_EMAIL), self._toast(self.t("toast_copied", email=DEVELOPER_PAYPAL_EMAIL))))
        prow.append(em); prow.append(cbtn); body.append(prow)

        cta = Gtk.Button(label=self.t("donate_cta")); cta.add_css_class("sp-primary")
        def _go(_b):
            url = build_paypal_donate_url(sel[0], self.lang)
            try: Gtk.UriLauncher.new(url).launch(dialog, None, None, None)
            except Exception: webbrowser.open(url)
            self._toast(self.t("toast_paypal")); dialog.close()
        cta.connect("clicked", _go); body.append(cta)
        dialog.present()
        return dialog
