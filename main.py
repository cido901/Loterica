from flask import Flask, jsonify, render_template
from flask_jwt_extended import JWTManager
from flask_cors import CORS
import os

from app.models import db

def create_app():
    app = Flask(__name__, template_folder='app/templates')

    # Configurações
    app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'loterica-secret-key-2024')
    app.config['JWT_SECRET_KEY'] = os.environ.get('JWT_SECRET_KEY', 'loterica-jwt-secret-2024')
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///loterica.db'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

    # Inicializar extensões
    CORS(app)
    db.init_app(app)
    jwt = JWTManager(app)

    # Criar tabelas
    with app.app_context():
        db.create_all()
        inicializar_jogos()

    # Rotas
    from app.routes import auth_bp
    app.register_blueprint(auth_bp, url_prefix='/api/v1')

    @app.route('/')
    def index():
        return render_template('dashboard_me.html')

    return app

def inicializar_jogos():
    from app.models import Jogo
    jogos_base = [
        {"id": 1, "nome": "Mega-Sena", "quantidade_numeros": 6, "intervalo_numeros": 60},
        {"id": 2, "nome": "Quina", "quantidade_numeros": 5, "intervalo_numeros": 80},
        {"id": 3, "nome": "Lotofácil", "quantidade_numeros": 15, "intervalo_numeros": 25},
        {"id": 4, "nome": "Lotomania", "quantidade_numeros": 50, "intervalo_numeros": 100},
    ]
    for j in jogos_base:
        if not db.session.get(Jogo, j["id"]):
            jogo = Jogo(
                id=j["id"],
                nome=j["nome"],
                quantidade_numeros=j["quantidade_numeros"],
                intervalo_numeros=j["intervalo_numeros"]
            )
            db.session.add(jogo)
    db.session.commit()


if __name__ == '__main__':
    app = create_app()
    app.run(debug=True, host='127.0.0.1', port=5000)