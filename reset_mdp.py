"""
Réinitialise le mot de passe d'un compte existant.
À lancer depuis le dossier surveillance-app : py reset_mdp.py
"""
from getpass import getpass
from werkzeug.security import generate_password_hash
from db import query, execute

login = input("Identifiant du compte : ").strip()

if not query("SELECT 1 FROM utilisateur WHERE login = %s", (login,)):
    print("Aucun compte ne porte cet identifiant.")
else:
    nouveau = getpass("Nouveau mot de passe (8 caractères minimum, saisie masquée) : ")
    if len(nouveau) < 8:
        print("Mot de passe trop court. Relancez le script.")
    else:
        execute(
            "UPDATE utilisateur SET mot_de_passe = %s WHERE login = %s",
            (generate_password_hash(nouveau), login),
        )
        print(f"Le mot de passe du compte « {login} » a été mis à jour.")