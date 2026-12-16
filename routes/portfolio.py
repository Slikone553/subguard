from datetime import date
from decimal import Decimal, InvalidOperation
from flask import Blueprint, render_template, request, redirect, url_for, flash, abort, jsonify
from flask_login import login_required, current_user
from extensions import db
from models import (
    KategorieSluzeb,
    KurzovniListekCnb,
    OsobniOdber,
    SablonaPoskytovatele,
    SablonaTarifu,
)
from services.cnb import synchronizuj_kurzy_cnb
from services.subscriptions import (
    aktualizuj_stavy_a_upominky,
    dny_do_terminu,
    vypocitej_mesicni_naklad_czk,
    vypocitej_usporu_pri_ukonceni,
)

portfolio_bp = Blueprint("portfolio", __name__)

POVOLENE_CYKLY = {"MESIC", "CTVRTLETI", "POLOLETI", "ROK"}
POVOLENE_STAVY = {"TRIAL", "AKTIVNI", "POZASTAVENO", "UKONCENO"}


# nacteni odberu s kontrolou vlastnictvi (ochrana proti cizimu pristupu)
def _nacti_vlastni_odber(odber_id):
    odber = db.session.get(OsobniOdber, odber_id)
    if not odber:
        abort(404)
    if odber.id_vlastnika != current_user.id_uctu:
        abort(403)
    return odber


# nacteni spolecnych dat pro formular pridani a upravy
def _data_pro_formular():
    kategorie = KategorieSluzeb.query.order_by(KategorieSluzeb.nazev_kategorie.asc()).all()
    meny = KurzovniListekCnb.query.order_by(KurzovniListekCnb.kod_meny.asc()).all()
    tarify = (
        SablonaTarifu.query.join(SablonaPoskytovatele)
        .filter(SablonaPoskytovatele.aktivni_v_katalogu.is_(True))
        .order_by(SablonaPoskytovatele.nazev_sluzby.asc(), SablonaTarifu.nazev_tarifu.asc())
        .all()
    )
    return kategorie, meny, tarify


# parsovani a validace dat z formulare predplatneho
def _zpracuj_formular(form):
    chyby = []
    oznaceni = form.get("vlastni_oznaceni", "").strip()
    if not oznaceni or len(oznaceni) > 80:
        chyby.append("Zadejte nazev sluzby (max 80 znaku).")

    id_kategorie = form.get("id_kategorie", type=int)
    if not id_kategorie or not db.session.get(KategorieSluzeb, id_kategorie):
        chyby.append("Vyberte platnou kategorii.")

    kod_meny = form.get("kod_meny", "CZK").strip().upper()
    if not db.session.get(KurzovniListekCnb, kod_meny):
        chyby.append("Vyberte platnou menu.")

    try:
        castka = Decimal(form.get("uctovana_castka", "").replace(",", "."))
        if castka <= 0:
            chyby.append("Castka musi byt kladne cislo.")
    except (InvalidOperation, AttributeError):
        castka = None
        chyby.append("Zadejte platnou castku.")

    cyklus = form.get("platebni_cyklus", "MESIC")
    if cyklus not in POVOLENE_CYKLY:
        chyby.append("Vyberte platny platebni cyklus.")

    # validace poctu podilniku v povolenem rozsahu 1 az 10
    podilnici = form.get("pocet_podilniku", type=int)
    if not podilnici or podilnici < 1 or podilnici > 10:
        chyby.append("Pocet podilniku musi byt mezi 1 a 10.")

    rezim_trial = form.get("rezim_free_trial") == "on"
    konec_trialu = None
    konec_trialu_str = form.get("konec_zkusebni_doby", "").strip()
    if rezim_trial:
        try:
            konec_trialu = date.fromisoformat(konec_trialu_str)
        except ValueError:
            chyby.append("U Free Trialu musite vyplnit datum konce zkusebni doby.")

    termin_platby = None
    termin_str = form.get("termin_dalsi_platby", "").strip()
    try:
        termin_platby = date.fromisoformat(termin_str)
    except ValueError:
        chyby.append("Zadejte platne datum dalsi platby.")

    id_sablony = form.get("id_sablony_tarifu", type=int) or None
    if id_sablony and not db.session.get(SablonaTarifu, id_sablony):
        id_sablony = None

    data = {
        "vlastni_oznaceni": oznaceni,
        "id_kategorie": id_kategorie,
        "id_sablony_tarifu": id_sablony,
        "kod_meny": kod_meny,
        "uctovana_castka": castka,
        "platebni_cyklus": cyklus,
        "pocet_podilniku": podilnici,
        "rezim_free_trial": rezim_trial,
        "konec_zkusebni_doby": konec_trialu,
        "termin_dalsi_platby": termin_platby,
    }
    return data, chyby


