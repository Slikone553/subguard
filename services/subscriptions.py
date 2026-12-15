from datetime import date
from decimal import Decimal
from extensions import db
from models import UpominkaPlatby

# pocet mesicu pro kazdy platebni cyklus
MESICE_CYKLU = {
    "MESIC": Decimal("1"),
    "CTVRTLETI": Decimal("3"),
    "POLOLETI": Decimal("6"),
    "ROK": Decimal("12"),
}


# vypocet osobniho podilu za jeden platebni cyklus v CZK
def vypocitej_platbu_v_czk(odber):
    kurz = odber.mena.kurz_vuci_czk if odber.mena else Decimal("1.0000")
    podilnici = Decimal(max(odber.pocet_podilniku or 1, 1))
    return ((odber.uctovana_castka * kurz) / podilnici).quantize(Decimal("0.01"))


# vypocet cisteho mesicniho nakladu uzivatele v CZK
def vypocitej_mesicni_naklad_czk(odber):
    platba_czk = vypocitej_platbu_v_czk(odber)
    mesice = MESICE_CYKLU.get(odber.platebni_cyklus, Decimal("1"))
    return (platba_czk / mesice).quantize(Decimal("0.01"))


# vypocet usetrene castky pri ukonceni predplatneho nebo free trialu
def vypocitej_usporu_pri_ukonceni(odber):
    # u zruseneho trialu se zachrani cela prvni uctovana platba
    if odber.stav_odberu == "TRIAL" or odber.rezim_free_trial:
        return vypocitej_platbu_v_czk(odber)
    # u bezneho predplatneho se zapocita usetreny mesicni naklad
    return vypocitej_mesicni_naklad_czk(odber)


# pocet dnu do zadaneho data (zaporne cislo znamena po terminu)
def dny_do_terminu(cilove_datum):
    if not cilove_datum:
        return None
    return (cilove_datum - date.today()).days


# automaticke prepnuti proslych trialu a vytvoreni chybejicich upominek
def aktualizuj_stavy_a_upominky(ucet):
    dnes = date.today()
    predstih = max(ucet.dny_predstihu_upominky or 3, 0)
    zmena = False

    for odber in ucet.odbery:
        # 1. pokud skoncil free trial, prepneme odber na aktivni
        if (
            odber.stav_odberu == "TRIAL"
            and odber.konec_zkusebni_doby
            and odber.konec_zkusebni_doby < dnes
        ):
            odber.stav_odberu = "AKTIVNI"
            odber.rezim_free_trial = False
            zmena = True

        # 2. vytvoreni upominky pro blizici se konec free trialu
        if odber.stav_odberu == "TRIAL" and odber.konec_zkusebni_doby:
            dny = (odber.konec_zkusebni_doby - dnes).days
            if 0 <= dny <= predstih:
                existuje = UpominkaPlatby.query.filter_by(
                    id_uctu=ucet.id_uctu,
                    id_odberu=odber.id_odberu,
                    typ_udalosti="KONEC_TRIALU",
                    datum_udalosti=odber.konec_zkusebni_doby,
                ).first()
                if not existuje:
                    db.session.add(
                        UpominkaPlatby(
                            id_uctu=ucet.id_uctu,
                            id_odberu=odber.id_odberu,
                            typ_udalosti="KONEC_TRIALU",
                            text_upozorneni=(
                                f"Free Trial u sluzby {odber.vlastni_oznaceni} "
                                f"konci {odber.konec_zkusebni_doby.strftime('%d.%m.%Y')}."
                            ),
                            datum_udalosti=odber.konec_zkusebni_doby,
                            precteno_v_aplikaci=False,
                        )
                    )
                    zmena = True

        # 3. vytvoreni upominky pro blizici se platbu u aktivniho odberu
        if odber.stav_odberu == "AKTIVNI" and odber.termin_dalsi_platby:
            dny = (odber.termin_dalsi_platby - dnes).days
            if 0 <= dny <= predstih:
                existuje = UpominkaPlatby.query.filter_by(
                    id_uctu=ucet.id_uctu,
                    id_odberu=odber.id_odberu,
                    typ_udalosti="BLIZICI_SE_PLATBA",
                    datum_udalosti=odber.termin_dalsi_platby,
                ).first()
                if not existuje:
                    castka_czk = vypocitej_platbu_v_czk(odber)
                    db.session.add(
                        UpominkaPlatby(
                            id_uctu=ucet.id_uctu,
                            id_odberu=odber.id_odberu,
                            typ_udalosti="BLIZICI_SE_PLATBA",
                            text_upozorneni=(
                                f"Blizi se platba za {odber.vlastni_oznaceni} "
                                f"({castka_czk} Kc) dne {odber.termin_dalsi_platby.strftime('%d.%m.%Y')}."
                            ),
                            datum_udalosti=odber.termin_dalsi_platby,
                            precteno_v_aplikaci=False,
                        )
                    )
                    zmena = True

    if zmena:
        db.session.commit()