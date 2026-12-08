# -*- coding: utf-8 -*-
"""
TEST_3 – Employés fictifs pour essayer les RH (base de DÉVELOPPEMENT uniquement)
===============================================================================
    odoo-bin shell < TEST_3_employes.py 2>&1 | grep -v " INFO "

MODE = "creer"     : crée 30 employés fictifs répartis dans les 5 départements et les postes du
                     script 16, avec leur responsable, une allocation de congés payés 2026
                     et quelques demandes de congé (validées et en attente).
MODE = "supprimer" : retire tout ce que ce script a créé (employés marqués « TEST »).

Les employés portent l'étiquette « TEST » et un e-mail en @test.epasio.bf.
Ne JAMAIS lancer en production (charger_production.sh ne le lance pas).
"""
from datetime import date

MODE = "creer"

company = env["res.company"].search([("name", "=", "EPASIO")], limit=1)
if not company:
    raise SystemExit("Société EPASIO introuvable.")
env = env(context=dict(env.context, allowed_company_ids=company.ids, tracking_disable=True,
                       mail_create_nosubscribe=True, mail_notrack=True, leave_skip_state_check=True))
Emp = env["hr.employee"].with_context(active_test=False)
Tag = env["hr.employee.category"]
tag = Tag.search([("name", "=", "TEST")], limit=1) or Tag.create({"name": "TEST"})

# ------------------------------------------------------------------ suppression
if MODE == "supprimer":
    emps = Emp.search([("category_ids", "in", tag.ids), ("company_id", "=", company.id)])
    if "hr.leave" in env:
        leaves = env["hr.leave"].with_context(active_test=False).search([("employee_id", "in", emps.ids)])
        leaves.sudo().write({"state": "confirm"}) if leaves else None
        leaves.sudo().unlink()
        env["hr.leave.allocation"].with_context(active_test=False).search(
            [("employee_id", "in", emps.ids)]).sudo().write({"state": "confirm"})
        env["hr.leave.allocation"].with_context(active_test=False).search(
            [("employee_id", "in", emps.ids)]).sudo().unlink()
    emps.write({"parent_id": False, "coach_id": False})
    env["hr.department"].search([("manager_id", "in", emps.ids)]).write({"manager_id": False})
    n = len(emps)
    emps.unlink()
    env.cr.commit()
    print("%d employés TEST supprimés (avec leurs congés et allocations)." % n)
    raise SystemExit

# ------------------------------------------------------------------ création
# (nom, poste, département, responsable = nom d'un employé de la liste ou None)
PERSONNES = [
    ("Ousmane KABORÉ", "Directeur général", "Direction générale", None),
    ("Aïcha OUÉDRAOGO", "Assistante de direction", "Direction générale", "Ousmane KABORÉ"),
    ("Mariam SAWADOGO", "Directrice administrative et financière", "Administration et finances", "Ousmane KABORÉ"),
    ("Fatimata COMPAORÉ", "Comptable", "Administration et finances", "Mariam SAWADOGO"),
    ("Rasmata ZOUNGRANA", "Caissière", "Administration et finances", "Mariam SAWADOGO"),
    ("Salif TRAORÉ", "Responsable des ressources humaines", "Ressources humaines", "Ousmane KABORÉ"),
    ("Issouf ILBOUDO", "Logisticien", "Logistique et maintenance", "Ousmane KABORÉ"),
    ("Boukary NIKIÉMA", "Magasinier", "Logistique et maintenance", "Issouf ILBOUDO"),
    ("Adama SANOU", "Mécanicien", "Logistique et maintenance", "Issouf ILBOUDO"),
    ("Moussa BARRY", "Mécanicien", "Logistique et maintenance", "Issouf ILBOUDO"),
    ("Hamidou DIALLO", "Électricien auto", "Logistique et maintenance", "Issouf ILBOUDO"),
    ("Yacouba SOMÉ", "Soudeur", "Logistique et maintenance", "Issouf ILBOUDO"),
    ("Abdoulaye OUATTARA", "Chef de site", "Exploitation", "Ousmane KABORÉ"),
    ("Karim BONKOUNGOU", "Chef de site", "Exploitation", "Ousmane KABORÉ"),
    ("Daouda TIENDRÉBÉOGO", "Opérateur d'engin", "Exploitation", "Abdoulaye OUATTARA"),
    ("Seydou KONATÉ", "Opérateur d'engin", "Exploitation", "Abdoulaye OUATTARA"),
    ("Lassané ROUAMBA", "Opérateur d'engin", "Exploitation", "Abdoulaye OUATTARA"),
    ("Inoussa YAMÉOGO", "Opérateur d'engin", "Exploitation", "Abdoulaye OUATTARA"),
    ("Souleymane BAMOGO", "Opérateur d'engin", "Exploitation", "Karim BONKOUNGOU"),
    ("Brahima COULIBALY", "Opérateur d'engin", "Exploitation", "Karim BONKOUNGOU"),
    ("Mahamadi KIEMDE", "Opérateur d'engin", "Exploitation", "Karim BONKOUNGOU"),
    ("Noufou TAPSOBA", "Chauffeur poids lourd", "Exploitation", "Abdoulaye OUATTARA"),
    ("Arouna GUIRO", "Chauffeur poids lourd", "Exploitation", "Abdoulaye OUATTARA"),
    ("Harouna DERRA", "Chauffeur poids lourd", "Exploitation", "Abdoulaye OUATTARA"),
    ("Idrissa ZONGO", "Chauffeur poids lourd", "Exploitation", "Karim BONKOUNGOU"),
    ("Amidou SIMPORÉ", "Chauffeur poids lourd", "Exploitation", "Karim BONKOUNGOU"),
    ("Tiga KAFANDO", "Flagman / Spotter", "Exploitation", "Abdoulaye OUATTARA"),
    ("Saïdou PODA", "Flagman / Spotter", "Exploitation", "Karim BONKOUNGOU"),
    ("Paul KAM", "Gardien", "Exploitation", "Abdoulaye OUATTARA"),
    ("Jean-Baptiste SOME", "Gardien", "Exploitation", "Karim BONKOUNGOU"),
]


