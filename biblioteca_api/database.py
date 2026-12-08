#Mateus Gomes de Moraes Jaensch de Lima
import os
import sqlite3

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "biblioteca.db")


def conectar_banco():
    conexao = sqlite3.connect(DB_PATH)
    conexao.row_factory = sqlite3.Row
    conexao.execute("PRAGMA foreign_keys = ON")
    return conexao


def criar_tabelas():
    conexao = None
    try:
        conexao = conectar_banco()
        cursor = conexao.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS autores (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nome TEXT NOT NULL,
                nacionalidade TEXT
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS livros (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                titulo TEXT NOT NULL UNIQUE,
                ano INTEGER NOT NULL,
                autor_id INTEGER NOT NULL,
                FOREIGN KEY (autor_id) REFERENCES autores(id)
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS usuarios (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nome TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                senha TEXT NOT NULL,
                perfil TEXT DEFAULT 'usuario'
            )
        """)

        cursor.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS idx_usuarios_email
            ON usuarios (email)
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_livros_autor_id
            ON livros (autor_id)
        """)

        conexao.commit()
        print("Banco de dados conectado e tabelas criadas/atualizadas com sucesso!")

    except sqlite3.Error as erro:
        if conexao:
            conexao.rollback()
        print(f"Erro ao criar tabelas: {erro}")
        raise

    finally:
        if conexao:
            conexao.close()


if __name__ == "__main__":
    criar_tabelas()
