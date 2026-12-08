#Mateus Gomes de Moraes Jaensch de Lima
import math
import sqlite3
from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required, get_jwt
from functools import wraps
from database import conectar_banco

livros_bp = Blueprint("livros", __name__)

PERFIS_ADMIN = {"admin", "administrador"}

def admin_required(fn):
    @wraps(fn)
    @jwt_required()
    def wrapper(*args, **kwargs):
        perfil = (get_jwt().get("perfil") or "").lower()
        if perfil not in PERFIS_ADMIN:
            return jsonify({"erro": "Acesso negado. Apenas administradores têm permissão para esta ação."}), 403
        return fn(*args, **kwargs)
    return wrapper

CAMPOS = [{'nome': 'titulo',
  'tipo': 'texto',
  'obrigatorio': True,
  'unico': True,
  'positivo': False},
 {'nome': 'ano',
  'tipo': 'inteiro',
  'obrigatorio': False,
  'unico': True,
  'positivo': True}]
FKS = [{'coluna': 'autor_id',
  'tabela_ref': 'autores',
  'singular_ref': 'autor',
  'campo_exibicao': 'nome',
  'obrigatorio': True}]
SOMENTE_ADMIN_DELETE = True


def _converter_valor(valor, tipo, nome_campo, obrigatorio=True, positivo=False):
    if valor is None or (isinstance(valor, str) and valor.strip() == ""):
        if obrigatorio:
            return None, f"O campo {nome_campo} é obrigatório."
        return None, None

    if tipo == "texto":
        if not isinstance(valor, str) or not valor.strip():
            return None, f"O campo {nome_campo} deve ser um texto válido."
        texto = valor.strip()
        if "email" in nome_campo.lower():
            texto = texto.lower()
            if "@" not in texto or "." not in texto.split("@")[-1]:
                return None, f"O campo {nome_campo} deve conter um e-mail válido."
        return texto, None

    if tipo == "inteiro":
        if isinstance(valor, (bool, float)):
            return None, f"O campo {nome_campo} deve ser um número inteiro."
        try:
            num = int(valor)
            if positivo and num <= 0:
                return None, f"O campo {nome_campo} deve ser maior que zero."
            return num, None
        except (TypeError, ValueError):
            return None, f"O campo {nome_campo} deve ser um número inteiro."

    if tipo == "decimal":
        if isinstance(valor, bool):
            return None, f"O campo {nome_campo} deve ser um número decimal."
        try:
            num = float(valor)
            if not math.isfinite(num):
                return None, f"O campo {nome_campo} deve ser um número decimal finito."
            if positivo and num <= 0:
                return None, f"O campo {nome_campo} deve ser maior que zero."
            return num, None
        except (TypeError, ValueError):
            return None, f"O campo {nome_campo} deve ser um número decimal."

    if tipo == "booleano":
        if isinstance(valor, bool):
            return (1 if valor else 0), None
        if isinstance(valor, str):
            v = valor.strip().lower()
            if v in {"true", "1", "sim", "s"}:
                return 1, None
            if v in {"false", "0", "nao", "não", "n"}:
                return 0, None
        return None, f"O campo {nome_campo} deve ser booleano (true ou false)."

    return valor, None


def _extrair_inteiro_positivo(valor):
    if isinstance(valor, (bool, float)):
        return None
    try:
        numero = int(valor)
        return numero if numero > 0 else None
    except (TypeError, ValueError):
        return None


def _extrair_paginacao():
    pagina_raw = request.args.get("pagina")
    limite_raw = request.args.get("limite")
    if not pagina_raw and not limite_raw:
        return None, None, None
    try:
        pagina = int(pagina_raw or 1)
        limite = int(limite_raw or 20)
        if pagina < 1 or limite < 1 or limite > 100:
            raise ValueError
        return pagina, limite, None
    except ValueError:
        return None, None, "Os parâmetros pagina (>= 1) e limite (1 a 100) devem ser inteiros válidos."


