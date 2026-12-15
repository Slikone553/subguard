from decimal import Decimal
from flask import Blueprint, render_template, request, abort, jsonify
from models import KategorieSluzeb, SablonaPoskytovatele, SablonaTarifu

public_bp = Blueprint("public", __name__)


def nejnizsi_tarif(poskytovatel):
    if not poskytovatel.tarify:
        return None
    return min(poskytovatel.tarify, key=lambda t: t.orientacni_cena)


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


@public_bp.route("/adresar/<int:poskytovatel_id>")
def provider_detail(poskytovatel_id):
    poskytovatel = SablonaPoskytovatele.query.filter_by(
        id_poskytovatele=poskytovatel_id, aktivni_v_katalogu=True
    ).first()
    if not poskytovatel:
        abort(404)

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