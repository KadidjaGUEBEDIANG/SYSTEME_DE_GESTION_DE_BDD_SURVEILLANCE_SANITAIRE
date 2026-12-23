import os
import smtplib
from email.message import EmailMessage

def envoyer_courriel(destinataire, sujet, texte):
    """Envoie un e-mail si un serveur est configuré (variables MAIL_*).
    Sinon, affiche le message dans le terminal : c'est le mode test."""
    serveur = os.getenv("MAIL_SERVER")
    if not serveur:
        print(f"\n--- COURRIEL (mode test) ---\nÀ : {destinataire}\nSujet : {sujet}\n{texte}\n---------------\n")
        return

    msg = EmailMessage()
    msg["Subject"] = sujet
    msg["From"] = os.getenv("MAIL_FROM")
    msg["To"] = destinataire
    msg.set_content(texte)
    with smtplib.SMTP(serveur, int(os.getenv("MAIL_PORT", 587))) as s:
        s.starttls()
        s.login(os.getenv("MAIL_USER"), os.getenv("MAIL_PASSWORD"))
        s.send_message(msg)