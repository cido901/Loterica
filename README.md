# Loterica Inteligente

API e dashboard web para cadastro de usuarios, importacao de concursos da Caixa, criacao de apostas, comparacao automatica de resultados e metricas pessoais.

## Visao geral

O projeto usa Flask com SQLAlchemy e JWT.

Fluxo principal:
1. Usuario se cadastra e faz login.
2. Recebe token JWT para acessar rotas protegidas.
3. Importa concursos de um jogo (Mega-Sena, Quina, Lotofacil, Lotomania).
4. Cria aposta manual ou gera aposta "inteligente" baseada em frequencia + atraso.
5. Sistema compara aposta com concursos existentes e gera historico/ranking/dashboard.

## Tecnologias

- Python 3.x
- Flask
- Flask-SQLAlchemy
- Flask-JWT-Extended
- Flask-CORS
- SQLite
- Bcrypt
- Requests
- Chart.js (frontend)

## Estrutura do projeto

```text
loterica/
  app/
    models.py                 # Modelos do banco
    routes.py                 # Endpoints da API
    templates/
      dashboard_me.html       # Tela unica de login + dashboard
  main.py                     # Factory da aplicacao e bootstrap
  requirements.txt            # Dependencias
```

## Banco de dados

Tabelas principais:
- `usuarios`: credenciais e dados basicos.
- `jogos`: catalogo de loterias e regras (quantidade e intervalo de numeros).
- `concursos`: resultados historicos de cada jogo.
- `apostas`: apostas criadas por usuario.
- `comparacoes`: quantidade de acertos por aposta x concurso.

Ao iniciar a aplicacao, o sistema cria as tabelas e popula `jogos` com os 4 jogos base.

## Requisitos

- Python 3.10+ (recomendado)
- Pip

## Como executar

1. Criar e ativar ambiente virtual:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

2. Instalar dependencias:

```powershell
pip install -r requirements.txt
```

3. (Opcional) Definir segredos por variavel de ambiente:

```powershell
$env:SECRET_KEY="troque-este-valor"
$env:JWT_SECRET_KEY="troque-este-valor"
```

4. Iniciar aplicacao:

```powershell
python main.py
```

5. Abrir no navegador:

- `http://127.0.0.1:5000/`

## Endpoints da API

Base URL: `http://127.0.0.1:5000/api/v1`

Publicos:
- `POST /auth/cadastrar`
- `POST /auth/login`
- `GET /jogos`

Protegidos (Bearer JWT):
- `POST /importar/ultimos/<jogo_id>`
- `POST /apostas`
- `POST /gerar-aposta`
- `GET /me/apostas?page=1&per_page=10&jogo_id=<opcional>`
- `GET /me/dashboard`

## Exemplo rapido de uso

1. Cadastrar:

```json
POST /api/v1/auth/cadastrar
{
  "nome": "Ana",
  "email": "ana@email.com",
  "senha": "123456"
}
```

2. Login:

```json
POST /api/v1/auth/login
{
  "email": "ana@email.com",
  "senha": "123456"
}
```

Resposta retorna `access_token`.

3. Criar aposta manual:

```json
POST /api/v1/apostas
Authorization: Bearer <token>
{
  "jogo_id": 1,
  "numeros_apostados": [2, 13, 24, 35, 46, 59]
}
```

## Regras de validacao importantes

- `numeros_apostados` deve ser lista.
- Quantidade de numeros deve ser igual a regra do jogo.
- Numeros devem ser inteiros, sem repeticao e dentro do intervalo do jogo.
- Pesos de geracao inteligente (`peso_quentes`, `peso_atrasados`) sao limitados entre 0 e 100.

## Observacoes de seguranca

- Em producao, **sempre** configure `SECRET_KEY` e `JWT_SECRET_KEY` por variavel de ambiente.
- Recomenda-se executar atras de servidor WSGI (Gunicorn/Waitress) em vez de `debug=True`.

## Melhorias recomendadas (roadmap)

- Adicionar testes automatizados (unitarios e integracao).
- Criar migrations (Flask-Migrate/Alembic).
- Adicionar rate-limit e logs estruturados.
- Separar frontend em modulo proprio (React/Vue) caso o projeto cresca.