def email(nom):
    import unicodedata
    s = unicodedata.normalize("NFKD", nom).encode("ascii", "ignore").decode().lower()
    prenom, _, famille = s.partition(" ")
    return "%s.%s@test.epasio.bf" % (prenom.replace("-", ""), famille.replace(" ", ""))


Dep, Job = env["hr.department"], env["hr.job"]
print("1. Employés")
emps = {}
crees = 0
for nom, poste, dep_nom, _ in PERSONNES:
    dep = Dep.search([("name", "=", dep_nom), ("company_id", "=", company.id)], limit=1)
    job = Job.search([("name", "=", poste), ("company_id", "=", company.id)], limit=1)
    e = Emp.search([("name", "=", nom), ("company_id", "=", company.id)], limit=1)
    vals = {"name": nom, "company_id": company.id, "department_id": dep.id or False,
            "job_id": job.id or False, "job_title": poste, "work_email": email(nom),
            "category_ids": [(4, tag.id)]}
    if e:
        e.write(vals)
    else:
        e = Emp.create(vals)
        crees += 1
    emps[nom] = e
for nom, _, dep_nom, chef in PERSONNES:
    if chef:
        emps[nom].write({"parent_id": emps[chef].id, "coach_id": emps[chef].id})
# responsables de département
for nom, poste, dep_nom, chef in PERSONNES:
    dep = emps[nom].department_id
    if dep and (chef is None or emps[chef].department_id != dep) and not dep.manager_id:
        dep.manager_id = emps[nom]
print("   %d employés (%d nouveaux), responsables et départements reliés" % (len(emps), crees))

# ------------------------------------------------------------------ congés
if "hr.leave.allocation" in env:
    print("2. Congés")
    Type = env["hr.leave.type"]
    cp = Type.search([("name", "=", "Congés payés"), ("company_id", "in", [company.id, False])], limit=1)
    maladie = Type.search([("name", "=like", "Maladie%"), ("company_id", "in", [company.id, False])], limit=1)
    Alloc = env["hr.leave.allocation"].sudo()
    n_alloc = 0
    if cp:
        for e in emps.values():
            if Alloc.search_count([("employee_id", "=", e.id), ("holiday_status_id", "=", cp.id)]):
                continue
            a = Alloc.create({"name": "Congés payés 2026", "employee_id": e.id, "holiday_status_id": cp.id,
                              "allocation_type": "regular", "number_of_days": 30,
                              "date_from": date(2026, 1, 1)})
            for meth in ("action_approve", "action_validate"):
                if hasattr(a, meth) and a.state not in ("validate",):
                    try:
                        getattr(a, meth)()
                    except Exception:
                        pass
            n_alloc += 1
    print("   %d allocations de 30 jours de congés payés pour 2026" % n_alloc)

    Leave = env["hr.leave"].sudo()
    DEMANDES = [  # (nom, type, du, au, valider)
        ("Seydou KONATÉ", cp, date(2026, 12, 14), date(2026, 12, 18), True),
        ("Noufou TAPSOBA", cp, date(2026, 12, 21), date(2026, 12, 31), False),
        ("Adama SANOU", maladie, date(2026, 12, 2), date(2026, 12, 4), True),
        ("Fatimata COMPAORÉ", cp, date(2026, 12, 28), date(2027, 1, 8), False),
        ("Tiga KAFANDO", cp, date(2026, 12, 9), date(2026, 12, 11), False),
        ("Boukary NIKIÉMA", maladie, date(2026, 11, 23), date(2026, 11, 24), True),
    ]
    n_ok = n_err = 0
    for nom, typ, du, au, valider in DEMANDES:
        e = emps[nom]
        if not typ or Leave.search_count([("employee_id", "=", e.id), ("request_date_from", "=", du)]):
            continue
        try:
            with env.cr.savepoint():
                l = Leave.create({"employee_id": e.id, "holiday_status_id": typ.id,
                                  "request_date_from": du, "request_date_to": au,
                                  "name": "Demande de test"})
                if valider:
                    for meth in ("action_approve", "action_validate"):
                        if l.state not in ("validate",) and hasattr(l, meth):
                            try:
                                getattr(l, meth)()
                            except Exception:
                                pass
                n_ok += 1
        except Exception as ex:
            n_err += 1
            print("   ! %s : %s" % (nom, str(ex).splitlines()[0][:100]))
    print("   %d demandes de congé (%d validées, les autres à approuver)%s"
          % (n_ok, sum(1 for d in DEMANDES if d[4]), (", %d refusées par Odoo" % n_err) if n_err else ""))

env.cr.commit()
print()
print("Voir : Employés (organigramme : Employés > Départements) ; Congés > Management > Congés.")
print("Pour tout retirer : MODE = \"supprimer\" en haut du script, puis relancer.")
