from flask import Flask
from config import Config
from extensions import db, login_manager
from models import UzivatelskyUcet


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    db.init_app(app)
    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(UzivatelskyUcet, int(user_id))

    with app.app_context():
        db.create_all()

    @app.route("/")
    def index():
        return "SubGuard bezi a databaze je pripravena!"

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True)