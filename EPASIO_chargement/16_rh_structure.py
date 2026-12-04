# -*- coding: utf-8 -*-
"""
16 - Volet RH : la structure d'EPASIO dans Odoo (en attendant l'entretien RH).

Installe Recrutement et Congés (Employés est déjà installé), puis crée :
  - les départements d'EPASIO ;
  - les postes (DG, DAF, comptable, logisticien, opérateur d'engin, chauffeur…) ;
  - les types d'absence : congés payés (2,5 jours par mois travaillé, Code du travail du Burkina),
    maladie, absence autorisée, congé sans solde, avec un plan d'acquisition mensuel ;
  - deux recrutements ouverts : opérateur d'engin et chauffeur poids lourd (à ajuster).
Les employés eux-mêmes, la paie (IUTS, CNSS) et les contrats viendront après l'entretien RH.

À lancer deux fois (la première installe les applications) :
    nohup bash -c "odoo-bin shell < 16_rh_structure.py; odoo-bin shell < 16_rh_structure.py" > ~/rh.log 2>&1 &
"""
company = env["res.company"].search([("name", "=", "EPASIO")], limit=1) or env.company
env = env(context=dict(env.context, allowed_company_ids=company.ids, tracking_disable=True, mail_create_nolog=True))
print("Société utilisée :", company.name)

# ---------------------------------------------------------------- applications
Module = env["ir.module.module"]
a_installer = Module.search([("name", "in", ["hr", "hr_recruitment", "hr_holidays"]), ("state", "!=", "installed")])
if a_installer:
    print("Installation de : %s (quelques minutes)..." % ", ".join(a_installer.mapped("name")))
    a_installer.button_immediate_install()
    env.cr.commit()
    print("Applications installées. RELANCEZ ce script pour créer la structure RH.")
    raise SystemExit

# ---------------------------------------------------------------- départements et postes
STRUCTURE = [
    ("Direction générale", None, ["Directeur général", "Assistante de direction"]),
    ("Administration et finances", "Direction générale", ["Directrice administrative et financière", "Comptable", "Caissière"]),
    ("Ressources humaines", "Direction générale", ["Responsable des ressources humaines"]),
    ("Logistique et maintenance", "Direction générale", ["Logisticien", "Magasinier", "Mécanicien", "Électricien auto", "Soudeur"]),
    ("Exploitation", "Direction générale", ["Chef de site", "Opérateur d'engin", "Chauffeur poids lourd", "Flagman / Spotter", "Gardien"]),
]
Dep = env["hr.department"]
Job = env["hr.job"]
deps = {}
nb_postes = 0
for nom, parent, postes in STRUCTURE:
    d = Dep.search([("name", "=", nom), ("company_id", "=", company.id)], limit=1)
    vals = {"name": nom, "company_id": company.id, "parent_id": deps[parent].id if parent else False}
    if d:
        d.write(vals)
    else:
        d = Dep.create(vals)
    deps[nom] = d
    for poste in postes:
        if not Job.search_count([("name", "=", poste), ("company_id", "=", company.id)]):
            Job.create({"name": poste, "department_id": d.id, "company_id": company.id})
            nb_postes += 1
print("Départements : %s" % ", ".join(deps))
print("Postes créés : %d" % nb_postes)

# ---------------------------------------------------------------- types d'absence
Type = env["hr.leave.type"]
champs = Type._fields
TYPES = [
    ("Congés payés", {"requires_allocation": True, "request_unit": "day", "leave_validation_type": "both"}),
    ("Maladie (avec certificat)", {"requires_allocation": False, "request_unit": "day", "leave_validation_type": "hr"}),
    ("Absence autorisée", {"requires_allocation": False, "request_unit": "half_day", "leave_validation_type": "manager"}),
    ("Congé sans solde", {"requires_allocation": False, "request_unit": "day", "leave_validation_type": "both", "unpaid": True}),
]
types = {}
for nom, vals in TYPES:
    vals = {k: v for k, v in vals.items() if k in champs}
    vals.update({"name": nom, "company_id": company.id})
    t = Type.search([("name", "=", nom), ("company_id", "in", [company.id, False])], limit=1)
    if not t:              # un type déjà utilisé ne se modifie plus : on le garde tel quel
        t = Type.create(vals)
    types[nom] = t
print("Types d'absence : %s" % ", ".join(types))

# Plan d'acquisition : 2,5 jours de congés payés par mois
if "hr.leave.accrual.plan" in env:
    Plan = env["hr.leave.accrual.plan"]
    plan = Plan.search([("name", "=", "Congés payés – 2,5 jours par mois")], limit=1)
    if not plan:
        niveau = {"added_value": 2.5, "frequency": "monthly", "start_count": 0}
        if "added_value_type" in env["hr.leave.accrual.level"]._fields:
            niveau["added_value_type"] = "day"
        vals = {"name": "Congés payés – 2,5 jours par mois", "level_ids": [(0, 0, niveau)]}
        if "company_id" in Plan._fields:
            vals["company_id"] = company.id
        if "time_off_type_id" in Plan._fields:
            vals["time_off_type_id"] = types["Congés payés"].id
        plan = Plan.create(vals)
    print("Plan d'acquisition : %s" % plan.name)

# ---------------------------------------------------------------- recrutements ouverts
if "hr.applicant" in env:
    for poste, nombre in [("Opérateur d'engin", 2), ("Chauffeur poids lourd", 2)]:
        j = Job.search([("name", "=", poste), ("company_id", "=", company.id)], limit=1)
        if j and not j.no_of_recruitment:
            j.no_of_recruitment = nombre
            if "is_published" in j._fields:
                j.is_published = False
    print("Recrutements ouverts : Opérateur d'engin (2), Chauffeur poids lourd (2) – à ajuster")

env.cr.commit()
print("\nStructure RH enregistrée.")
