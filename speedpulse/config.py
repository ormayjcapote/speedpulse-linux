"""Persistent configuration, test history, CSV export, and ES/EN i18n for SpeedPulse."""

from __future__ import annotations

import csv
import json
import locale
import os
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Dict, List

CONFIG_DIR = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "speedpulse-linux"
CONFIG_PATH = CONFIG_DIR / "config.json"
HISTORY_PATH = CONFIG_DIR / "history.json"


def detect_system_language() -> str:
    for var in ("LC_ALL", "LC_MESSAGES", "LANG"):
        v = os.environ.get(var, "").lower()
        if v.startswith("es"):
            return "es"
        if v.startswith("en"):
            return "en"
    try:
        if (locale.getlocale()[0] or "").lower().startswith("en"):
            return "en"
    except Exception:
        pass
    return "es"


STRINGS: Dict[str, Dict[str, str]] = {
    "es": {
        "window_title": "SpeedPulse — Test de Velocidad",
        "brand_sub": "Test de Internet · v{version}",
        "btn_start": "Iniciar Test",
        "btn_stop": "Detener",
        "btn_export": "Exportar CSV",
        "btn_clear": "Limpiar",
        "btn_theme_light": "Claro",
        "btn_theme_dark": "Oscuro",
        "btn_lang": "EN",
        "btn_donate": "♥ Donar",
        "btn_demo_on": "Simulación Activa",
        "btn_demo_off": "Modo Demo",
        "phase_idle": "Listo para medir",
        "phase_ping": "Midiendo Ping y Jitter…",
        "phase_download": "Midiendo Descarga…",
        "phase_upload": "Midiendo Subida…",
        "phase_done": "Prueba completada",
        "lbl_download": "Descarga",
        "lbl_upload": "Subida",
        "lbl_ping": "Ping",
        "lbl_jitter": "Jitter",
        "sec_history": "HISTORIAL RECIENTE",
        "empty_history": "Aún no hay pruebas guardadas. Pulsa Iniciar Test para comenzar.",
        "toast_exported": "Historial exportado a {path}",
        "toast_cleared": "Historial limpiado.",
        "toast_lang": "Idioma cambiado a Español.",
        "toast_err": "Error de red: {err}",
        "toast_copied": "Copiado: {email}",
        "toast_paypal": "Abriendo PayPal en tu navegador… ¡Gracias por tu apoyo!",
        "donate_title": "Apoyar a SpeedPulse",
        "donate_header": "Donar al desarrollador",
        "donate_heading": "Apoya SpeedPulse para CachyOS",
        "donate_desc": "SpeedPulse es 100 % gratuito y sin anuncios. Si te ayuda a medir tu conexión, puedes invitar un café al desarrollador por PayPal.",
        "donate_free": "Libre",
        "donate_account": "Cuenta PayPal",
        "donate_copy": "Copiar",
        "donate_cta": "Donar con PayPal",
    },
    "en": {
        "window_title": "SpeedPulse — Internet Speed Test",
        "brand_sub": "Internet Speed Test · v{version}",
        "btn_start": "Start Test",
        "btn_stop": "Stop",
        "btn_export": "Export CSV",
        "btn_clear": "Clear",
        "btn_theme_light": "Light",
        "btn_theme_dark": "Dark",
        "btn_lang": "ES",
        "btn_donate": "♥ Donate",
        "btn_demo_on": "Demo Active",
        "btn_demo_off": "Demo Mode",
        "phase_idle": "Ready to measure",
        "phase_ping": "Measuring Ping & Jitter…",
        "phase_download": "Measuring Download…",
        "phase_upload": "Measuring Upload…",
        "phase_done": "Test complete",
        "lbl_download": "Download",
        "lbl_upload": "Upload",
        "lbl_ping": "Ping",
        "lbl_jitter": "Jitter",
        "sec_history": "RECENT HISTORY",
        "empty_history": "No tests saved yet. Click Start Test to begin.",
        "toast_exported": "History exported to {path}",
        "toast_cleared": "History cleared.",
        "toast_lang": "Language switched to English.",
        "toast_err": "Network error: {err}",
        "toast_copied": "Copied: {email}",
        "toast_paypal": "Opening PayPal in your browser… Thank you for your support!",
        "donate_title": "Support SpeedPulse",
        "donate_header": "Support the Developer",
        "donate_heading": "Support SpeedPulse for CachyOS",
        "donate_desc": "SpeedPulse is 100% free with zero ads. If it helps test your connection, you can buy the developer a coffee via PayPal.",
        "donate_free": "Custom",
        "donate_account": "PayPal Account",
        "donate_copy": "Copy",
        "donate_cta": "Donate with PayPal",
    },
}


def tr(lang: str, key: str, **kwargs) -> str:
    table = STRINGS["en"] if lang == "en" else STRINGS["es"]
    txt = table.get(key) or STRINGS["es"].get(key) or key
    return txt.format(**kwargs) if kwargs else txt


@dataclass
class SpeedRecord:
    timestamp: str
    download_mbps: float
    upload_mbps: float
    ping_ms: float
    jitter_ms: float
    server: str = "Cloudflare Edge"

    @classmethod
    def now(cls, dl: float, ul: float, ping: float, jitter: float, server: str = "Cloudflare Edge") -> "SpeedRecord":
        return cls(
            timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            download_mbps=round(dl, 2),
            upload_mbps=round(ul, 2),
            ping_ms=round(ping, 1),
            jitter_ms=round(jitter, 1),
            server=server,
        )


def load_history(path: Path = HISTORY_PATH) -> List[SpeedRecord]:
    if not path.exists():
        return []
    try:
        items = json.loads(path.read_text(encoding="utf-8"))
        return [SpeedRecord(**item) for item in items if isinstance(item, dict)]
    except Exception:
        return []


def save_history(records: List[SpeedRecord], path: Path = HISTORY_PATH) -> bool:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps([asdict(r) for r in records[:50]], indent=2), encoding="utf-8")
        return True
    except OSError:
        return False


def export_history_csv(records: List[SpeedRecord], out_path: Path) -> bool:
    try:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with out_path.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.writer(fh)
            writer.writerow(["Timestamp", "Download (Mbps)", "Upload (Mbps)", "Ping (ms)", "Jitter (ms)", "Server"])
            for r in records:
                writer.writerow([r.timestamp, r.download_mbps, r.upload_mbps, r.ping_ms, r.jitter_ms, r.server])
        return True
    except OSError:
        return False


@dataclass
class AppConfig:
    theme: str = "dark"
    language: str = field(default_factory=detect_system_language)
    demo_mode: bool = False

    def save(self, path: Path = CONFIG_PATH) -> bool:
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")
            return True
        except OSError:
            return False

    @classmethod
    def load(cls, path: Path = CONFIG_PATH) -> "AppConfig":
        if not path.exists():
            return cls()
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            valid = {f.name for f in cls.__dataclass_fields__.values()}  # type: ignore[attr-defined]
            return cls(**{k: v for k, v in raw.items() if k in valid})
        except Exception:
            return cls()
