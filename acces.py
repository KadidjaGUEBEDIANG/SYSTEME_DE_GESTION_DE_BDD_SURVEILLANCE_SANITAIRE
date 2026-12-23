from functools import wraps
from flask import session, abort
from db import query

def est_admin():
    return session.get("role") == "ADMIN"

def id_structure_session():
    return session.get("id_structure")

def admin_requis(f):
    """Refuse l'accès (erreur 403) à tout compte qui n'est pas administrateur."""
    @wraps(f)
    def interieur(*args, **kwargs):
        if not est_admin():
            abort(403)
        return f(*args, **kwargs)
    return interieur

def filtre_cas(alias="c"):
    """Condition SQL limitant les cas à ceux de la structure connectée."""
    if est_admin():
        return "1=1", []
    s = id_structure_session()
    if s is None:
        return "1=0", []
    return f"{alias}.id_structure = %s", [s]

def filtre_patients(alias="p"):
    """Patients visibles : créés par la structure, ou ayant un cas chez elle."""
    if est_admin():
        return "1=1", []
    s = id_structure_session()
    if s is None:
        return "1=0", []
    return (f"({alias}.id_structure = %s OR EXISTS (SELECT 1 FROM cas cc "
            f"WHERE cc.id_patient = {alias}.id_patient AND cc.id_structure = %s))"), [s, s]

def cas_autorise(id_cas):
    """Vérifie qu'un cas appartient à la structure connectée (toujours vrai pour l'administrateur)."""
    if est_admin():
        return True
    s = id_structure_session()
    return s is not None and bool(
        query("SELECT 1 FROM cas WHERE id_cas = %s AND id_structure = %s", (id_cas, s)))