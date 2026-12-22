"""
Crée le premier compte administrateur.
À lancer une seule fois, depuis le dossier surveillance-app : py creer_admin.py
"""
from getpass import getpass
from werkzeug.security import generate_password_hash
from db import query, execute

login = input("Identifiant de l'administrateur : ").strip()
mot_de_passe = getpass("Mot de passe (8 caractères minimum, saisie masquée) : ")

if len(mot_de_passe) < 8:
    print("Mot de passe trop court. Relancez le script.")
elif query("SELECT 1 FROM utilisateur WHERE login = %s", (login,)):
    print("Cet identifiant existe déjà.")
else:
    execute(
        "INSERT INTO utilisateur (login, mot_de_passe, nom_affiche, role, actif) "
        "VALUES (%s, %s, %s, 'ADMIN', 1)",
        (login, generate_password_hash(mot_de_passe), login),
    )
    print(f"Administrateur « {login} » créé.")