from flask import Flask, render_template, request, redirect, session
import pymysql
from db import query, execute
from outils import normaliser_nom, normaliser_prenom, normaliser_structure
import os
from werkzeug.security import check_password_hash

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "cle-de-test-a-remplacer")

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

@app.route("/maladies", methods=["GET", "POST"])
def maladies():
    erreur = None

    if request.method == "POST":
        nom = " ".join(request.form.get("nom_maladie", "").split())
        code = request.form.get("code_cim10", "").strip() or None
        duree = request.form.get("duree_incubation_jours", "").strip() or None

        if not nom:
            erreur = "Le nom de la maladie est obligatoire."
        else:
            try:
                execute(
                    "INSERT INTO maladie (nom_maladie, code_cim10, duree_incubation_jours) "
                    "VALUES (%s, %s, %s)",
                    (nom, code, duree),
                )
                return redirect("/maladies?ok=1")
            except pymysql.err.IntegrityError:
                erreur = "Cette maladie existe déjà dans la base."

    liste = query("SELECT * FROM maladie ORDER BY nom_maladie")
    recentes = query("""
        SELECT nom_maladie, code_cim10, duree_incubation_jours
        FROM maladie
        ORDER BY id_maladie DESC
        LIMIT 10
    """)

    # Toutes les variables utilisées par le template sont transmises ici
    return render_template(
        "maladies.html",
        maladies=liste,
        recentes=recentes,
        erreur=erreur,
        ok=request.args.get("ok"),
    )
@app.route("/patients", methods=["GET", "POST"])
def patients():
    erreur = None

    if request.method == "POST":
        nom = normaliser_nom(request.form.get("nom", ""))
        prenom = normaliser_prenom(request.form.get("prenom", ""))
        date_naissance = request.form.get("date_naissance", "").strip()
        sexe = request.form.get("sexe", "").strip()
        telephone = request.form.get("telephone", "").strip() or None

        if not (nom and prenom and date_naissance and sexe):
            erreur = "Tous les champs marqués * sont obligatoires."
        else:
            prochain = query("SELECT COALESCE(MAX(id_patient), 0) + 1 AS n FROM patient")[0]["n"]
            code = f"P{prochain:04d}"
            execute(
                "INSERT INTO patient (code_patient, nom, prenom, date_naissance, sexe, telephone) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                (code, nom, prenom, date_naissance, sexe, telephone),
            )
            return redirect("/patients?ok=1")

    liste = query("SELECT * FROM patient ORDER BY id_patient DESC LIMIT 10")
    return render_template(
        "patients.html",
        patients=liste,
        erreur=erreur,
        ok=request.args.get("ok"),
    )

