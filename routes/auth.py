import re
from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_user, logout_user, login_required, current_user
from extensions import db
from models import UzivatelskyUcet
from services.security import hash_password, verify_password

auth_bp = Blueprint("auth", __name__)

# zakladni regularni vyraz pro overeni formatu e-mailu na serveru
EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]{2,}$")


# registrace noveho uzivatelskeho uctu
@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))

    if request.method == "POST":
        prezdivka = request.form.get("prezdivka", "").strip()
        email = request.form.get("email", "").strip().lower()
        heslo = request.form.get("heslo", "")
        heslo_znovu = request.form.get("heslo_znovu", "")

        # zakladni validace vstupu
        if not prezdivka or not email or not heslo:
            flash("Vyplňte prosím všechna povinná pole.", "danger")
            return render_template("register.html", prezdivka=prezdivka, email=email)

        if len(prezdivka) > 60:
            flash("Přezdívka může mít maximálně 60 znaků.", "danger")
            return render_template("register.html", prezdivka=prezdivka, email=email)

        if len(email) > 120 or not EMAIL_REGEX.match(email):
            flash("Zadejte prosím platnou e-mailovou adresu.", "danger")
            return render_template("register.html", prezdivka=prezdivka, email=email)

        if len(heslo) < 8:
            flash("Heslo musí mít alespoň 8 znaků.", "danger")
            return render_template("register.html", prezdivka=prezdivka, email=email)

        if heslo != heslo_znovu:
            flash("Zadaná hesla se neshodují.", "danger")
            return render_template("register.html", prezdivka=prezdivka, email=email)

        # kontrola unikatnosti emailu a prezdivky
        if UzivatelskyUcet.query.filter_by(email=email).first():
            flash("Tento e-mail je už registrovaný.", "danger")
            return render_template("register.html", prezdivka=prezdivka, email=email)

        if UzivatelskyUcet.query.filter_by(prezdivka=prezdivka).first():
            flash("Tato přezdívka je už obsazená.", "danger")
            return render_template("register.html", prezdivka=prezdivka, email=email)

        # ulozeni uctu s argon2 hashem hesla
        novy_ucet = UzivatelskyUcet(
            prezdivka=prezdivka,
            email=email,
            heslo_hash=hash_password(heslo),
            opravneni="UZIVATEL",
            aktivni_ucet=True,
        )
        db.session.add(novy_ucet)
        db.session.commit()

        login_user(novy_ucet)
        flash("Účet byl úspěšně vytvořen. Vítejte v SubGuard!", "success")
        return redirect(url_for("dashboard.index"))

    return render_template("register.html")


# prihlaseni existujiciho uzivatele
@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        heslo = request.form.get("heslo", "")

        ucet = UzivatelskyUcet.query.filter_by(email=email).first()
        if not ucet or not verify_password(ucet.heslo_hash, heslo):
            flash("Nesprávný e-mail nebo heslo.", "danger")
            return render_template("login.html", email=email)

        if not ucet.aktivni_ucet:
            flash("Váš účet je zablokován. Kontaktujte administrátora.", "danger")
            return render_template("login.html", email=email)

        login_user(ucet)
        flash(f"Vítejte zpět, {ucet.prezdivka}!", "success")
        next_page = request.args.get("next")
        return redirect(next_page or url_for("dashboard.index"))

    return render_template("login.html")


# odhlaseni prihlaseneho uzivatele
@auth_bp.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    flash("Byli jste úspěšně odhlášeni.", "info")
    return redirect(url_for("public.index"))