def _montar_select_e_joins():
    nomes_proprios = {c["nome"] for c in CAMPOS} | {fk["coluna"] for fk in FKS} | {"id"}
    select_partes = ["livros.id"]
    for c in CAMPOS:
        select_partes.append(f"livros.{c['nome']}")
    for fk in FKS:
        select_partes.append(f"livros.{fk['coluna']}")

    joins = []
    for idx, fk in enumerate(FKS):
        alias_tab = f"ref_{idx}"
        alias_col = (
            fk["singular_ref"]
            if fk["singular_ref"] not in nomes_proprios
            else f"{fk['singular_ref']}_{fk['campo_exibicao']}"
        )
        nomes_proprios.add(alias_col)
        select_partes.append(f"{alias_tab}.{fk['campo_exibicao']} AS {alias_col}")
        joins.append(
            f"LEFT JOIN {fk['tabela_ref']} AS {alias_tab} "
            f"ON livros.{fk['coluna']} = {alias_tab}.id"
        )

    select_sql = ", ".join(select_partes)
    joins_sql = " ".join(joins)
    return select_sql, joins_sql


def _serializar(row, campos_lista=None):
    lista = CAMPOS if campos_lista is None else campos_lista
    item = dict(row)
    for campo in lista:
        nome = campo["nome"]
        if campo["tipo"] == "booleano" and nome in item and item[nome] is not None:
            item[nome] = bool(item[nome])
    return item


@livros_bp.route("/livros", methods=["GET"])
def listar_livros():
    pagina, limite, erro_pag = _extrair_paginacao()
    if erro_pag:
        return jsonify({"erro": erro_pag}), 400

    select_sql, joins_sql = _montar_select_e_joins()
    query = f"SELECT {select_sql} FROM livros {joins_sql} WHERE 1 = 1"
    parametros = []

    for fk in FKS:
        col = fk["coluna"]
        val_fk = request.args.get(col)
        if val_fk is not None and val_fk.strip() != "":
            fk_int = _extrair_inteiro_positivo(val_fk)
            if fk_int is None:
                return jsonify({"erro": f"O parâmetro {col} deve ser um número inteiro positivo."}), 400
            query += f" AND livros.{col} = ?"
            parametros.append(fk_int)

    for campo in CAMPOS:
        nome = campo["nome"]
        valor_arg = request.args.get(nome)
        if valor_arg is not None and valor_arg.strip() != "":
            valor_conv, erro = _converter_valor(valor_arg, campo["tipo"], nome, obrigatorio=True)
            if erro:
                return jsonify({"erro": erro}), 400
            if campo["tipo"] == "texto":
                query += f" AND livros.{nome} LIKE ?"
                parametros.append(f"%{valor_conv}%")
            else:
                query += f" AND livros.{nome} = ?"
                parametros.append(valor_conv)

    query += " ORDER BY livros.id"
    if pagina is not None:
        query += " LIMIT ? OFFSET ?"
        parametros.extend([limite, (pagina - 1) * limite])

    conexao = None
    try:
        conexao = conectar_banco()
        itens = conexao.execute(query, tuple(parametros)).fetchall()
        return jsonify([_serializar(item) for item in itens]), 200

    except sqlite3.Error:
        return jsonify({"erro": "Erro interno ao listar livros."}), 500

    finally:
        if conexao:
            conexao.close()


@livros_bp.route("/livros/estatisticas", methods=["GET"])
def estatisticas_livros():
    campos_numericos = [c["nome"] for c in CAMPOS if c["tipo"] in {"inteiro", "decimal"}]
    conexao = None
    try:
        conexao = conectar_banco()
        total = conexao.execute(
            "SELECT COUNT(*) AS total FROM livros"
        ).fetchone()["total"]

        resposta = {"total_livros": total}
        for nome_num in campos_numericos:
            stats = conexao.execute(
                f"SELECT MIN({nome_num}) AS minimo, MAX({nome_num}) AS maximo, AVG({nome_num}) AS media FROM livros"
            ).fetchone()
            resposta[nome_num] = {
                "minimo": stats["minimo"],
                "maximo": stats["maximo"],
                "media": round(stats["media"], 2) if stats["media"] is not None else None,
            }

        return jsonify(resposta), 200

    except sqlite3.Error:
        return jsonify({"erro": "Erro interno ao consultar estatísticas."}), 500

    finally:
        if conexao:
            conexao.close()


