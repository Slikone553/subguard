import os
import requests
from flask import current_app

BRANDFETCH_API_URL = "https://api.brandfetch.io/v2/brands/{domain}"


# ocisteni zadane domeny od protokolu a cesty
def vycisti_domenu(domena: str) -> str:
    cista = (domena or "").strip().lower()
    for prefix in ("https://", "http://", "www."):
        if cista.startswith(prefix):
            cista = cista[len(prefix):]
    return cista.split("/")[0].strip()


# nacteni API klice z konfigurace Flasku nebo prostredi (.env)
def _ziskej_api_klic() -> str:
    klic = ""
    try:
        klic = current_app.config.get("BRANDFETCH_API_KEY") or ""
    except RuntimeError:
        klic = ""
    if not klic:
        klic = os.getenv("BRANDFETCH_API_KEY", "")
    return klic.strip()


# vyber nejvhodnejsi verejne URL obrazku z odpovedi Brandfetch API
def _vyber_url_z_odpovedi(data: dict) -> str:
    loga = data.get("logos") or []
    preferovane_typy = ("icon", "symbol", "logo")
    preferovane_formaty = ("png", "svg", "webp", "jpeg")

    for typ in preferovane_typy:
        for logo in loga:
            if logo.get("type") != typ:
                continue
            formaty = logo.get("formats") or []
            for fmt_typ in preferovane_formaty:
                for fmt in formaty:
                    src = (fmt.get("src") or "").strip()
                    if src.startswith("https://") and fmt.get("format") == fmt_typ:
                        return src
            # kdyz neni preferovany format, vezmeme prvni platny https odkaz
            for fmt in formaty:
                src = (fmt.get("src") or "").strip()
                if src.startswith("https://"):
                    return src
    return ""


# serverove stazeni URL loga pres Brandfetch API; pri chybe vraci "" (zobrazi se pismeno)
def ziskej_url_loga(domena: str) -> str:
    cista_domena = vycisti_domenu(domena)
    if not cista_domena or "." not in cista_domena:
        return ""

    api_klic = _ziskej_api_klic()
    if not api_klic:
        # bez nastaveneho klice zustava zalozni pismeno sluzby
        return ""

    try:
        resp = requests.get(
            BRANDFETCH_API_URL.format(domain=cista_domena),
            headers={"Authorization": f"Bearer {api_klic}"},
            timeout=5,
        )
        if resp.status_code != 200:
            return ""
        url = _vyber_url_z_odpovedi(resp.json())
    except (requests.RequestException, ValueError):
        return ""

    # pojistka aby se API klic nikdy nedostal do URL v prohlizeci
    if not url or api_klic in url:
        return ""

    return url