@app.route("/nouveau-cas", methods=["GET", "POST"])
def nouveau_cas():
    erreur = None

    if request.method == "POST":
        id_patient = request.form.get("id_patient")
        id_maladie = request.form.get("id_maladie")
        id_zone = request.form.get("id_zone")
        id_structure = request.form.get("id_structure")
        debut = request.form.get("date_debut_symptomes")
        notif = request.form.get("date_notification")
        classification = request.form.get("classification")

        if not all([id_patient, id_maladie, id_zone, id_structure, debut, notif, classification]):
            erreur = "Tous les champs sont obligatoires."
        elif notif < debut:
            erreur = "La date de notification ne peut pas être antérieure au début des symptômes."
        else:
            execute(
                "INSERT INTO cas (date_debut_symptomes, date_notification, classification, "
                "id_patient, id_maladie, id_zone, id_structure) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s)",
                (debut, notif, classification, id_patient, id_maladie, id_zone, id_structure),
            )
            return redirect("/nouveau-cas?ok=1")

    patients = query("SELECT id_patient, code_patient, nom, prenom FROM patient ORDER BY nom, prenom")
    maladies = query("SELECT id_maladie, nom_maladie FROM maladie ORDER BY nom_maladie")
    structures = query("SELECT id_structure, nom_structure FROM structure_sante ORDER BY nom_structure")

    # Régions du Sénégal et communes rattachées à chacune
    zones = query("""
        SELECT z.id_zone, z.code_zone, z.nom_zone, z.id_zone_parent, n.rang
        FROM zone_geo z
        JOIN niveau_geo n ON n.id_niveau = z.id_niveau
    """)
    par_id = {z["id_zone"]: z for z in zones}

    def region_de(id_zone):
        """Remonte la hiérarchie jusqu'à la région (rang 1)."""
        zone = par_id.get(id_zone)
        while zone and zone["rang"] != 1:
            zone = par_id.get(zone["id_zone_parent"])
        return zone["id_zone"] if zone else None

    regions = sorted(
        [{"id": z["id_zone"], "nom": z["nom_zone"]}
         for z in zones if z["rang"] == 1 and z["code_zone"].startswith("SN-")],
        key=lambda r: r["nom"],
    )

    communes_par_region = {}
    for z in zones:
        if z["rang"] == 3:
            r = region_de(z["id_zone"])
            if r is not None:
                communes_par_region.setdefault(r, []).append({"id": z["id_zone"], "nom": z["nom_zone"]})
    for liste in communes_par_region.values():
        liste.sort(key=lambda c: c["nom"])
        cas_recents = query("""
        SELECT c.id_cas, p.code_patient, m.nom_maladie, c.classification, c.date_notification
        FROM cas c
        JOIN patient p ON p.id_patient = c.id_patient
        JOIN maladie m ON m.id_maladie = c.id_maladie
        ORDER BY c.id_cas DESC
        LIMIT 10
    """)
        
    return render_template(
        "nouveau_cas.html",
        patients=patients,
        maladies=maladies,
        regions=regions,
        communes_par_region=communes_par_region,
        structures=structures,
        cas_recents=cas_recents,
        erreur=erreur,
        ok=request.args.get("ok"),
    )
@app.route("/tests", methods=["GET", "POST"])
def tests():
    erreur = None

    if request.method == "POST":
        id_cas = request.form.get("id_cas")
        type_test = request.form.get("type_test")
        date_prelevement = request.form.get("date_prelevement")
        id_structure = request.form.get("id_structure")
        resultat = request.form.get("resultat") or None
        date_resultat = request.form.get("date_resultat") or None

        if not all([id_cas, type_test, date_prelevement, id_structure]):
            erreur = "Le cas, le type de test, la date de prélèvement et le laboratoire sont obligatoires."
        elif date_resultat and date_resultat < date_prelevement:
            erreur = "La date du résultat ne peut pas être antérieure à la date de prélèvement."
        elif resultat and not date_resultat:
            erreur = "Un résultat rendu doit avoir une date de résultat."
        elif date_resultat and not resultat:
            erreur = "Une date de résultat doit être accompagnée d'un résultat."
        else:
            execute(
                "INSERT INTO test_labo (type_test, date_prelevement, date_resultat, resultat, id_cas, id_structure) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                (type_test, date_prelevement, date_resultat, resultat, id_cas, id_structure),
            )
            return redirect("/tests?ok=1")

    cas = query("""
        SELECT c.id_cas, p.code_patient, m.nom_maladie, c.date_debut_symptomes
        FROM cas c
        JOIN patient p ON p.id_patient = c.id_patient
        JOIN maladie m ON m.id_maladie = c.id_maladie
        ORDER BY c.id_cas DESC
        LIMIT 200
    """)
    labos = query("SELECT id_structure, nom_structure FROM structure_sante ORDER BY nom_structure")
    derniers = query("""
        SELECT t.id_test, t.type_test, t.date_prelevement, t.resultat,
               c.id_cas, p.code_patient
        FROM test_labo t
        JOIN cas c ON c.id_cas = t.id_cas
        JOIN patient p ON p.id_patient = c.id_patient
        ORDER BY t.id_test DESC
        LIMIT 10
    """)

    # Toutes les variables utilisées par le template sont transmises ici
    return render_template(
        "tests.html",
        cas=cas,
        labos=labos,
        derniers=derniers,
        erreur=erreur,
        ok=request.args.get("ok"),
    )
