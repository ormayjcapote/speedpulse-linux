"""SpeedPulse for CachyOS Linux — Native GTK4 + Libadwaita + Cairo Internet Speed Test."""

from urllib.parse import urlencode

__app_name__ = "SpeedPulse"
__app_id__ = "org.cachyos.speedpulse"
__version__ = "1.0.0"

DEVELOPER_PAYPAL_EMAIL = "ormayjcapote@gmail.com"


def build_paypal_donate_url(amount_usd: int | None = None, lang: str = "es") -> str:
    item_name = (
        "Donation to SpeedPulse for CachyOS Linux"
        if lang == "en"
        else "Donación a SpeedPulse para CachyOS Linux"
    )
    params = {
        "business": DEVELOPER_PAYPAL_EMAIL,
        "currency_code": "USD",
        "item_name": item_name,
    }
    if amount_usd is not None and amount_usd > 0:
        params["amount"] = str(int(amount_usd))
    return f"https://www.paypal.com/donate/?{urlencode(params)}"