@livros_bp.route("/livros/busca", methods=["GET"])
def buscar_livros_por_filtro():
    select_sql, joins_sql = _montar_select_e_joins()
    query = f"SELECT {select_sql} FROM livros {joins_sql} WHERE 1 = 1"
    parametros = []
    aplicou_filtro = False

    for campo in CAMPOS:
        nome = campo["nome"]
        valor_arg = request.args.get(nome)
        if valor_arg is not None and valor_arg.strip() != "":
            valor_conv, erro = _converter_valor(valor_arg, campo["tipo"], nome, obrigatorio=True)
            if erro:
                return jsonify({"erro": erro}), 400
            aplicou_filtro = True
            if campo["tipo"] == "texto":
                query += f" AND LOWER(livros.{nome}) LIKE LOWER(?)"
                parametros.append(f"%{valor_conv}%")
            else:
                query += f" AND livros.{nome} = ?"
                parametros.append(valor_conv)

    if not aplicou_filtro:
        return jsonify({"erro": "Informe pelo menos um parâmetro de busca válido."}), 400

    query += " ORDER BY livros.id"
    conexao = None
    try:
        conexao = conectar_banco()
        itens = conexao.execute(query, tuple(parametros)).fetchall()
        if not itens:
            return jsonify({"erro": "Nenhum registro encontrado com os critérios informados."}), 404
        return jsonify([_serializar(item) for item in itens]), 200

    except sqlite3.Error:
        return jsonify({"erro": "Erro interno ao buscar livros."}), 500

    finally:
        if conexao:
            conexao.close()

#Permitir consultar os dados do autor relacionado ao livro.
@livros_bp.route("/livros/<int:livro_id>/autor", methods=["GET"])
def consultar_autor_do_livro(livro_id):
    conexao = None
    try:
        conexao = conectar_banco()
        query = """
            SELECT autores.* 
            FROM livros
            INNER JOIN autores ON livros.autor_id = autores.id
            WHERE livros.id = ?
        """
        autor = conexao.execute(query, (livro_id,)).fetchone()

        if not autor:
            return jsonify({"erro": "Livro não encontrado ou sem autor vinculado."}), 404

        return jsonify(dict(autor)), 200

    except sqlite3.Error:
        return jsonify({"erro": "Erro interno ao consultar o autor do livro."}), 500

    finally:
        if conexao:
            conexao.close()


@livros_bp.route("/livros/<int:id>", methods=["GET"])
def buscar_livro(id):
    select_sql, joins_sql = _montar_select_e_joins()
    conexao = None
    try:
        conexao = conectar_banco()
        item = conexao.execute(
            f"SELECT {select_sql} FROM livros {joins_sql} WHERE livros.id = ?",
            (id,),
        ).fetchone()

        if item is None:
            return jsonify({"erro": "Livro não encontrado(a)."}), 404

        return jsonify(_serializar(item)), 200

    except sqlite3.Error:
        return jsonify({"erro": "Erro interno ao buscar livro."}), 500

    finally:
        if conexao:
            conexao.close()


@livros_bp.route("/livros", methods=["POST"])
@admin_required
def cadastrar_livro():
    dados = request.get_json(silent=True)

    if not dados or not isinstance(dados, dict):
        return jsonify({"erro": "Envie os dados em formato JSON válido."}), 400

    if "autor" in dados:
            return jsonify({"erro": "Não envie o nome do autor diretamente; informe apenas o autor_id."}), 400
    valores = {}

    for campo in CAMPOS:
        nome = campo["nome"]
        val, erro = _converter_valor(
            dados.get(nome),
            campo["tipo"],
            nome,
            campo.get("obrigatorio", True),
            campo.get("positivo", False),
        )
        if erro:
            return jsonify({"erro": erro}), 400
        valores[nome] = val

    for fk in FKS:
        col = fk["coluna"]
        bruto = dados.get(col)
        if bruto is None or (isinstance(bruto, str) and bruto.strip() == ""):
            if fk["obrigatorio"]:
                return jsonify({"erro": f"O campo {col} é obrigatório e deve ser um número inteiro positivo."}), 400
            valores[col] = None
        else:
            fk_int = _extrair_inteiro_positivo(bruto)
            if fk_int is None:
                return jsonify({"erro": f"O campo {col} deve ser um número inteiro positivo."}), 400
            valores[col] = fk_int

    colunas = [c["nome"] for c in CAMPOS] + [fk["coluna"] for fk in FKS]
    colunas_sql = ", ".join(colunas)
    placeholders = ", ".join("?" for _ in colunas)
    tupla_valores = tuple(valores[col] for col in colunas)
    select_sql, joins_sql = _montar_select_e_joins()

    conexao = None
    try:
        conexao = conectar_banco()
        for fk in FKS:
            fk_val = valores[fk["coluna"]]
            if fk_val is not None:
                existe = conexao.execute(
                    f"SELECT id FROM {fk['tabela_ref']} WHERE id = ?",
                    (fk_val,),
                ).fetchone()
                if existe is None:
                    return jsonify({"erro": f"Registro informado em {fk['coluna']} não existe."}), 404

        cursor = conexao.cursor()
        cursor.execute(
            f"INSERT INTO livros ({colunas_sql}) VALUES ({placeholders})",
            tupla_valores,
        )
        conexao.commit()

        novo_id = cursor.lastrowid
        criado = conexao.execute(
            f"SELECT {select_sql} FROM livros {joins_sql} WHERE livros.id = ?",
            (novo_id,),
        ).fetchone()

        return jsonify({
            "mensagem": "Livro cadastrado(a) com sucesso!",
            "livro": _serializar(criado),
        }), 201

    except sqlite3.IntegrityError:
        if conexao:
            conexao.rollback()
        return jsonify({"erro": "Já existe um registro cadastrado com este valor único."}), 409

    except sqlite3.Error:
        if conexao:
            conexao.rollback()
        return jsonify({"erro": "Erro interno ao cadastrar livro."}), 500

    finally:
        if conexao:
            conexao.close()


