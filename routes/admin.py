from decimal import Decimal, InvalidOperation
from functools import wraps
from flask import Blueprint, render_template, request, redirect, url_for, flash, abort
from flask_login import login_required, current_user
from extensions import db
from models import (
    KategorieSluzeb,
    KurzovniListekCnb,
    OsobniOdber,
    SablonaPoskytovatele,
    SablonaTarifu,
    UzivatelskyUcet,
)
from services.brandfetch import vycisti_domenu, ziskej_url_loga
from services.cnb import synchronizuj_kurzy_cnb

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


# dekorator pro overeni role administratora (vraci 403 beznym uzivatelum)
def admin_required(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin:
            abort(403)
        return func(*args, **kwargs)
    return wrapper


# hlavni stranka administrace (kurzy CNB, sablony sluzeb, uzivatele)
@admin_bp.route("/")
@login_required
@admin_required
def index():
    kurzy = KurzovniListekCnb.query.order_by(KurzovniListekCnb.kod_meny.asc()).all()
    kategorie = KategorieSluzeb.query.order_by(KategorieSluzeb.nazev_kategorie.asc()).all()
    poskytovatele = SablonaPoskytovatele.query.order_by(
        SablonaPoskytovatele.nazev_sluzby.asc()
    ).all()
    uzivatele = UzivatelskyUcet.query.order_by(UzivatelskyUcet.id_uctu.asc()).all()

    return render_template(
        "admin.html",
        kurzy=kurzy,
        kategorie=kategorie,
        poskytovatele=poskytovatele,
        uzivatele=uzivatele,
    )


# rucni vynucena synchronizace kurzu CNB
@admin_bp.route("/cnb-sync", methods=["POST"])
@login_required
@admin_required
def sync_cnb():
    uspech = synchronizuj_kurzy_cnb(vynutit=True)
    if uspech:
        flash("Kurzovni listek CNB byl uspesne aktualizovan.", "success")
    else:
        flash("Nepodarilo se stahnout kurzy z CNB, zustaly puvodni hodnoty.", "warning")
    return redirect(url_for("admin.index"))


# hromadne nacteni log pro vsechny poskytovatele v katalogu
@admin_bp.route("/loga-sync", methods=["POST"])
@login_required
@admin_required
def sync_logos():
    poskytovatele = SablonaPoskytovatele.query.all()
    pocet = 0
    for p in poskytovatele:
        nove_logo = ziskej_url_loga(p.webova_domena)
        if nove_logo:
            p.url_loga = nove_logo
            pocet += 1
    db.session.commit()
    flash(f"Byla aktualizovana loga u {pocet} poskytovatelu.", "success")
    return redirect(url_for("admin.index"))


# pridani nove sablony poskytovatele s automatickym stazenim loga
@admin_bp.route("/poskytovatel/novy", methods=["POST"])
@login_required
@admin_required
def add_provider():
    nazev = request.form.get("nazev_sluzby", "").strip()
    domena = vycisti_domenu(request.form.get("webova_domena", ""))
    id_kategorie = request.form.get("id_kategorie", type=int)
    url_spravy = request.form.get("url_spravy_odberu", "").strip() or None

    if not nazev or not domena or not id_kategorie:
        flash("Vyplnte nazev sluzby, domenu a kategorii.", "danger")
        return redirect(url_for("admin.index"))

    if not db.session.get(KategorieSluzeb, id_kategorie):
        flash("Vybrana kategorie neexistuje.", "danger")
        return redirect(url_for("admin.index"))

    if SablonaPoskytovatele.query.filter_by(webova_domena=domena).first():
        flash("Poskytovatel s touto domenou uz v katalogu existuje.", "danger")
        return redirect(url_for("admin.index"))

    url_loga = ziskej_url_loga(domena)
    novy = SablonaPoskytovatele(
        id_kategorie=id_kategorie,
        nazev_sluzby=nazev,
        webova_domena=domena,
        url_loga=url_loga,
        url_spravy_odberu=url_spravy,
        aktivni_v_katalogu=True,
    )
    db.session.add(novy)
    db.session.commit()
    flash(f"Poskytovatel {nazev} byl pridan. Nyni mu muzete pridat orientacni tarify.", "success")
    return redirect(url_for("admin.edit_provider", poskytovatel_id=novy.id_poskytovatele))


# uprava poskytovatele a sprava jeho orientacnich tarifu
@admin_bp.route("/poskytovatel/<int:poskytovatel_id>", methods=["GET", "POST"])
@login_required
@admin_required
def edit_provider(poskytovatel_id):
    poskytovatel = db.session.get(SablonaPoskytovatele, poskytovatel_id)
    if not poskytovatel:
        abort(404)

    if request.method == "POST":
        nazev = request.form.get("nazev_sluzby", "").strip()
        domena = vycisti_domenu(request.form.get("webova_domena", ""))
        id_kategorie = request.form.get("id_kategorie", type=int)
        url_spravy = request.form.get("url_spravy_odberu", "").strip() or None
        aktivni = request.form.get("aktivni_v_katalogu") == "1"
        obnovit_logo = request.form.get("obnovit_logo") == "1"

        if not nazev or not domena or not id_kategorie:
            flash("Vyplnte vsechna povinna pole.", "danger")
            return redirect(url_for("admin.edit_provider", poskytovatel_id=poskytovatel_id))

        duplicita = SablonaPoskytovatele.query.filter(
            SablonaPoskytovatele.webova_domena == domena,
            SablonaPoskytovatele.id_poskytovatele != poskytovatel_id,
        ).first()
        if duplicita:
            flash("Tuto domenu uz pouziva jiny poskytovatel.", "danger")
            return redirect(url_for("admin.edit_provider", poskytovatel_id=poskytovatel_id))

        domena_zmenena = domena != poskytovatel.webova_domena
        poskytovatel.nazev_sluzby = nazev
        poskytovatel.webova_domena = domena
        poskytovatel.id_kategorie = id_kategorie
        poskytovatel.url_spravy_odberu = url_spravy
        poskytovatel.aktivni_v_katalogu = aktivni

        if domena_zmenena or obnovit_logo:
            poskytovatel.url_loga = ziskej_url_loga(domena)

        db.session.commit()
        flash("Udaje poskytovatele byly ulozeny.", "success")
        return redirect(url_for("admin.edit_provider", poskytovatel_id=poskytovatel_id))

    kategorie = KategorieSluzeb.query.order_by(KategorieSluzeb.nazev_kategorie.asc()).all()
    meny = KurzovniListekCnb.query.order_by(KurzovniListekCnb.kod_meny.asc()).all()
    return render_template(
        "admin_provider.html",
        poskytovatel=poskytovatel,
        kategorie=kategorie,
        meny=meny,
    )


# rychle prepnuti viditelnosti poskytovatele ve verejnem katalogu
@admin_bp.route("/poskytovatel/<int:poskytovatel_id>/aktivni", methods=["POST"])
@login_required
@admin_required
def toggle_provider(poskytovatel_id):
    poskytovatel = db.session.get(SablonaPoskytovatele, poskytovatel_id)
    if not poskytovatel:
        abort(404)

    poskytovatel.aktivni_v_katalogu = not poskytovatel.aktivni_v_katalogu
    db.session.commit()
    stav_text = "zobrazen v katalogu" if poskytovatel.aktivni_v_katalogu else "skryt z katalogu"
    flash(f"Poskytovatel {poskytovatel.nazev_sluzby} byl {stav_text}.", "info")
    return redirect(url_for("admin.index"))


# pridani noveho orientacniho tarifu k poskytovateli
@admin_bp.route("/poskytovatel/<int:poskytovatel_id>/tarif/novy", methods=["POST"])
@login_required
@admin_required
def add_tariff(poskytovatel_id):
    poskytovatel = db.session.get(SablonaPoskytovatele, poskytovatel_id)
    if not poskytovatel:
        abort(404)

    nazev = request.form.get("nazev_tarifu", "").strip()
    kod_meny = request.form.get("kod_meny", "CZK").strip().upper()
    cyklus = request.form.get("vychozi_cyklus", "MESIC")
    osob = request.form.get("doporuceny_pocet_osob", type=int) or 1

    try:
        cena = Decimal(request.form.get("orientacni_cena", "").replace(",", "."))
        if cena <= 0:
            raise InvalidOperation
    except (InvalidOperation, AttributeError):
        flash("Zadejte platnou kladnou cenu tarifu.", "danger")
        return redirect(url_for("admin.edit_provider", poskytovatel_id=poskytovatel_id))

    if not nazev or cyklus not in {"MESIC", "ROK"} or not db.session.get(KurzovniListekCnb, kod_meny):
        flash("Vyplnte spravne vsechna pole tarifu.", "danger")
        return redirect(url_for("admin.edit_provider", poskytovatel_id=poskytovatel_id))

    osob = max(1, min(20, osob))
    db.session.add(
        SablonaTarifu(
            id_poskytovatele=poskytovatel_id,
            kod_meny=kod_meny,
            nazev_tarifu=nazev,
            orientacni_cena=cena.quantize(Decimal("0.01")),
            vychozi_cyklus=cyklus,
            doporuceny_pocet_osob=osob,
        )
    )
    db.session.commit()
    flash(f"Tarif {nazev} byl pridan.", "success")
    return redirect(url_for("admin.edit_provider", poskytovatel_id=poskytovatel_id))


# smazani orientacniho tarifu (bezpecne odpojeni od existujicich odberu)
@admin_bp.route("/tarif/<int:tarif_id>/smazat", methods=["POST"])
@login_required
@admin_required
def delete_tariff(tarif_id):
    tarif = db.session.get(SablonaTarifu, tarif_id)
    if not tarif:
        abort(404)

    poskytovatel_id = tarif.id_poskytovatele
    OsobniOdber.query.filter_by(id_sablony_tarifu=tarif_id).update({"id_sablony_tarifu": None})
    db.session.delete(tarif)
    db.session.commit()
    flash("Tarif byl odstranen.", "secondary")
    return redirect(url_for("admin.edit_provider", poskytovatel_id=poskytovatel_id))


# blokovani nebo odblokovani uzivatelskeho uctu
@admin_bp.route("/uzivatel/<int:ucet_id>/stav", methods=["POST"])
@login_required
@admin_required
def toggle_user(ucet_id):
    ucet = db.session.get(UzivatelskyUcet, ucet_id)
    if not ucet:
        abort(404)

    if ucet.id_uctu == current_user.id_uctu:
        flash("Nemuzete zablokovat svuj vlastni administratorsky ucet.", "danger")
        return redirect(url_for("admin.index"))

    ucet.aktivni_ucet = not ucet.aktivni_ucet
    db.session.commit()
    stav_text = "odblokovan" if ucet.aktivni_ucet else "zablokovan"
    flash(f"Ucet {ucet.prezdivka} byl {stav_text}.", "info")
    return redirect(url_for("admin.index"))