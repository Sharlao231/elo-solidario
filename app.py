
import os
from dotenv import load_dotenv

load_dotenv()

from flask import Flask, render_template, request, redirect, url_for, session
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import mysql.connector

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "chave-local")

# Configuração das imagens
app.config["UPLOAD_FOLDER"] = os.path.join(
    app.root_path, "static", "uploads"
)

os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

# Conexão com o banco de dados TiDB
banco = mysql.connector.connect(
    host=os.getenv("DB_HOST"),
    port=int(os.getenv("DB_PORT", "4000")),
    user=(os.getenv("DB_USER") or "").strip(),
    password=os.getenv("DB_PASSWORD"),
    database=os.getenv("DB_NAME"),
    ssl_ca=os.path.join(app.root_path, "isrgrootx1.pem"),
    ssl_verify_cert=True,
    ssl_verify_identity=True,
    use_pure=True
)


@app.route("/")
def inicio():
    cursor = banco.cursor(dictionary=True)

    cursor.execute("SELECT * FROM campanhas ORDER BY data_criacao DESC")

    campanhas = cursor.fetchall()
    cursor.close()

    return render_template("index.html", campanhas=campanhas)


@app.route("/campanha/<int:id>")
def detalhes_campanha(id):
    cursor = banco.cursor(dictionary=True)

    cursor.execute(
        "SELECT * FROM campanhas WHERE id = %s",
        (id,)
    )

    campanha = cursor.fetchone()
    cursor.close()

    if not campanha:
        return "Campanha não encontrada!", 404

    return render_template(
        "detalhes_campanha.html",
        campanha=campanha
    )


@app.route("/contribuir/<int:id>", methods=["GET", "POST"])
def contribuir(id):
    cursor = banco.cursor(dictionary=True)

    cursor.execute(
        "SELECT * FROM campanhas WHERE id = %s",
        (id,)
    )

    campanha = cursor.fetchone()

    if not campanha:
        cursor.close()
        return "Campanha não encontrada!", 404

    if request.method == "POST":
        nome = request.form["nome"]
        email = request.form["email"]
        valor = float(request.form["valor"])

        if valor <= 0:
            cursor.close()
            return "O valor da contribuição deve ser maior que zero!"

        cursor.execute(
            """
            INSERT INTO doacoes
            (nome, email, campanha_id, valor)
            VALUES (%s, %s, %s, %s)
            """,
            (nome, email, id, valor)
        )

        cursor.execute(
            """
            UPDATE campanhas
            SET arrecadado = arrecadado + %s
            WHERE id = %s
            """,
            (valor, id)
        )

        banco.commit()
        cursor.close()

        return redirect(url_for("detalhes_campanha", id=id))

    cursor.close()

    return render_template(
        "contribuir.html",
        campanha=campanha
    )


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"]
        senha = request.form["senha"]

        cursor = banco.cursor(dictionary=True)

        cursor.execute(
            "SELECT * FROM usuarios WHERE email = %s",
            (email,)
        )

        usuario = cursor.fetchone()
        cursor.close()

        if usuario and check_password_hash(usuario["senha"], senha):
            session["usuario_id"] = usuario["id"]
            session["usuario_nome"] = usuario["nome"]

            return redirect(url_for("inicio"))

        return "E-mail ou senha incorretos!"

    return render_template("login.html")


@app.route("/cadastro", methods=["GET", "POST"])
def cadastro():
    if request.method == "POST":
        nome = request.form["nome"]
        email = request.form["email"]
        senha = generate_password_hash(request.form["senha"])

        cursor = banco.cursor()

        try:
            cursor.execute(
                """
                INSERT INTO usuarios (nome, email, senha)
                VALUES (%s, %s, %s)
                """,
                (nome, email, senha)
            )

            banco.commit()
            return redirect(url_for("inicio"))

        except mysql.connector.IntegrityError:
            return "Esse e-mail já está cadastrado!"

        finally:
            cursor.close()

    return render_template("cadastro.html")


@app.route("/criar-vaquinha", methods=["GET", "POST"])
def criar_vaquinha():
    if "usuario_id" not in session:
        return redirect(url_for("login"))

    if request.method == "POST":
        titulo = request.form["titulo"]
        descricao = request.form["descricao"]
        meta = request.form["meta"]

        arquivo = request.files.get("imagem")
        nome_imagem = None

        if arquivo and arquivo.filename:
            nome_imagem = secure_filename(arquivo.filename)
            arquivo.save(
                os.path.join(app.config["UPLOAD_FOLDER"], nome_imagem)
            )

        cursor = banco.cursor()

        cursor.execute(
            """
            INSERT INTO campanhas
            (titulo, descricao, meta, imagem, usuario_id)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (
                titulo,
                descricao,
                meta,
                nome_imagem,
                session["usuario_id"]
            )
        )

        banco.commit()
        cursor.close()

        return redirect(url_for("inicio"))

    return render_template("criar_vaquinha.html")


if __name__ == "__main__":
    app.run(debug=True)
