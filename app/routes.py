from flask import Blueprint, request, jsonify
from flask_jwt_extended import create_access_token, jwt_required, get_jwt_identity
from app.models import db, Usuario, Jogo, Concurso, Aposta, Comparacao
from datetime import datetime
import bcrypt
import random

auth_bp = Blueprint('api', __name__)


def _validar_numeros_aposta(numeros, jogo):
    if not isinstance(numeros, list):
        return False, "O campo 'numeros_apostados' deve ser uma lista"

    if len(numeros) != jogo.quantidade_numeros:
        return False, f"Este jogo exige exatamente {jogo.quantidade_numeros} números"

    try:
        numeros_int = [int(n) for n in numeros]
    except (TypeError, ValueError):
        return False, "Todos os números devem ser inteiros"

    if len(set(numeros_int)) != len(numeros_int):
        return False, "Não é permitido repetir números na mesma aposta"

    if min(numeros_int) < 1 or max(numeros_int) > jogo.intervalo_numeros:
        return False, f"Os números devem estar entre 1 e {jogo.intervalo_numeros}"

    return True, numeros_int


# ========================
# AUTENTICAÇÃO
# ========================

@auth_bp.route('/auth/cadastrar', methods=['POST'])
def cadastrar():
    data = request.get_json(silent=True) or {}
    nome = data.get('nome')
    email = data.get('email')
    senha = data.get('senha')

    if not all([nome, email, senha]):
        return jsonify({"msg": "Preencha todos os campos"}), 400

    if Usuario.query.filter_by(email=email).first():
        return jsonify({"msg": "E-mail já cadastrado"}), 409

    senha_hash = bcrypt.hashpw(senha.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

    usuario = Usuario(nome=nome, email=email, senha_hash=senha_hash)
    db.session.add(usuario)
    db.session.commit()

    return jsonify({"msg": "Usuário criado com sucesso", "id": usuario.id}), 201


@auth_bp.route('/auth/login', methods=['POST'])
def login():
    data = request.get_json(silent=True) or {}
    email = data.get('email')
    senha = data.get('senha')

    usuario = Usuario.query.filter_by(email=email).first()

    if not usuario or not bcrypt.checkpw(senha.encode('utf-8'), usuario.senha_hash.encode('utf-8')):
        return jsonify({"msg": "E-mail ou senha inválidos"}), 401

    access_token = create_access_token(identity=str(usuario.id))
    return jsonify({"access_token": access_token, "msg": "Login realizado com sucesso"})


# ========================
# IMPORTAÇÃO DE CONCURSOS
# ========================

@auth_bp.route('/importar/ultimos/<int:jogo_id>', methods=['POST'])
@jwt_required()
def importar_concursos(jogo_id):
    loteria_map = {
        1: 'megasena',
        2: 'quina',
        3: 'lotofacil',
        4: 'lotomania',
    }

    if jogo_id not in loteria_map:
        return jsonify({"msg": "Jogo não suportado"}), 400

    nome_loteria = loteria_map[jogo_id]
    url = f'https://servicebus2.caixa.gov.br/portaldeloterias/api/{nome_loteria}/'

    jogo = Jogo.query.get(jogo_id)
    if not jogo:
        return jsonify({"msg": "Jogo não encontrado"}), 404

    importados = 0
    try:
        # Busca último concurso
        import requests
        resp = requests.get(url, timeout=10)
        if resp.status_code != 200:
            return jsonify({"msg": "Erro ao acessar a API da Caixa"}), 500

        ultimo = resp.json()
        ult_num = ultimo['numero']

        # Concursos já salvos
        existentes = set()
        for c in Concurso.query.filter_by(jogo_id=jogo_id).all():
            existentes.add(c.numero_concurso)

        # Busca os últimos concursos (max 500)
        inicio = max(1, ult_num - 499)
        for num in range(inicio, ult_num + 1):
            if num in existentes:
                continue
            r = requests.get(f'{url}/{num}', timeout=10)
            if r.status_code == 200:
                d = r.json()
                numeros_str = ','.join(str(n) for n in sorted(d['listaDezenas']))
                extras_str = None
                if d.get('listaDezenasDois'):
                    extras_str = ','.join(str(n) for n in d['listaDezenasDois'])

                concurso = Concurso(
                    jogo_id=jogo_id,
                    numero_concurso=d['numero'],
                    data=d['dataApuracao'],
                    numeros_sorteados=numeros_str,
                    extras=extras_str
                )
                db.session.add(concurso)
                importados += 1

        if importados > 0:
            db.session.commit()

        return jsonify({"msg": "Importação concluída", "importados": importados})

    except Exception as e:
        db.session.rollback()
        return jsonify({"msg": f"Erro na importação: {str(e)}"}), 500


# ========================
# APOSTAS
# ========================

@auth_bp.route('/apostas', methods=['POST'])
@jwt_required()
def criar_aposta():
    data = request.get_json(silent=True) or {}
    user_id = get_jwt_identity()
    jogo_id = data.get('jogo_id')
    numeros = data.get('numeros_apostados')

    if not all([jogo_id, numeros]):
        return jsonify({"msg": "Dados incompletos"}), 400

    jogo = Jogo.query.get(jogo_id)
    if not jogo:
        return jsonify({"msg": "Jogo não encontrado"}), 404

    ok, numeros_validados = _validar_numeros_aposta(numeros, jogo)
    if not ok:
        return jsonify({"msg": numeros_validados}), 400

    numeros_sorted = sorted(numeros_validados)
    numeros_str = ','.join(str(n) for n in numeros_sorted)

    aposta = Aposta(
        usuario_id=int(user_id),
        jogo_id=jogo_id,
        numeros_apostados=numeros_str,
        data=datetime.utcnow()
    )
    db.session.add(aposta)
    db.session.flush()

    # Comparação automática com todos os concursos do jogo
    concursos = Concurso.query.filter_by(jogo_id=jogo_id).all()
    for concurso in concursos:
        sorteados = set(int(x) for x in concurso.numeros_sorteados.split(','))
        apostados = set(numeros_sorted)
        acertos = sorteados & apostados
        comp = Comparacao(
            aposta_id=aposta.id,
            concurso_id=concurso.id,
            acertos=len(acertos),
            numeros_acertados=','.join(str(x) for x in sorted(acertos))
        )
        db.session.add(comp)

    db.session.commit()
    return jsonify({"msg": "Aposta criada com sucesso", "aposta_id": aposta.id}), 201


@auth_bp.route('/gerar-aposta', methods=['POST'])
@jwt_required()
def gerar_aposta():
    data = request.get_json(silent=True) or {}
    user_id = get_jwt_identity()
    jogo_id = data.get('jogo_id')
    peso_quentes = max(0, min(100, data.get('peso_quentes', 60)))
    peso_atrasados = max(0, min(100, data.get('peso_atrasados', 40)))

    jogo = Jogo.query.get(jogo_id)
    if not jogo:
        return jsonify({"msg": "Jogo não encontrado"}), 404

    concursos = Concurso.query.filter_by(jogo_id=jogo_id).all()
    if not concursos:
        return jsonify({"msg": "Nenhum concurso encontrado. Importe dados primeiro."}), 400

    # Stat: frequência de cada número
    freq = {}
    ultimo_concurso = max(c.numero_concurso for c in concursos)
    for c in concursos:
        for n in c.numeros_sorteados.split(','):
            num = int(n)
            freq[num] = freq.get(num, 0) + 1

    # Números atrasados (não apareceram nos últimos N concursos)
    ultimos_20_ids = sorted(concursos, key=lambda c: c.numero_concurso, reverse=True)[:20]
    sorteados_recente = set()
    for c in ultimos_20_ids:
        for n in c.numeros_sorteados.split(','):
            sorteados_recente.add(int(n))

    atrasados = {n for n in range(1, jogo.intervalo_numeros + 1) if n not in sorteados_recente}

    # Pool ponderado
    todos = list(range(1, jogo.intervalo_numeros + 1))
    pesos = []
    for n in todos:
        p = 0
        if n in freq:
            p += freq[n] * peso_quentes
        if n in atrasados:
            p += 10 * peso_atrasados
        pesos.append(p + 1)

    gerados = random.choices(todos, weights=pesos, k=jogo.quantidade_numeros)
    gerados = sorted(list(set(gerados)))
    while len(gerados) < jogo.quantidade_numeros:
        for n in todos:
            if n not in gerados:
                gerados.append(n)
            if len(gerados) == jogo.quantidade_numeros:
                break
    gerados = sorted(gerados[:jogo.quantidade_numeros])

    # Salva a aposta
    numeros_str = ','.join(str(n) for n in gerados)
    aposta = Aposta(
        usuario_id=int(user_id),
        jogo_id=jogo_id,
        numeros_apostados=numeros_str,
        data=datetime.utcnow()
    )
    db.session.add(aposta)
    db.session.flush()

    # Comparação automática
    for concurso in concursos:
        sorteados = set(int(x) for x in concurso.numeros_sorteados.split(','))
        acertos = sorteados & set(gerados)
        comp = Comparacao(
            aposta_id=aposta.id,
            concurso_id=concurso.id,
            acertos=len(acertos),
            numeros_acertados=','.join(str(x) for x in sorted(acertos))
        )
        db.session.add(comp)

    db.session.commit()

    return jsonify({
        "msg": "Aposta inteligente gerada com sucesso",
        "aposta_id": aposta.id,
        "numeros": gerados
    })


# ========================
# HISTÓRICO (PAGINADO)
# ========================

@auth_bp.route('/me/apostas', methods=['GET'])
@jwt_required()
def historico_apostas():
    user_id = get_jwt_identity()
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 10, type=int)
    jogo_id = request.args.get('jogo_id', type=int)

    query = Aposta.query.filter_by(usuario_id=int(user_id)).order_by(Aposta.data.desc())
    if jogo_id:
        query = query.filter_by(jogo_id=jogo_id)

    pag = query.paginate(page=page, per_page=per_page, error_out=False)
    jogos = Jogo.query.all()
    mapa_jogos = {j.id: j.nome for j in jogos}

    items = []
    for a in pag.items:
        melhor_acerto = max((c.acertos for c in a.comparacoes), default=0)
        items.append({
            "id": a.id,
            "jogo": mapa_jogos.get(a.jogo_id, "Desconhecido"),
            "numeros": [int(x) for x in a.numeros_apostados.split(',')],
            "data": a.data.isoformat() if a.data else '',
            "melhor_acerto": melhor_acerto
        })

    return jsonify({
        "ok": True,
        "page": pag.page,
        "pages": pag.pages,
        "total": pag.total,
        "items": items
    })


