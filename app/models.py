from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

db = SQLAlchemy()

class Usuario(db.Model):
    __tablename__ = 'usuarios'

    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    senha_hash = db.Column(db.String(255), nullable=False)
    criado_em = db.Column(db.DateTime, default=datetime.utcnow)

    apostas = db.relationship('Aposta', backref='usuario', lazy=True)

class Jogo(db.Model):
    __tablename__ = 'jogos'

    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(50), nullable=False)
    quantidade_numeros = db.Column(db.Integer, nullable=False)
    intervalo_numeros = db.Column(db.Integer, nullable=False)

    concursos = db.relationship('Concurso', backref='jogo', lazy=True)
    apostas = db.relationship('Aposta', backref='jogo', lazy=True)

class Concurso(db.Model):
    __tablename__ = 'concursos'

    id = db.Column(db.Integer, primary_key=True)
    jogo_id = db.Column(db.Integer, db.ForeignKey('jogos.id'), nullable=False)
    numero_concurso = db.Column(db.Integer, nullable=False)
    data = db.Column(db.String(20), nullable=False)
    numeros_sorteados = db.Column(db.String(200), nullable=False)
    extras = db.Column(db.String(200), nullable=True)

class Aposta(db.Model):
    __tablename__ = 'apostas'

    id = db.Column(db.Integer, primary_key=True)
    usuario_id = db.Column(db.Integer, db.ForeignKey('usuarios.id'), nullable=False)
    jogo_id = db.Column(db.Integer, db.ForeignKey('jogos.id'), nullable=False)
    numeros_apostados = db.Column(db.String(200), nullable=False)
    data = db.Column(db.DateTime, default=datetime.utcnow)

    comparacoes = db.relationship('Comparacao', backref='aposta', lazy=True)

class Comparacao(db.Model):
    __tablename__ = 'comparacoes'

    id = db.Column(db.Integer, primary_key=True)
    aposta_id = db.Column(db.Integer, db.ForeignKey('apostas.id'), nullable=False)
    concurso_id = db.Column(db.Integer, db.ForeignKey('concursos.id'), nullable=False)
    acertos = db.Column(db.Integer, nullable=False)
    numeros_acertados = db.Column(db.String(200), nullable=False)