@livros_bp.route("/livros/<int:id>", methods=["PUT"])
@admin_required
def atualizar_livro(id):
    dados = request.get_json(silent=True)

    if not dados or not isinstance(dados, dict):
        return jsonify({"erro": "Envie os dados em formato JSON válido."}), 400

    valores = {}
    for campo in CAMPOS:
        nome = campo["nome"]
        val, erro = _converter_valor(
            dados.get(nome),
            campo["tipo"],
            nome,
            campo.get("obrigatorio", True),
            campo.get("positivo", False),
        )
        if erro:
            return jsonify({"erro": erro}), 400
        valores[nome] = val

    for fk in FKS:
        col = fk["coluna"]
        bruto = dados.get(col)
        if bruto is None or (isinstance(bruto, str) and bruto.strip() == ""):
            if fk["obrigatorio"]:
                return jsonify({"erro": f"O campo {col} é obrigatório e deve ser um número inteiro positivo."}), 400
            valores[col] = None
        else:
            fk_int = _extrair_inteiro_positivo(bruto)
            if fk_int is None:
                return jsonify({"erro": f"O campo {col} deve ser um número inteiro positivo."}), 400
            valores[col] = fk_int

    colunas = [c["nome"] for c in CAMPOS] + [fk["coluna"] for fk in FKS]
    set_clause = ", ".join(f"{col} = ?" for col in colunas)
    tupla_valores = tuple(valores[col] for col in colunas) + (id,)
    select_sql, joins_sql = _montar_select_e_joins()

    conexao = None
    try:
        conexao = conectar_banco()
        item = conexao.execute(
            "SELECT id FROM livros WHERE id = ?",
            (id,),
        ).fetchone()

        if item is None:
            return jsonify({"erro": "Livro não encontrado(a)."}), 404

        for fk in FKS:
            fk_val = valores[fk["coluna"]]
            if fk_val is not None:
                existe = conexao.execute(
                    f"SELECT id FROM {fk['tabela_ref']} WHERE id = ?",
                    (fk_val,),
                ).fetchone()
                if existe is None:
                    return jsonify({"erro": f"Registro informado em {fk['coluna']} não existe."}), 404

        conexao.execute(
            f"UPDATE livros SET {set_clause} WHERE id = ?",
            tupla_valores,
        )
        conexao.commit()

        atualizado = conexao.execute(
            f"SELECT {select_sql} FROM livros {joins_sql} WHERE livros.id = ?",
            (id,),
        ).fetchone()

        return jsonify({
            "mensagem": "Livro atualizado(a) com sucesso!",
            "livro": _serializar(atualizado),
        }), 200

    except sqlite3.IntegrityError:
        if conexao:
            conexao.rollback()
        return jsonify({"erro": "Já existe um registro cadastrado com este valor único."}), 409

    except sqlite3.Error:
        if conexao:
            conexao.rollback()
        return jsonify({"erro": "Erro interno ao atualizar livro."}), 500

    finally:
        if conexao:
            conexao.close()


