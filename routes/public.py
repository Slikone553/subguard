from decimal import Decimal
from flask import Blueprint, render_template, request, abort, jsonify
from models import KategorieSluzeb, SablonaPoskytovatele, SablonaTarifu

public_bp = Blueprint("public", __name__)


# vrati nejlevnejsi tarif daneho poskytovatele pro zobrazeni na kartach
def nejnizsi_tarif(poskytovatel):
    if not poskytovatel.tarify:
        return None
    return min(poskytovatel.tarify, key=lambda t: t.orientacni_cena)


# uvodni stranka s prehledem oblibenych sablon
@public_bp.route("/")
def index():
    sablony = (
        SablonaPoskytovatele.query.filter_by(aktivni_v_katalogu=True)
        .order_by(SablonaPoskytovatele.id_poskytovatele.asc())
        .limit(6)
        .all()
    )
    oblibene = [(s, nejnizsi_tarif(s)) for s in sablony]
    return render_template("index.html", oblibene=oblibene)


# verejny adresar poskytovatelu s vyhledavanim a filtrem kategorii
@public_bp.route("/adresar")
def catalog():
    kategorie_id = request.args.get("kategorie", type=int)
    hledat = request.args.get("q", "").strip()

    dotaz = SablonaPoskytovatele.query.filter_by(aktivni_v_katalogu=True)
    if kategorie_id:
        dotaz = dotaz.filter_by(id_kategorie=kategorie_id)
    if hledat:
        dotaz = dotaz.filter(SablonaPoskytovatele.nazev_sluzby.ilike(f"%{hledat}%"))

    sablony = dotaz.order_by(SablonaPoskytovatele.nazev_sluzby.asc()).all()
    polozky = [(s, nejnizsi_tarif(s)) for s in sablony]
    kategorie = KategorieSluzeb.query.order_by(KategorieSluzeb.nazev_kategorie.asc()).all()

    return render_template(
        "catalog.html",
        polozky=polozky,
        kategorie=kategorie,
        vybrana_kategorie=kategorie_id,
        hledat=hledat,
    )


# detail poskytovatele vcetne tabulky orientacnich tarifu
@public_bp.route("/adresar/<int:poskytovatel_id>")
def provider_detail(poskytovatel_id):
    poskytovatel = SablonaPoskytovatele.query.filter_by(
        id_poskytovatele=poskytovatel_id, aktivni_v_katalogu=True
    ).first()
    if not poskytovatel:
        abort(404)

    # vypocet orientacniho podilu na osobu u sdilenych tarifu
    tarify_s_podilem = []
    for t in poskytovatel.tarify:
        osob = max(t.doporuceny_pocet_osob, 1)
        podil = (t.orientacni_cena / Decimal(osob)).quantize(Decimal("0.01"))
        tarify_s_podilem.append((t, podil))

    return render_template(
        "provider_detail.html",
        poskytovatel=poskytovatel,
        tarify_s_podilem=tarify_s_podilem,
    )


# zobrazeni verejne kalkulacky predplatnych
@public_bp.route("/kalkulacka")
def calculator():
    tarify = (
        SablonaTarifu.query.join(SablonaPoskytovatele)
        .filter(SablonaPoskytovatele.aktivni_v_katalogu.is_(True))
        .order_by(SablonaPoskytovatele.nazev_sluzby.asc(), SablonaTarifu.orientacni_cena.asc())
        .all()
    )
    return render_template("calculator.html", tarify=tarify)


# json endpoint pro vypocet nakladu v kalkulacce
@public_bp.route("/kalkulacka/vypocet", methods=["POST"])
def calculator_compute():
    data = request.get_json(silent=True) or {}
    tarif_ids = data.get("tarif_ids", [])

    # validace poctu osob v rozsahu 1 az 10
    try:
        pocet_osob = int(data.get("pocet_osob", 1))
    except (TypeError, ValueError):
        pocet_osob = 1
    pocet_osob = max(1, min(10, pocet_osob))

    if not isinstance(tarif_ids, list) or not tarif_ids:
        return jsonify({
            "mesicne_celkem": 0.0,
            "rocne_celkem": 0.0,
            "na_osobu": 0.0,
            "pocet_osob": pocet_osob,
        })

    tarify = SablonaTarifu.query.filter(SablonaTarifu.id_tarifu.in_(tarif_ids)).all()
    mesicne_celkem = Decimal("0.00")

    # prepocet kazdeho tarifu na mesicni naklad v CZK podle kurzu
    for t in tarify:
        kurz = t.mena.kurz_vuci_czk if t.mena else Decimal("1.0000")
        mesice = Decimal("12") if t.vychozi_cyklus == "ROK" else Decimal("1")
        mesicne_celkem += (t.orientacni_cena * kurz) / mesice

    rocne_celkem = mesicne_celkem * Decimal("12")
    na_osobu = mesicne_celkem / Decimal(pocet_osob)

    return jsonify({
        "mesicne_celkem": float(mesicne_celkem.quantize(Decimal("0.01"))),
        "rocne_celkem": float(rocne_celkem.quantize(Decimal("0.01"))),
        "na_osobu": float(na_osobu.quantize(Decimal("0.01"))),
        "pocet_osob": pocet_osob,
    })