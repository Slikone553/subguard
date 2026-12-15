import os
import requests


# ocisteni zadane domeny od protokolu a lomiteka
def vycisti_domenu(domena: str) -> str:
    cista = (domena or "").strip().lower()
    for prefix in ("https://", "http://", "www."):
        if cista.startswith(prefix):
            cista = cista[len(prefix):]
    return cista.split("/")[0].strip()


# ziskani URL loga pres Brandfetch Logo API nebo zalozni favicon s bezpecnym fallbackem
def ziskej_url_loga(domena: str) -> str:
    cista_domena = vycisti_domenu(domena)
    if not cista_domena or "." not in cista_domena:
        return ""

    # 1. primarni pokus pres Brandfetch CDN (pokud je v .env nastaven BRANDFETCH_CLIENT_ID)
    client_id = os.getenv("BRANDFETCH_CLIENT_ID", "").strip()
    if client_id:
        brandfetch_url = f"https://cdn.brandfetch.io/{cista_domena}/w/128/h/128?c={client_id}"
        try:
            resp = requests.get(brandfetch_url, timeout=4)
            if resp.status_code == 200 and resp.headers.get("Content-Type", "").startswith("image/"):
                return brandfetch_url
        except requests.RequestException:
            pass

    # 2. zalozni stazeni verejne ikony domeny (funguje i bez API klice)
    fallback_url = f"https://www.google.com/s2/favicons?domain={cista_domena}&sz=128"
    try:
        resp = requests.get(fallback_url, timeout=4)
        if resp.status_code == 200 and resp.headers.get("Content-Type", "").startswith("image/"):
            return fallback_url
    except requests.RequestException:
        pass

    # pri selhani vrati prazdny retezec a v sablone se zobrazi pismeno sluzby
    return ""