from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
import requests
from extensions import db
from models import KurzovniListekCnb

CNB_URL = (
    "https://www.cnb.cz/cs/financni-trhy/devizovy-trh/"
    "kurzy-devizoveho-trhu/kurzy-devizoveho-trhu/denni_kurz.txt"
)
PODPOROVANE_MENY = {"EUR", "USD"}


# pomocna funkce pro sjednoceni casove zony z sqlite
def _sjednot_utc(dt):
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


# stazeni aktualnich kurzu z CNB s 24h cache a bezpecnym fallbackem
def synchronizuj_kurzy_cnb(vynutit=False):
    nyni = datetime.now(timezone.utc)

    # pokud neni vynuceno, overime stari posledni synchronizace (cache 24 hodin)
    if not vynutit:
        eur = db.session.get(KurzovniListekCnb, "EUR")
        if eur and eur.datum_synchronizace:
            posledni = _sjednot_utc(eur.datum_synchronizace)
            if (nyni - posledni) < timedelta(hours=24):
                return False

    try:
        odpoved = requests.get(CNB_URL, timeout=5)
        odpoved.raise_for_status()
        radky = odpoved.text.splitlines()
    except requests.RequestException:
        # pri vypadku CNB zustavaji v databazi posledni ulozene kurzy
        return False

    # prvni dva radky souboru CNB jsou datum a hlavicka
    aktualizovano = False
    for radek in radky[2:]:
        casti = radek.split("|")
        if len(casti) < 5:
            continue

        kod = casti[3].strip().upper()
        if kod not in PODPOROVANE_MENY:
            continue

        try:
            mnozstvi = Decimal(casti[2].strip().replace(",", "."))
            hodnota = Decimal(casti[4].strip().replace(",", "."))
            kurz = (hodnota / mnozstvi).quantize(Decimal("0.0001"))
        except (InvalidOperation, ZeroDivisionError):
            continue

        zaznam = db.session.get(KurzovniListekCnb, kod)
        if zaznam:
            zaznam.kurz_vuci_czk = kurz
            zaznam.datum_synchronizace = nyni
        else:
            db.session.add(
                KurzovniListekCnb(
                    kod_meny=kod,
                    kurz_vuci_czk=kurz,
                    datum_synchronizace=nyni,
                )
            )
        aktualizovano = True

    # zajisteni ze CZK ma vzdy kurz 1.0000
    czk = db.session.get(KurzovniListekCnb, "CZK")
    if czk:
        czk.kurz_vuci_czk = Decimal("1.0000")
        if aktualizovano:
            czk.datum_synchronizace = nyni
    else:
        db.session.add(
            KurzovniListekCnb(
                kod_meny="CZK",
                kurz_vuci_czk=Decimal("1.0000"),
                datum_synchronizace=nyni,
            )
        )

    if aktualizovano:
        db.session.commit()
    return aktualizovano