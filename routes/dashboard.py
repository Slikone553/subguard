from decimal import Decimal, InvalidOperation
from flask import Blueprint, render_template, request, redirect, url_for, flash, abort, jsonify
from flask_login import login_required, current_user
from extensions import db
from models import OsobniOdber, UpominkaPlatby, UzivatelskyUcet
from services.cnb import synchronizuj_kurzy_cnb
from services.security import hash_password, verify_password
from services.subscriptions import (
    aktualizuj_stavy_a_upominky,
    dny_do_terminu,
    vypocitej_mesicni_naklad_czk,
    vypocitej_platbu_v_czk,
)

dashboard_bp = Blueprint("dashboard", __name__)


# pomocna funkce pro sestaveni seznamu nadchazejicich udalosti (platby a trialy)
def _sestav_udalosti(odbery):
    udalosti = []
    for o in odbery:
        if o.stav_odberu == "TRIAL" and o.konec_zkusebni_doby:
            udalosti.append({
                "odber": o,
                "typ": "KONEC_TRIALU",
                "datum": o.konec_zkusebni_doby,
                "dny": dny_do_terminu(o.konec_zkusebni_doby),
                "castka_czk": vypocitej_platbu_v_czk(o),
            })
        elif o.stav_odberu == "AKTIVNI" and o.termin_dalsi_platby:
            udalosti.append({
                "odber": o,
                "typ": "PLATBA",
                "datum": o.termin_dalsi_platby,
                "dny": dny_do_terminu(o.termin_dalsi_platby),
                "castka_czk": vypocitej_platbu_v_czk(o),
            })

    udalosti.sort(key=lambda u: u["datum"])
    return udalosti


# hlavni financni prehled uzivatele (dashboard)
@dashboard_bp.route("/prehled")
@login_required
def index():
    synchronizuj_kurzy_cnb()
    aktualizuj_stavy_a_upominky(current_user)

    odbery = OsobniOdber.query.filter_by(id_vlastnika=current_user.id_uctu).all()

    mesicni_naklad = Decimal("0.00")
    celkova_uspora = Decimal("0.00")
    pocet_aktivnich = 0
    pocet_trialu = 0
    nejdrazsi_sluzba = None
    nejdrazsi_castka = Decimal("0.00")

    for o in odbery:
        if o.stav_odberu == "AKTIVNI":
            naklad = vypocitej_mesicni_naklad_czk(o)
            mesicni_naklad += naklad
            pocet_aktivnich += 1
            # vyhledani nejvyssiho mesicniho osobniho nakladu mezi aktivnimi sluzbami
            if naklad > nejdrazsi_castka:
                nejdrazsi_castka = naklad
                nejdrazsi_sluzba = {
                    "nazev": o.vlastni_oznaceni,
                    "castka": naklad,
                    "kategorie": o.kategorie.nazev_kategorie,
                }
        elif o.stav_odberu == "TRIAL":
            pocet_trialu += 1
        elif o.stav_odberu == "UKONCENO" and o.usetrena_castka:
            celkova_uspora += o.usetrena_castka

    rocni_projekce = (mesicni_naklad * Decimal("12")).quantize(Decimal("0.01"))

    # vyhodnoceni mesicniho rozpoctoveho stropu (Budget Cap 80 % a 100 %)
    strop_info = None
    if current_user.mesicni_strop and current_user.mesicni_strop > 0:
        procento = int(round((mesicni_naklad / current_user.mesicni_strop) * Decimal("100")))
        if procento >= 100:
            stav_stropu = "danger"
            zprava_stropu = "Prekrocili jste svuj mesicni rozpoctovy strop!"
        elif procento >= 80:
            stav_stropu = "warning"
            zprava_stropu = "Blizite se ke svemu mesicnimu rozpoctovemu stropu (nad 80 %)."
        else:
            stav_stropu = "success"
            zprava_stropu = "Vase mesicni naklady jsou v nastavenem limitu."

        strop_info = {
            "strop": current_user.mesicni_strop,
            "procento": procento,
            "sirka_baru": min(procento, 100),
            "stav": stav_stropu,
            "zprava": zprava_stropu,
        }

    blizici_se = _sestav_udalosti(odbery)[:5]
    neprectene = (
        UpominkaPlatby.query.filter_by(
            id_uctu=current_user.id_uctu, precteno_v_aplikaci=False
        )
        .order_by(UpominkaPlatby.datum_udalosti.asc())
        .all()
    )

    return render_template(
        "dashboard.html",
        mesicni_naklad=mesicni_naklad,
        rocni_projekce=rocni_projekce,
        celkova_uspora=celkova_uspora,
        pocet_aktivnich=pocet_aktivnich,
        pocet_trialu=pocet_trialu,
        nejdrazsi_sluzba=nejdrazsi_sluzba,
        strop_info=strop_info,
        blizici_se=blizici_se,
        neprectene=neprectene,
    )


# json endpoint s rozlozenim mesicnich nakladu podle kategorii pro Chart.js
@dashboard_bp.route("/prehled/graf-data")
@login_required
def chart_data():
    odbery = OsobniOdber.query.filter_by(
        id_vlastnika=current_user.id_uctu, stav_odberu="AKTIVNI"
    ).all()

    soucty = {}
    for o in odbery:
        nazev = o.kategorie.nazev_kategorie
        barva = o.kategorie.kod_barvy
        if nazev not in soucty:
            soucty[nazev] = {"castka": Decimal("0.00"), "barva": barva}
        soucty[nazev]["castka"] += vypocitej_mesicni_naklad_czk(o)

    labels = []
    values = []
    colors = []
    for nazev, info in sorted(soucty.items(), key=lambda x: x[1]["castka"], reverse=True):
        labels.append(nazev)
        values.append(float(info["castka"].quantize(Decimal("0.01"))))
        colors.append(info["barva"])

    return jsonify({"labels": labels, "values": values, "colors": colors})