# prehled osobniho portfolia s filtrovanim
@portfolio_bp.route("/portfolio")
@login_required
def index():
    synchronizuj_kurzy_cnb()
    aktualizuj_stavy_a_upominky(current_user)

    stav = request.args.get("stav", "").strip().upper()
    kategorie_id = request.args.get("kategorie", type=int)
    hledat = request.args.get("q", "").strip()

    dotaz = OsobniOdber.query.filter_by(id_vlastnika=current_user.id_uctu)
    if stav in POVOLENE_STAVY:
        dotaz = dotaz.filter_by(stav_odberu=stav)
    else:
        stav = ""

    if kategorie_id:
        dotaz = dotaz.filter_by(id_kategorie=kategorie_id)
    if hledat:
        dotaz = dotaz.filter(OsobniOdber.vlastni_oznaceni.ilike(f"%{hledat}%"))

    odbery = dotaz.order_by(OsobniOdber.termin_dalsi_platby.asc()).all()

    # priprava vypoctenych metrik pro zobrazeni v sablone
    polozky = []
    celkem_mesicne_aktivni = Decimal("0.00")
    for o in odbery:
        mesicni_czk = vypocitej_mesicni_naklad_czk(o)
        if o.stav_odberu == "AKTIVNI":
            celkem_mesicne_aktivni += mesicni_czk
        polozky.append({
            "odber": o,
            "mesicni_czk": mesicni_czk,
            "dny_platba": dny_do_terminu(o.termin_dalsi_platby),
            "dny_trial": dny_do_terminu(o.konec_zkusebni_doby),
        })

    kategorie = KategorieSluzeb.query.order_by(KategorieSluzeb.nazev_kategorie.asc()).all()
    return render_template(
        "portfolio.html",
        polozky=polozky,
        kategorie=kategorie,
        vybrany_stav=stav,
        vybrana_kategorie=kategorie_id,
        hledat=hledat,
        celkem_mesicne_aktivni=celkem_mesicne_aktivni,
    )


# pridani noveho predplatneho (s moznosti predvyplneni z katalogu)
@portfolio_bp.route("/portfolio/novy", methods=["GET", "POST"])
@login_required
def add_subscription():
    kategorie, meny, tarify = _data_pro_formular()

    if request.method == "POST":
        data, chyby = _zpracuj_formular(request.form)
        if chyby:
            for c in chyby:
                flash(c, "danger")
            return render_template(
                "subscription_form.html",
                rezim="novy",
                odber=None,
                form_data=request.form,
                kategorie=kategorie,
                meny=meny,
                tarify=tarify,
            )

        novy = OsobniOdber(
            id_vlastnika=current_user.id_uctu,
            stav_odberu="TRIAL" if data["rezim_free_trial"] else "AKTIVNI",
            **data,
        )
        db.session.add(novy)
        db.session.commit()
        aktualizuj_stavy_a_upominky(current_user)
        flash("Predplatne bylo uspesne pridano do portfolia.", "success")
        return redirect(url_for("portfolio.index"))

    # volitelne predvyplneni pokud uzivatel prisel z detailu sluzby
    vybrany_tarif_id = request.args.get("tarif", type=int)
    predvyplneno = {}
    if vybrany_tarif_id:
        t = db.session.get(SablonaTarifu, vybrany_tarif_id)
        if t:
            predvyplneno = {
                "id_sablony_tarifu": str(t.id_tarifu),
                "vlastni_oznaceni": f"{t.poskytovatel.nazev_sluzby} – {t.nazev_tarifu}",
                "id_kategorie": str(t.poskytovatel.id_kategorie),
                "uctovana_castka": str(t.orientacni_cena),
                "kod_meny": t.kod_meny,
                "platebni_cyklus": t.vychozi_cyklus,
                "pocet_podilniku": str(t.doporuceny_pocet_osob),
            }

    return render_template(
        "subscription_form.html",
        rezim="novy",
        odber=None,
        form_data=predvyplneno,
        kategorie=kategorie,
        meny=meny,
        tarify=tarify,
    )


