import re

def _majuscules(texte):
    """Met en majuscule la première lettre de chaque mot, de chaque segment
    séparé par un trait d'union ou une apostrophe. Ex. : marie-claire -> Marie-Claire"""
    return re.sub(r"(^|[-'])(\w)", lambda m: m.group(1) + m.group(2).upper(), texte)

def normaliser_nom(nom):
    """Nom de famille en MAJUSCULES. Les espaces inutiles sont supprimés.
    Ex. : diop-ndiaye  ->  DIOP-NDIAYE"""
    return " ".join(str(nom).split()).upper()

def normaliser_prenom(prenom):
    """Prénoms : seule la première lettre de chaque mot est en majuscule.
    Ex. : MARIE-CLAIRE  ->  Marie-Claire"""
    return _majuscules(" ".join(str(prenom).split()).lower())

def normaliser_structure(nom):
    """Nom de structure harmonisé : majuscule en début de mot, articles en minuscule.
    Ex. : hôpital  DE dakar-plateau  ->  Hôpital de Dakar-Plateau"""
    petits = {"de", "du", "des", "la", "le", "les", "et", "en", "sur"}
    mots = " ".join(str(nom).split()).lower().split(" ")
    resultat = []
    for i, mot in enumerate(mots):
        if i > 0 and mot in petits:
            resultat.append(mot)
        else:
            resultat.append(_majuscules(mot))
    return " ".join(resultat)