@app.route("/evolution", methods=["GET", "POST"])
def evolution():
    erreur = None

    if request.method == "POST":
        id_cas = request.form.get("id_cas")
        etat = request.form.get("etat")
        date_evolution = request.form.get("date_evolution")

        if not all([id_cas, etat, date_evolution]):
            erreur = "Tous les champs sont obligatoires."
        else:
            # Une évolution ne peut pas précéder le début des symptômes
            debut = query(
                "SELECT date_debut_symptomes FROM cas WHERE id_cas = %s", (id_cas,)
            )[0]["date_debut_symptomes"]

            if date_evolution < str(debut):
                erreur = f"La date d'évolution ne peut pas être antérieure au début des symptômes ({debut})."
            else:
                execute(
                    "INSERT INTO evolution_cas (date_evolution, etat, id_cas) VALUES (%s, %s, %s)",
                    (date_evolution, etat, id_cas),
                )
                return redirect("/evolution?ok=1")

    cas = query("""
        SELECT c.id_cas, c.classification, p.code_patient, m.nom_maladie, c.date_debut_symptomes
        FROM cas c
        JOIN patient p ON p.id_patient = c.id_patient
        JOIN maladie m ON m.id_maladie = c.id_maladie
        ORDER BY c.id_cas DESC
        LIMIT 200
    """)
    derniers = query("""
        SELECT e.id_evolution, e.date_evolution, e.etat, c.id_cas, p.code_patient
        FROM evolution_cas e
        JOIN cas c ON c.id_cas = e.id_cas
        JOIN patient p ON p.id_patient = c.id_patient
        ORDER BY e.id_evolution DESC
        LIMIT 10
    """)

    # Toutes les variables utilisées par le template sont transmises ici
    return render_template(
        "evolution.html",
        cas=cas,
        derniers=derniers,
        erreur=erreur,
        ok=request.args.get("ok"),
    )
@app.route("/indicateurs")
def indicateurs():
    import statistics
    from collections import Counter

    maladies = query("SELECT id_maladie, nom_maladie FROM maladie ORDER BY nom_maladie")
    if not maladies:
        return render_template("indicateurs.html", maladies=[], choix=None, total=0)

    # Maladie choisie dans la liste déroulante (par défaut, la première)
    choix = request.args.get("maladie", type=int) or maladies[0]["id_maladie"]
    maladie_nom = next((m["nom_maladie"] for m in maladies if m["id_maladie"] == choix), "")

    cas = query("""
        SELECT c.id_cas, c.classification, c.date_debut_symptomes, c.date_notification,
               p.sexe, TIMESTAMPDIFF(YEAR, p.date_naissance, c.date_debut_symptomes) AS age
        FROM cas c
        JOIN patient p ON p.id_patient = c.id_patient
        WHERE c.id_maladie = %s
    """, (choix,))

    total = len(cas)
    confirmes = [c for c in cas if c["classification"] == "CONFIRME"]
    nb_conf = len(confirmes)
    hommes = sum(1 for c in cas if c["sexe"] == "M")
    femmes = total - hommes

    def resume(valeurs):
        """Médiane, quartiles, moyenne et écart-type d'une liste de valeurs."""
        if not valeurs:
            return None
        v = sorted(valeurs)
        res = {"mediane": statistics.median(v), "moyenne": round(statistics.mean(v), 1)}
        if len(v) >= 2:
            q = statistics.quantiles(v, n=4)
            res["q1"], res["q3"] = q[0], q[2]
            res["ecart_type"] = round(statistics.stdev(v), 1)
        return res

    def pct(a, b):
        return round(100 * a / b, 1) if b else None

    age = resume([c["age"] for c in cas if c["age"] is not None])
    delai = resume([(c["date_notification"] - c["date_debut_symptomes"]).days for c in cas])

    mois_noms = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
                 "août", "septembre", "octobre", "novembre", "décembre"]
    mois = Counter(c["date_debut_symptomes"].month for c in cas)
    mois_pic = mois_noms[mois.most_common(1)[0][0] - 1] if mois else None

    # Létalité : décès parmi les cas confirmés
    deces_ids = {r["id_cas"] for r in query("SELECT id_cas FROM evolution_cas WHERE etat = 'DECEDE'")}
    nb_deces = sum(1 for c in confirmes if c["id_cas"] in deces_ids)

    return render_template(
        "indicateurs.html",
        maladies=maladies,
        choix=choix,
        maladie_nom=maladie_nom,
        total=total,
        nb_conf=nb_conf,
        nb_deces=nb_deces,
        pct_h=pct(hommes, total),
        pct_f=pct(femmes, total),
        ratio=round(hommes / femmes, 2) if femmes else None,
        age=age,
        delai=delai,
        mois_pic=mois_pic,
        letalite=pct(nb_deces, nb_conf),
    )
