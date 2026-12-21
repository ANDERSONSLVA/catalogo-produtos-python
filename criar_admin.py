from werkzeug.security import generate_password_hash
from db import conectar

nome = "Administrador"
email = "admin@loja.com"
senha_pura = "123456"  # Pode trocar pela senha que você quiser

senha_hash = generate_password_hash(senha_pura)

conn = conectar()
cursor = conn.cursor()

cursor.execute(
    "INSERT INTO usuarios (nome, email, senha_hash) VALUES (%s, %s, %s)",
    (nome, email, senha_hash)
)

conn.commit()
cursor.close()
conn.close()

print("Administrador criado com sucesso!")