# uprava existujiciho predplatneho
@portfolio_bp.route("/portfolio/<int:odber_id>/upravit", methods=["GET", "POST"])
@login_required
def edit_subscription(odber_id):
    odber = _nacti_vlastni_odber(odber_id)
    kategorie, meny, tarify = _data_pro_formular()

    if request.method == "POST":
        data, chyby = _zpracuj_formular(request.form)
        if chyby:
            for c in chyby:
                flash(c, "danger")
            return render_template(
                "subscription_form.html",
                rezim="uprava",
                odber=odber,
                form_data=request.form,
                kategorie=kategorie,
                meny=meny,
                tarify=tarify,
            )

        for klic, hodnota in data.items():
            setattr(odber, klic, hodnota)

        # synchronizace stavu pri prepnuti rezimu free trial
        if odber.rezim_free_trial and odber.stav_odberu != "UKONCENO":
            odber.stav_odberu = "TRIAL"
        elif not odber.rezim_free_trial and odber.stav_odberu == "TRIAL":
            odber.stav_odberu = "AKTIVNI"

        db.session.commit()
        aktualizuj_stavy_a_upominky(current_user)
        flash("Zmeny v predplatnem byly ulozeny.", "success")
        return redirect(url_for("portfolio.index"))

    return render_template(
        "subscription_form.html",
        rezim="uprava",
        odber=odber,
        form_data={},
        kategorie=kategorie,
        meny=meny,
        tarify=tarify,
    )


# zmena stavu predplatneho (pozastavit, obnovit, ukoncit)
@portfolio_bp.route("/portfolio/<int:odber_id>/stav", methods=["POST"])
@login_required
def change_status(odber_id):
    odber = _nacti_vlastni_odber(odber_id)
    novy_stav = request.form.get("novy_stav", "").strip().upper()

    if novy_stav not in {"AKTIVNI", "POZASTAVENO", "UKONCENO"}:
        flash("Neplatna zmena stavu.", "danger")
        return redirect(url_for("portfolio.index"))

    if novy_stav == "UKONCENO":
        odber.usetrena_castka = vypocitej_usporu_pri_ukonceni(odber)
        odber.datum_ukonceni = date.today()
        odber.rezim_free_trial = False
        odber.stav_odberu = "UKONCENO"
        flash(
            f"Odber {odber.vlastni_oznaceni} byl ukoncen. Usetreno: {odber.usetrena_castka} Kc.",
            "info",
        )
    elif novy_stav == "POZASTAVENO":
        odber.stav_odberu = "POZASTAVENO"
        flash(f"Odber {odber.vlastni_oznaceni} byl pozastaven.", "warning")
    elif novy_stav == "AKTIVNI":
        odber.stav_odberu = "AKTIVNI"
        odber.datum_ukonceni = None
        flash(f"Odber {odber.vlastni_oznaceni} byl obnoven.", "success")

    db.session.commit()
    return redirect(url_for("portfolio.index"))


# smazani predplatneho z portfolia
@portfolio_bp.route("/portfolio/<int:odber_id>/smazat", methods=["POST"])
@login_required
def delete_subscription(odber_id):
    odber = _nacti_vlastni_odber(odber_id)
    nazev = odber.vlastni_oznaceni
    db.session.delete(odber)
    db.session.commit()
    flash(f"Predplatne {nazev} bylo odstraneno.", "secondary")
    return redirect(url_for("portfolio.index"))


# json endpoint pro predvyplneni formulare ze sablony tarifu
@portfolio_bp.route("/portfolio/tarif/<int:tarif_id>")
@login_required
def tariff_json(tarif_id):
    tarif = db.session.get(SablonaTarifu, tarif_id)
    if not tarif:
        return jsonify({"error": "Tarif nenalezen"}), 404

    return jsonify({
        "vlastni_oznaceni": f"{tarif.poskytovatel.nazev_sluzby} – {tarif.nazev_tarifu}",
        "id_kategorie": tarif.poskytovatel.id_kategorie,
        "uctovana_castka": str(tarif.orientacni_cena),
        "kod_meny": tarif.kod_meny,
        "platebni_cyklus": tarif.vychozi_cyklus,
        "pocet_podilniku": tarif.doporuceny_pocet_osob,
    })