@livros_bp.route("/livros/<int:id>", methods=["PATCH"])
@admin_required
def atualizar_livro_parcial(id):
    dados = request.get_json(silent=True)

    if not dados or not isinstance(dados, dict):
        return jsonify({"erro": "Envie os dados em formato JSON válido."}), 400

    campos_aceitos = {c["nome"] for c in CAMPOS} | {fk["coluna"] for fk in FKS}
    if not any(chave in campos_aceitos for chave in dados):
        return jsonify({"erro": "Informe pelo menos um campo válido para atualização."}), 400

    colunas = [c["nome"] for c in CAMPOS] + [fk["coluna"] for fk in FKS]
    colunas_sql = ", ".join(colunas)
    select_sql, joins_sql = _montar_select_e_joins()

    conexao = None
    try:
        conexao = conectar_banco()
        atual = conexao.execute(
            f"SELECT id, {colunas_sql} FROM livros WHERE id = ?",
            (id,),
        ).fetchone()

        if atual is None:
            return jsonify({"erro": "Livro não encontrado(a)."}), 404

        novos_valores = {col: atual[col] for col in colunas}

        for campo in CAMPOS:
            nome = campo["nome"]
            if nome in dados:
                val, erro = _converter_valor(
                    dados.get(nome),
                    campo["tipo"],
                    nome,
                    campo.get("obrigatorio", True),
                    campo.get("positivo", False),
                )
                if erro:
                    return jsonify({"erro": erro}), 400
                novos_valores[nome] = val

        for fk in FKS:
            col = fk["coluna"]
            if col in dados:
                bruto = dados.get(col)
                if bruto is None or (isinstance(bruto, str) and bruto.strip() == ""):
                    if fk["obrigatorio"]:
                        return jsonify({"erro": f"O campo {col} é obrigatório e deve ser um número inteiro positivo."}), 400
                    novos_valores[col] = None
                else:
                    fk_int = _extrair_inteiro_positivo(bruto)
                    if fk_int is None:
                        return jsonify({"erro": f"O campo {col} deve ser um número inteiro positivo."}), 400
                    novos_valores[col] = fk_int

        for fk in FKS:
            fk_val = novos_valores[fk["coluna"]]
            if fk_val is not None:
                existe = conexao.execute(
                    f"SELECT id FROM {fk['tabela_ref']} WHERE id = ?",
                    (fk_val,),
                ).fetchone()
                if existe is None:
                    return jsonify({"erro": f"Registro informado em {fk['coluna']} não existe."}), 404

        set_clause = ", ".join(f"{col} = ?" for col in colunas)
        tupla_valores = tuple(novos_valores[col] for col in colunas) + (id,)

        conexao.execute(
            f"UPDATE livros SET {set_clause} WHERE id = ?",
            tupla_valores,
        )
        conexao.commit()

        atualizado = conexao.execute(
            f"SELECT {select_sql} FROM livros {joins_sql} WHERE livros.id = ?",
            (id,),
        ).fetchone()

        return jsonify({
            "mensagem": "Livro atualizado(a) parcialmente com sucesso!",
            "livro": _serializar(atualizado),
        }), 200

    except sqlite3.IntegrityError:
        if conexao:
            conexao.rollback()
        return jsonify({"erro": "Já existe um registro cadastrado com este valor único."}), 409

    except sqlite3.Error:
        if conexao:
            conexao.rollback()
        return jsonify({"erro": "Erro interno ao atualizar livro."}), 500

    finally:
        if conexao:
            conexao.close()


@livros_bp.route("/livros/<int:id>", methods=["DELETE"])
@admin_required
def excluir_livro(id):
    if SOMENTE_ADMIN_DELETE:
        perfil = (get_jwt().get("perfil") or "").lower()
        if perfil not in {"admin", "administrador"}:
            return jsonify({"erro": "Acesso negado. Apenas administradores podem excluir registros."}), 403

    conexao = None
    try:
        conexao = conectar_banco()
        item = conexao.execute(
            "SELECT id FROM livros WHERE id = ?",
            (id,),
        ).fetchone()

        if item is None:
            return jsonify({"erro": "Livro não encontrado(a)."}), 404

        conexao.execute("DELETE FROM livros WHERE id = ?", (id,))
        conexao.commit()

        return jsonify({"mensagem": "Livro excluído(a) com sucesso!"}), 200

    except sqlite3.IntegrityError:
        if conexao:
            conexao.rollback()
        return jsonify({
            "erro": "Não é possível excluir livro pois existem registros vinculados."
        }), 409

    except sqlite3.Error:
        if conexao:
            conexao.rollback()
        return jsonify({"erro": "Erro interno ao excluir livro."}), 500

    finally:
        if conexao:
            conexao.close()