# kalendar nadchazejicich plateb a sprava upominek
@dashboard_bp.route("/kalendar")
@login_required
def calendar():
    aktualizuj_stavy_a_upominky(current_user)

    odbery = OsobniOdber.query.filter_by(id_vlastnika=current_user.id_uctu).all()
    udalosti = _sestav_udalosti(odbery)

    upominky = (
        UpominkaPlatby.query.filter_by(id_uctu=current_user.id_uctu)
        .order_by(
            UpominkaPlatby.precteno_v_aplikaci.asc(),
            UpominkaPlatby.datum_udalosti.asc(),
        )
        .all()
    )

    return render_template("calendar.html", udalosti=udalosti, upominky=upominky)


# json endpoint pro oznaceni jedne upominky jako prectene
@dashboard_bp.route("/upominky/<int:upominka_id>/precteno", methods=["POST"])
@login_required
def mark_reminder_read(upominka_id):
    upominka = db.session.get(UpominkaPlatby, upominka_id)
    if not upominka:
        abort(404)
    if upominka.id_uctu != current_user.id_uctu:
        abort(403)

    upominka.precteno_v_aplikaci = True
    db.session.commit()

    zbyva = UpominkaPlatby.query.filter_by(
        id_uctu=current_user.id_uctu, precteno_v_aplikaci=False
    ).count()
    return jsonify({"ok": True, "id": upominka_id, "zbyva_neprectenych": zbyva})


# hromadne oznaceni vsech upominek jako prectenych
@dashboard_bp.route("/upominky/precist-vse", methods=["POST"])
@login_required
def mark_all_reminders_read():
    UpominkaPlatby.query.filter_by(
        id_uctu=current_user.id_uctu, precteno_v_aplikaci=False
    ).update({"precteno_v_aplikaci": True})
    db.session.commit()
    flash("Vsechny upominky byly oznaceny jako prectene.", "info")
    return redirect(url_for("dashboard.calendar"))


# nastaveni uctu (rozpoctovy strop, predstih upominek, zmena hesla)
@dashboard_bp.route("/nastaveni", methods=["GET", "POST"])
@login_required
def settings():
    if request.method == "POST":
        akce = request.form.get("akce", "")

        # aktualizace profilu a parametru rozpoctu
        if akce == "profil":
            prezdivka = request.form.get("prezdivka", "").strip()
            strop_str = request.form.get("mesicni_strop", "").strip().replace(",", ".")
            predstih = request.form.get("dny_predstihu_upominky", type=int)

            if not prezdivka or len(prezdivka) > 60:
                flash("Zadejte platnou prezdivku (max 60 znaku).", "danger")
                return redirect(url_for("dashboard.settings"))

            duplicita = UzivatelskyUcet.query.filter(
                UzivatelskyUcet.prezdivka == prezdivka,
                UzivatelskyUcet.id_uctu != current_user.id_uctu,
            ).first()
            if duplicita:
                flash("Tato prezdivka je uz obsazena.", "danger")
                return redirect(url_for("dashboard.settings"))

            novy_strop = None
            if strop_str:
                try:
                    novy_strop = Decimal(strop_str).quantize(Decimal("0.01"))
                    if novy_strop <= 0:
                        flash("Mesicni strop musi byt kladne cislo.", "danger")
                        return redirect(url_for("dashboard.settings"))
                except InvalidOperation:
                    flash("Zadejte platnou castku mesicniho stropu.", "danger")
                    return redirect(url_for("dashboard.settings"))

            if predstih is None or predstih < 0 or predstih > 30:
                flash("Dny predstihu upominky musi byt v rozsahu 0 az 30.", "danger")
                return redirect(url_for("dashboard.settings"))

            current_user.prezdivka = prezdivka
            current_user.mesicni_strop = novy_strop
            current_user.dny_predstihu_upominky = predstih
            db.session.commit()

            aktualizuj_stavy_a_upominky(current_user)
            flash("Nastaveni uctu bylo ulozeno.", "success")
            return redirect(url_for("dashboard.settings"))

        # zmena prihlasovaciho hesla
        if akce == "heslo":
            stare_heslo = request.form.get("stare_heslo", "")
            nove_heslo = request.form.get("nove_heslo", "")
            nove_znovu = request.form.get("nove_heslo_znovu", "")

            if not verify_password(current_user.heslo_hash, stare_heslo):
                flash("Soucasne heslo neni spravne.", "danger")
                return redirect(url_for("dashboard.settings"))

            if len(nove_heslo) < 8:
                flash("Nove heslo musi mit alespon 8 znaku.", "danger")
                return redirect(url_for("dashboard.settings"))

            if nove_heslo != nove_znovu:
                flash("Nova hesla se neshoduji.", "danger")
                return redirect(url_for("dashboard.settings"))

            current_user.heslo_hash = hash_password(nove_heslo)
            db.session.commit()
            flash("Heslo bylo uspesne zmeneno.", "success")
            return redirect(url_for("dashboard.settings"))

    return render_template("settings.html")