from flask import Flask, render_template
from flask_login import current_user
from config import Config
from extensions import db, login_manager
from models import UpominkaPlatby, UzivatelskyUcet
from routes.admin import admin_bp
from routes.auth import auth_bp
from routes.dashboard import dashboard_bp
from routes.portfolio import portfolio_bp
from routes.public import public_bp


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    db.init_app(app)
    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(UzivatelskyUcet, int(user_id))

    # predani poctu neprectenych upominek do vsech sablon (odznak v menu)
    @app.context_processor
    def inject_unread_reminders():
        if current_user.is_authenticated:
            pocet = UpominkaPlatby.query.filter_by(
                id_uctu=current_user.id_uctu, precteno_v_aplikaci=False
            ).count()
        else:
            pocet = 0
        return {"neprectene_upominky_pocet": pocet}

    # registrace vsech blueprintu aplikace
    app.register_blueprint(public_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(portfolio_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(admin_bp)

    # vlastni chybove stranky 403 a 404
    @app.errorhandler(403)
    def forbidden(_error):
        return render_template("403.html"), 403

    @app.errorhandler(404)
    def page_not_found(_error):
        return render_template("404.html"), 404

    with app.app_context():
        db.create_all()

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True)