# Mateus Gomes de Moraes Jaensch de Lima
# API de Biblioteca

API REST em Flask + SQLite + JWT organizada com Blueprints.

## Como executar

    pip install -r requirements.txt
    python app.py

## Estrutura do projeto

    biblioteca_api/
    ├── app.py
    ├── database.py
    ├── biblioteca.db
    ├── requirements.txt
    ├── .gitignore
    ├── .env.example
    ├── README.md
    └── routes/
        ├── __init__.py
        ├── auth.py
        ├── autores.py
        ├── livros.py

### AUTH

Passo 1: Copiar o Token (Rota de Login)

1. Faça uma requisição POST para a sua rota de login (ex: http://localhost:5000/login).
2. Na resposta JSON que aparecer na parte inferior, copie apenas o código do token (sem as aspas).
	• Exemplo: eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...

Passo 2: Configurar a Rota Protegida

1. Abra uma nova aba no Postman (+).
2. Escolha o método HTTP da rota (ex: GET) e digite a URL (ex: http://localhost:5000/profile).
3. Logo abaixo da barra de URL, clique na aba Authorization (Autorização).
4. No menu suspenso Auth Type (ou Type) à esquerda, selecione Bearer Token.
5. No campo Token que aparecerá à direita, cole o token que você copiou no Passo 1.
6. Clique em Send (Enviar)