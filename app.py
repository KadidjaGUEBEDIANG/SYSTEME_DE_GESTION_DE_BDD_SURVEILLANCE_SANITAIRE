from flask import Flask, render_template
from db import query

app = Flask(__name__)

@app.route("/")
def accueil():
    return render_template("accueil.html")

@app.route("/cas")
def liste_cas():
    cas = query("""
        SELECT c.id_cas, p.code_patient, m.nom_maladie,
               c.classification, c.date_debut_symptomes, z.nom_zone
        FROM cas c
        JOIN patient p ON p.id_patient = c.id_patient
        JOIN maladie m ON m.id_maladie = c.id_maladie
        JOIN zone_geo z ON z.id_zone = c.id_zone
        ORDER BY c.date_debut_symptomes DESC
        LIMIT 100
    """)
    return render_template("cas.html", cas=cas)

@app.route("/stats")
def stats():
    effectifs = query("""
        SELECT m.nom_maladie, c.classification, COUNT(*) AS nb_cas
        FROM cas c
        JOIN maladie m ON m.id_maladie = c.id_maladie
        GROUP BY m.nom_maladie, c.classification
        ORDER BY m.nom_maladie, FIELD(c.classification, 'CONFIRME', 'PROBABLE', 'SUSPECT')
    """)
    return render_template("stats.html", effectifs=effectifs)
@app.route("/courbe")
def courbe():
    semaines = query("""
        SELECT YEARWEEK(c.date_debut_symptomes, 3) AS semaine_iso,
               COUNT(*) AS nb_cas
        FROM cas c
        JOIN maladie m ON m.id_maladie = c.id_maladie
        WHERE m.nom_maladie = 'Dengue'
          AND c.classification IN ('CONFIRME', 'PROBABLE')
        GROUP BY YEARWEEK(c.date_debut_symptomes, 3)
        ORDER BY semaine_iso
    """)
    return render_template("courbe.html", semaines=semaines)    
@app.route("/letalite")
def letalite():
    lignes = query("""
        SELECT m.nom_maladie,
               COUNT(*) AS cas_confirmes,
               SUM(EXISTS (SELECT 1 FROM evolution_cas e
                           WHERE e.id_cas = c.id_cas AND e.etat = 'DECEDE')) AS deces,
               ROUND(100 * SUM(EXISTS (SELECT 1 FROM evolution_cas e
                                       WHERE e.id_cas = c.id_cas AND e.etat = 'DECEDE'))
                     / COUNT(*), 1) AS letalite_pct
        FROM cas c
        JOIN maladie m ON m.id_maladie = c.id_maladie
        WHERE c.classification = 'CONFIRME'
        GROUP BY m.id_maladie, m.nom_maladie
    """)
    return render_template("letalite.html", lignes=lignes)
if __name__ == "__main__":
    app.run(debug=True)