@app.route("/structures", methods=["GET", "POST"])
def structures():
    erreur = None

    if request.method == "POST":
        nom = normaliser_structure(request.form.get("nom_structure", ""))
        type_structure = request.form.get("type_structure", "").strip()
        adresse = " ".join(request.form.get("adresse", "").split()) or None
        id_region = request.form.get("id_region", "").strip()

        if not (nom and type_structure and id_region):
            erreur = "Le nom, le type de structure et la région sont obligatoires."
        else:
            existantes = query("SELECT nom_structure FROM structure_sante")
            deja = {normaliser_structure(s["nom_structure"]).lower() for s in existantes}
            if nom.lower() in deja:
                erreur = f"La structure « {nom} » existe déjà dans la base."
            else:
                execute(
                    "INSERT INTO structure_sante (nom_structure, type_structure, adresse, id_zone) "
                    "VALUES (%s, %s, %s, %s)",
                    (nom, type_structure, adresse, id_region),
                )
                return redirect("/structures?ok=1")

    regions = query("""
        SELECT z.id_zone, z.nom_zone
        FROM zone_geo z
        JOIN niveau_geo n ON n.id_niveau = z.id_niveau AND n.rang = 1
        WHERE LEFT(z.code_zone, 3) = 'SN-'
        ORDER BY z.nom_zone
    """)
    liste = query("SELECT nom_structure, type_structure, adresse FROM structure_sante ORDER BY nom_structure")
    recentes = query("""
        SELECT nom_structure, type_structure, adresse
        FROM structure_sante
        ORDER BY id_structure DESC
        LIMIT 10
    """)

    # Toutes les variables utilisées par le template sont transmises ici
    return render_template(
        "structures.html",
        regions=regions,
        structures=liste,
        recentes=recentes,
        erreur=erreur,
        ok=request.args.get("ok"),
    )
@app.before_request
def verifier_connexion():
    """Toutes les pages exigent une connexion, sauf la page de connexion et les fichiers statiques."""
    if request.endpoint in (None, "connexion", "inscription", "static"):        return None
    if "id_utilisateur" not in session:
        return redirect("/connexion")


@app.route("/connexion", methods=["GET", "POST"])
def connexion():
    erreur = None

    if request.method == "POST":
        login = request.form.get("login", "").strip().lower()
        mot_de_passe = request.form.get("mot_de_passe", "")

        rows = query("SELECT * FROM utilisateur WHERE login = %s", (login,))
        if not rows or not check_password_hash(rows[0]["mot_de_passe"], mot_de_passe):
            erreur = "Identifiant ou mot de passe incorrect."
        elif not rows[0]["actif"]:
            erreur = "Votre compte est en attente de validation par l'administrateur."
        else:
            u = rows[0]
            session.clear()
            session["id_utilisateur"] = u["id_utilisateur"]
            session["nom_affiche"] = u["nom_affiche"]
            session["role"] = u["role"]
            session["id_structure"] = u["id_structure"]
            return redirect("/")

    return render_template("connexion.html", erreur=erreur)


