from db import query

resultat = query("SELECT nom_maladie FROM maladie")
for ligne in resultat:
    print(ligne["nom_maladie"])