import os
import uuid
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session
from werkzeug.security import check_password_hash
from werkzeug.utils import secure_filename
from dotenv import load_dotenv
from db import conectar

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "chave_padrao_desenvolvimento")
app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024  # Limite máximo de 2 MB por envio

@app.errorhandler(413)
def arquivo_muito_grande(e):
    return "A imagem ultrapassa o limite máximo de 2 MB. Volte e escolha um arquivo menor.", 413

# --- CONFIGURAÇÃO DE UPLOAD ---
PASTA_UPLOADS = os.path.join("static", "img")
EXTENSOES_PERMITIDAS = {"png", "jpg", "jpeg", "webp"}
os.makedirs(PASTA_UPLOADS, exist_ok=True)

def arquivo_valido(nome_arquivo):
    return "." in nome_arquivo and nome_arquivo.rsplit(".", 1)[1].lower() in EXTENSOES_PERMITIDAS

def salvar_imagem(arquivo):
    if arquivo and arquivo.filename != "" and arquivo_valido(arquivo.filename):
        extensao = secure_filename(arquivo.filename).rsplit(".", 1)[1].lower()
        novo_nome = f"{uuid.uuid4().hex}.{extensao}"
        caminho = os.path.join(PASTA_UPLOADS, novo_nome)
        arquivo.save(caminho)
        return novo_nome
    return None

# --- PROTEÇÃO DE ROTA ---
def login_requerido(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "usuario_id" not in session:
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated_function

# --- VITRINE PÚBLICA ---
@app.route("/")
def index():
    busca = request.args.get("busca", "").strip()
    categoria_id = request.args.get("categoria", "")

    conn = conectar()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("SELECT id, nome FROM categorias ORDER BY nome")
    categorias = cursor.fetchall()

    sql = """
        SELECT p.id, p.nome, p.descricao, p.preco, p.estoque, p.imagem, c.nome AS categoria
        FROM produtos p
        LEFT JOIN categorias c ON p.categoria_id = c.id
        WHERE p.ativo = TRUE
    """
    params = []

    if busca:
        sql += " AND p.nome LIKE %s"
        params.append(f"%{busca}%")

    if categoria_id:
        sql += " AND p.categoria_id = %s"
        params.append(categoria_id)

    sql += " ORDER BY p.id DESC"

    cursor.execute(sql, tuple(params))
    produtos = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template(
        "index.html",
        produtos=produtos,
        categorias=categorias,
        busca=busca,
        categoria_selecionada=categoria_id
    )

# --- LOGIN ---
@app.route("/login", methods=["GET", "POST"])   
def login():
    if "usuario_id" in session:
        return redirect(url_for("admin"))

    erro = None

    if request.method == "POST":
        email = request.form["email"].strip()
        senha = request.form["senha"]

        conn = conectar()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT id, nome, senha_hash FROM usuarios WHERE email = %s", (email,))
        usuario = cursor.fetchone()
        cursor.close()
        conn.close()

        if usuario and check_password_hash(usuario["senha_hash"], senha):
            session["usuario_id"] = usuario["id"]
            session["usuario_nome"] = usuario["nome"]
            return redirect(url_for("admin"))
        else:
            erro = "E-mail ou senha inválidos."

    return render_template("login.html", erro=erro)

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))

# --- PAINEL ADMIN ---
@app.route("/admin", methods=["GET", "POST"])
@login_requerido
def admin():
    conn = conectar()
    cursor = conn.cursor(dictionary=True)

    if request.method == "POST":
        nome = request.form["nome"].strip()
        descricao = request.form["descricao"].strip()
        preco = request.form["preco"].replace(",", ".")
        estoque = request.form["estoque"]
        categoria_id = request.form["categoria_id"] or None
        nome_imagem = salvar_imagem(request.files.get("imagem"))

        cursor.execute(
            """
            INSERT INTO produtos (nome, descricao, preco, estoque, imagem, categoria_id)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (nome, descricao, preco, estoque, nome_imagem, categoria_id)
        )
        conn.commit()
        cursor.close()
        conn.close()
        return redirect(url_for("admin"))

    cursor.execute("SELECT id, nome FROM categorias ORDER BY nome")
    categorias = cursor.fetchall()

    cursor.execute("""
        SELECT p.id, p.nome, p.preco, p.estoque, p.ativo, p.imagem, c.nome AS categoria
        FROM produtos p
        LEFT JOIN categorias c ON p.categoria_id = c.id
        ORDER BY p.id DESC
    """)
    produtos = cursor.fetchall()

    cursor.close()
    conn.close()
    return render_template("admin.html", produtos=produtos, categorias=categorias)

# --- EDITAR PRODUTO ---
@app.route("/admin/editar/<int:id>", methods=["GET", "POST"])
@login_requerido
def editar(id):
    conn = conectar()
    cursor = conn.cursor(dictionary=True)

    if request.method == "POST":
        nome = request.form["nome"].strip()
        descricao = request.form["descricao"].strip()
        preco = request.form["preco"].replace(",", ".")
        estoque = request.form["estoque"]
        categoria_id = request.form["categoria_id"] or None
        ativo = 1 if request.form.get("ativo") else 0

        nova_imagem = salvar_imagem(request.files.get("imagem"))

        if nova_imagem:
            cursor.execute(
                """
                UPDATE produtos
                SET nome = %s, descricao = %s, preco = %s, estoque = %s, categoria_id = %s, ativo = %s, imagem = %s
                WHERE id = %s
                """,
                (nome, descricao, preco, estoque, categoria_id, ativo, nova_imagem, id)
            )
        else:
            cursor.execute(
                """
                UPDATE produtos
                SET nome = %s, descricao = %s, preco = %s, estoque = %s, categoria_id = %s, ativo = %s
                WHERE id = %s
                """,
                (nome, descricao, preco, estoque, categoria_id, ativo, id)
            )

        conn.commit()
        cursor.close()
        conn.close()
        return redirect(url_for("admin"))

    cursor.execute("SELECT * FROM produtos WHERE id = %s", (id,))
    produto = cursor.fetchone()

    cursor.execute("SELECT id, nome FROM categorias ORDER BY nome")
    categorias = cursor.fetchall()

    cursor.close()
    conn.close()
    return render_template("editar.html", produto=produto, categorias=categorias)

# --- EXCLUIR PRODUTO ---
@app.route("/admin/excluir/<int:id>", methods=["POST"])
@login_requerido
def excluir(id):
    conn = conectar()
    cursor = conn.cursor(dictionary=True)

    # Remove o arquivo físico da imagem, se existir
    cursor.execute("SELECT imagem FROM produtos WHERE id = %s", (id,))
    produto = cursor.fetchone()
    if produto and produto["imagem"]:
        caminho_img = os.path.join(PASTA_UPLOADS, produto["imagem"])
        if os.path.exists(caminho_img):
            os.remove(caminho_img)

    cursor.execute("DELETE FROM produtos WHERE id = %s", (id,))
    conn.commit()
    cursor.close()
    conn.close()
    return redirect(url_for("admin"))

if __name__ == "__main__":
    app.run(debug=True)