# ========================
# DASHBOARD
# ========================

@auth_bp.route('/me/dashboard', methods=['GET'])
@jwt_required()
def dashboard():
    user_id = get_jwt_identity()
    user_id_int = int(user_id)

    apostas = Aposta.query.filter_by(usuario_id=user_id_int).all()
    todas_comparacoes = []
    for a in apostas:
        todas_comparacoes.extend(a.comparacoes)

    # Top números apostados
    freq_apostados = {}
    for a in apostas:
        for n in a.numeros_apostados.split(','):
            num = int(n)
            freq_apostados[num] = freq_apostados.get(num, 0) + 1

    # Top números acertados
    freq_acertados = {}
    for c in todas_comparacoes:
        if c.numeros_acertados:
            for n in c.numeros_acertados.split(','):
                num = int(n)
                freq_acertados[num] = freq_acertados.get(num, 0) + 1

    # Últimas apostas
    ultimas = sorted(apostas, key=lambda x: x.data, reverse=True)[:10]
    jogos = Jogo.query.all()
    mapa_jogos = {j.id: j.nome for j in jogos}
    ultimas_data = []
    for a in ultimas:
        ultimas_data.append({
            "id": a.id,
            "jogo": mapa_jogos.get(a.jogo_id, "Desconhecido"),
            "numeros": [int(x) for x in a.numeros_apostados.split(',')],
            "data": a.data.isoformat() if a.data else ''
        })

    # Top acertos
    top_comps = sorted(todas_comparacoes, key=lambda x: x.acertos, reverse=True)[:10]
    top_acertos = []
    for c in top_comps:
        top_acertos.append({
            "acertos": c.acertos,
            "numeros_acertados": [int(x) for x in c.numeros_acertados.split(',')] if c.numeros_acertados else [],
            "concurso_id": c.concurso_id
        })

    # Ranking das apostas
    ranking = []
    for a in apostas:
        melhor = max((c.acertos for c in a.comparacoes), default=0)
        ranking.append({
            "aposta_id": a.id,
            "jogo": mapa_jogos.get(a.jogo_id, "Desconhecido"),
            "numeros": [int(x) for x in a.numeros_apostados.split(',')],
            "melhor_acerto": melhor
        })
    ranking = sorted(ranking, key=lambda x: x['melhor_acerto'], reverse=True)[:10]

    return jsonify({
        "total_apostas": len(apostas),
        "total_comparacoes": len(todas_comparacoes),
        "ultimas_apostas": ultimas_data,
        "top_acertos": top_acertos,
        "top_apostados": dict(sorted(freq_apostados.items(), key=lambda x: x[1], reverse=True)[:15]),
        "top_acertados": dict(sorted(freq_acertados.items(), key=lambda x: x[1], reverse=True)[:15]),
        "ranking_apostas": ranking
    })


# ========================
# LISTAR JOGOS
# ========================

@auth_bp.route('/jogos', methods=['GET'])
def listar_jogos():
    jogos = Jogo.query.all()
    return jsonify([{
        "id": j.id,
        "nome": j.nome,
        "quantidade_numeros": j.quantidade_numeros,
        "intervalo_numeros": j.intervalo_numeros
    } for j in jogos])
