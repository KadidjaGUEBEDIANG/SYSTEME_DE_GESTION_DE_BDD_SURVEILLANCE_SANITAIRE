"""
Importe les communes du Sénégal depuis Communes.xlsx dans la base.
À lancer une seule fois, depuis le dossier surveillance-app : py importer_communes.py
"""
from openpyxl import load_workbook
from db import get_connection
from outils import normaliser_structure

# Numéro de région (nomenclature ANSD) -> (nom de la région, code dans la base)
REGIONS = {
    1: ("Dakar", "SN-DK"),
    2: ("Ziguinchor", "SN-ZG"),
    3: ("Diourbel", "SN-DB"),
    4: ("Saint-Louis", "SN-SL"),
    5: ("Tambacounda", "SN-TC"),
    6: ("Kaolack", "SN-KL"),
    7: ("Thiès", "SN-TH"),
    8: ("Louga", "SN-LO"),
    9: ("Fatick", "SN-FK"),
    10: ("Kolda", "SN-KO"),
    11: ("Matam", "SN-MA"),
    12: ("Kaffrine", "SN-KA"),
    13: ("Kédougou", "SN-KE"),
    14: ("Sédhiou", "SN-SE"),
}

def numero_region(code):
    """Le code commune commence par le numéro de région :
    8 chiffres -> 2 premiers chiffres ; 7 chiffres -> 1 premier chiffre."""
    s = str(int(code))
    return int(s[:2]) if len(s) == 8 else int(s[0])

def main():
    wb = load_workbook("Communes.xlsx", read_only=True)
    lignes = [(nom, code) for nom, code in wb.active.iter_rows(values_only=True) if nom and code]
    print(f"{len(lignes)} communes lues dans le fichier")

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            # 1. Régions : ajoutées si elles n'existent pas encore
            id_region = {}
            for num, (nom, code_zone) in REGIONS.items():
                cur.execute("SELECT id_zone FROM zone_geo WHERE code_zone = %s", (code_zone,))
                if cur.fetchone() is None:
                    cur.execute(
                        "INSERT INTO zone_geo (code_zone, nom_zone, population, id_niveau, id_zone_parent) "
                        "VALUES (%s, %s, NULL, 1, NULL)",
                        (code_zone, nom),
                    )
                cur.execute("SELECT id_zone FROM zone_geo WHERE code_zone = %s", (code_zone,))
                id_region[num] = cur.fetchone()["id_zone"]

            # 2. Noms de communes déjà présents, pour éviter les doublons
            cur.execute("SELECT nom_zone FROM zone_geo WHERE id_niveau = 3")
            deja = {normaliser_structure(r["nom_zone"]).lower() for r in cur.fetchall()}

            # 3. Communes
            ajoutees, ignorees, anomalies = {}, 0, []
            for nom, code in lignes:
                num = numero_region(code)
                if num not in REGIONS:
                    anomalies.append((nom, code))
                    continue
                nom_norm = normaliser_structure(nom)
                if nom_norm.lower() in deja:
                    ignorees += 1
                    continue
                cur.execute(
                    "INSERT IGNORE INTO zone_geo (code_zone, nom_zone, population, id_niveau, id_zone_parent) "
                    "VALUES (%s, %s, NULL, 3, %s)",
                    (f"C-{int(code)}", nom_norm, id_region[num]),
                )
                deja.add(nom_norm.lower())
                nom_region = REGIONS[num][0]
                ajoutees[nom_region] = ajoutees.get(nom_region, 0) + 1

        conn.commit()
    finally:
        conn.close()

    print("\nCommunes ajoutées par région :")
    for nom_region in sorted(ajoutees):
        print(f"  {nom_region} : {ajoutees[nom_region]}")
    print(f"\nDéjà présentes (non ajoutées) : {ignorees}")
    if anomalies:
        print("Codes non reconnus (à vérifier) :", anomalies)
    print("Terminé.")

if __name__ == "__main__":
    main()