@app.route("/deconnexion")
def deconnexion():
    session.clear()
    return redirect("/connexion")
def est_admin():
    return session.get("role") == "ADMIN"


@app.route("/inscription", methods=["GET", "POST"])
def inscription():
    erreur = None

    if request.method == "POST":
        login = request.form.get("login", "").strip().lower()
        mot_de_passe = request.form.get("mot_de_passe", "")
        nom = " ".join(request.form.get("nom_affiche", "").split())
        id_structure = request.form.get("id_structure", "").strip()

        if not all([login, mot_de_passe, nom, id_structure]):
            erreur = "Tous les champs sont obligatoires."
        elif len(mot_de_passe) < 8:
            erreur = "Le mot de passe doit contenir au moins 8 caractères."
        elif query("SELECT 1 FROM utilisateur WHERE login = %s", (login,)):
            erreur = "Cet identifiant est déjà utilisé."
        else:
            execute(
                "INSERT INTO utilisateur (login, mot_de_passe, nom_affiche, role, id_structure, actif) "
                "VALUES (%s, %s, %s, 'STRUCTURE', %s, 0)",
                (login, generate_password_hash(mot_de_passe), nom, id_structure),
            )
            return redirect("/inscription?ok=1")

    structures = query("SELECT id_structure, nom_structure FROM structure_sante ORDER BY nom_structure")
    return render_template("inscription.html", structures=structures, erreur=erreur, ok=request.args.get("ok"))


@app.route("/admin/comptes")
def admin_comptes():
    if not est_admin():
        return redirect("/")

    en_attente = query("""
        SELECT u.id_utilisateur, u.login, u.nom_affiche, s.nom_structure
        FROM utilisateur u
        LEFT JOIN structure_sante s ON s.id_structure = u.id_structure
        WHERE u.actif = 0
        ORDER BY u.id_utilisateur
    """)
    comptes = query("""
        SELECT u.id_utilisateur, u.login, u.nom_affiche, u.role, u.actif, s.nom_structure
        FROM utilisateur u
        LEFT JOIN structure_sante s ON s.id_structure = u.id_structure
        ORDER BY u.role, u.login
    """)
    return render_template(
        "admin_comptes.html",
        en_attente=en_attente,
        comptes=comptes,
        erreur=request.args.get("erreur"),
        ok=request.args.get("ok"),
    )


@app.route("/admin/action", methods=["POST"])
def admin_action():
    if not est_admin():
        return redirect("/")

    id_utilisateur = request.form.get("id_utilisateur", "")
    action = request.form.get("action", "")

    # Protection : un administrateur ne peut pas se désactiver ni retirer son propre rôle
    if str(session["id_utilisateur"]) == id_utilisateur and action in ("desactiver", "retirer_admin"):
        return redirect("/admin/comptes?erreur=1")

    if action == "valider":
        execute("UPDATE utilisateur SET actif = 1 WHERE id_utilisateur = %s", (id_utilisateur,))
    elif action == "desactiver":
        execute("UPDATE utilisateur SET actif = 0 WHERE id_utilisateur = %s", (id_utilisateur,))
    elif action == "promouvoir":
        execute("UPDATE utilisateur SET role = 'ADMIN' WHERE id_utilisateur = %s", (id_utilisateur,))
    elif action == "retirer_admin":
        execute("UPDATE utilisateur SET role = 'STRUCTURE' WHERE id_utilisateur = %s", (id_utilisateur,))

    return redirect("/admin/comptes?ok=1")

if __name__ == "__main__":
    app.run(debug=True)