# -*- coding: utf-8 -*-
"""
Import des projets EPASIO dans Odoo 19 : sites, activités et métiers (comptabilité analytique),
et un projet par site dans l'application Projet si elle est installée.
Sources : Caisse.xlsx (sites), facture N°85/10/2026 et rapport financier (activités), site epasio.com (métiers),
compte rendu de la DAF (trois projets miniers, un quatrième à venir).

À lancer dans le SHELL Odoo.sh :
    cd ~
    odoo-bin shell < importer_projets_epasio.py

Ne crée que ce qui manque (recherche par nom) : peut être relancé sans doublon.
"""
company = env["res.company"].search([("name", "=", "EPASIO")], limit=1) or env.company
env = env(context=dict(env.context, allowed_company_ids=company.ids, tracking_disable=True))
print("Société utilisée :", company.name)
if "account.analytic.plan" not in env:
    raise SystemExit("Installez d'abord Facturation (ou Comptabilité) : l'analytique en dépend.")
crees = {"plans": 0, "comptes": 0, "projets": 0}

PLANS = {
    "Sites": ["Wona", "Bagassi", "Manga", "Houndé", "Bureau"],
    "Activités": ["UG DANGOUNA", "WONA UG", "SIOU UG", "USINE", "Mining", "Mining ADT", "TSF",
                  "Rock Buttress", "TDRT", "Tour à lumière"],
    "Métiers": ["Transport de minerais", "Location d'engins", "Vente d'engins et commerce général",
                "Sable et gravillons"],
}
compte = {}
for plan_nom, comptes in PLANS.items():
    plan = env["account.analytic.plan"].search([("name", "=", plan_nom)], limit=1)
    if not plan:
        plan = env["account.analytic.plan"].create({"name": plan_nom})
        crees["plans"] += 1
        print("  + Plan analytique %s" % plan_nom)
    for nom in comptes:
        acc = env["account.analytic.account"].search(
            [("name", "=", nom), ("plan_id", "=", plan.id), ("company_id", "in", [company.id, False])], limit=1)
        if not acc:
            acc = env["account.analytic.account"].create({"name": nom, "plan_id": plan.id, "company_id": company.id})
            crees["comptes"] += 1
            print("    %s : %s" % (plan_nom, nom))
        compte[nom] = acc

# Projets miniers (un par site d'exploitation). Bureau n'est pas un projet.
semafo = env["res.partner"].search([("name", "=ilike", "SEMAFO BURKINA FASO SA")], limit=1)
PROJETS = [
    ("Projet Wona", "Wona", semafo,
     "Mine de Wona (SEMAFO). Activités : UG Dangouna, Wona UG, Siou UG, Usine, Mining, Mining ADT, TSF, "
     "Rock Buttress, TDRT, Tour à lumière."),
    ("Projet Bagassi", "Bagassi", None, "Site de Bagassi (caisse de site). Client à renseigner."),
    ("Projet Manga", "Manga", None, "Site de Manga. Client à renseigner."),
    ("Projet Houndé", "Houndé", None, "Site de Houndé. Client à renseigner."),
]
if "project.project" in env:
    for nom, site, client, description in PROJETS:
        if env["project.project"].search_count([("name", "=", nom), ("company_id", "in", [company.id, False])]):
            continue
        vals = {"name": nom, "company_id": company.id, "account_id": compte[site].id,
                "description": "<p>%s</p>" % description}
        if client:
            vals["partner_id"] = client.id
        env["project.project"].create(vals)
        crees["projets"] += 1
        print("  + %s (site %s%s)" % (nom, site, ", client " + client.name if client else ""))
else:
    print("Application Projet non installée : seuls les comptes analytiques sont créés. "
          "Installez Projet puis relancez le script pour créer les projets.")

print("\nCréés : %(plans)d plan(s) analytique(s), %(comptes)d compte(s), %(projets)d projet(s)." % crees)
print("À confirmer avec EPASIO : les clients de Bagassi, Manga et Houndé, et le 4e projet annoncé par la DAF.")
env.cr.commit()
print("Projets enregistrés.")
