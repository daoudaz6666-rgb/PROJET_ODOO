# -*- coding: utf-8 -*-
"""
12 - Tâches récurrentes du mois dans les 4 projets (Wona, Bagassi, Manga, Houndé).

Chaque projet reçoit les étapes « À faire », « En cours », « Fait » et ces tâches, qui se recréent
toutes seules dès qu'elles passent à « Fait » :

  Vérifier les relevés journaliers            chaque semaine      (chef de site)
  Contrôler les heures des sous-traitants     chaque mois, le 25  (DAF)
  Établir la facture de la mine               chaque mois, le 26  (comptable)
  Saisir les retenues des sous-traitants      chaque mois, le 26  (DAF)
  Suivre les documents à échéance             chaque mois, le 1er (logisticien)

Les tâches sont créées sans responsable : assignez-les dans Odoo (colonne Assignés),
ou mettez les identifiants des utilisateurs dans RESPONSABLES ci-dessous avant de lancer.

    odoo-bin shell < 12_taches_projets.py
"""
from datetime import date, timedelta

# Identifiant (e-mail de connexion) de l'utilisateur Odoo pour chaque rôle ; vide = sans responsable
RESPONSABLES = {"chef de site": "", "DAF": "", "comptable": "", "logisticien": ""}

company = env["res.company"].search([("name", "=", "EPASIO")], limit=1) or env.company
env = env(context=dict(env.context, allowed_company_ids=company.ids, tracking_disable=True,
                       mail_create_nolog=True))
print("Société utilisée :", company.name)
if "project.project" not in env:
    raise SystemExit("Installez d'abord l'application Projet.")

aujourdhui = date.today()


def prochain_jour_du_mois(jour):
    d = aujourdhui.replace(day=jour) if jour <= 28 else aujourdhui
    if d < aujourdhui:
        mois = aujourdhui.month % 12 + 1
        annee = aujourdhui.year + (1 if aujourdhui.month == 12 else 0)
        d = date(annee, mois, jour)
    return d


def prochain_lundi():
    return aujourdhui + timedelta(days=(7 - aujourdhui.weekday()) % 7 or 7)


TACHES = [
    ("Vérifier les relevés journaliers", "chef de site", "week", prochain_lundi(),
     "Contrôler que chaque engin du site a son relevé de chaque jour (heures, carburant, état). "
     "Maintenance > Relevés > Synthèse des relevés, filtré sur le site."),
    ("Contrôler les heures des sous-traitants", "DAF", "month", prochain_jour_du_mois(25),
     "Comparer, pour chaque sous-traitant, les heures reçues (relevés) de sa commande d'achat "
     "avec sa facture. Achats > Commandes, colonne Reçu."),
    ("Établir la facture de la mine", "comptable", "month", prochain_jour_du_mois(26),
     "Période du 26 au 25. Ventes > À facturer > Commandes à facturer, puis Créer une facture ; "
     "vérifier les heures par engin avant de confirmer."),
    ("Saisir les retenues des sous-traitants", "DAF", "month", prochain_jour_du_mois(26),
     "Carburant, repas des opérateurs, pièces avancés par EPASIO : un avoir fournisseur par "
     "sous-traitant avec les articles Retenue. Facturation > Fournisseurs > Remboursements."),
    ("Suivre les documents à échéance", "logisticien", "month", prochain_jour_du_mois(1),
     "Assurances, visites techniques, permis : renouveler ceux qui expirent dans le mois. "
     "Maintenance > Relevés > Documents à échéance, filtre « Expire bientôt »."),
]

# Tâches récurrentes et étapes activées dans les réglages de Projet
reglages = {}
for champ, groupe in [("group_project_recurring_tasks", "project.group_project_recurring_tasks"),
                      ("group_project_stages", "project.group_project_stages")]:
    g = env.ref(groupe, raise_if_not_found=False)
    if g and g not in env.ref("base.group_user").implied_ids and champ in env["res.config.settings"]._fields:
        reglages[champ] = True
if reglages:
    env["res.config.settings"].create(reglages).execute()
    print("Réglages activés :", ", ".join(reglages))

projets = env["project.project"].search([("name", "in", ["Projet Wona", "Projet Bagassi", "Projet Manga", "Projet Houndé"])])
if not projets:
    raise SystemExit("Projets introuvables : lancez d'abord 03_projets.py.")
projets.write({"allow_recurring_tasks": True})

# Étapes communes aux 4 projets
Stage = env["project.task.type"]
etapes = Stage
for seq, (nom, plie) in enumerate([("À faire", False), ("En cours", False), ("Fait", True)], start=1):
    etape = Stage.search([("name", "=", nom), ("project_ids", "in", projets.ids)], limit=1)
    if not etape:
        etape = Stage.create({"name": nom, "sequence": seq, "fold": plie})
    etape.project_ids = [(4, p.id) for p in projets]
    etapes |= etape

Users = env["res.users"]
crees = 0
for projet in projets:
    for nom, role, unite, echeance, description in TACHES:
        if env["project.task"].search_count([("project_id", "=", projet.id), ("name", "=", nom)]):
            continue
        vals = {
            "name": nom, "project_id": projet.id, "stage_id": etapes[0].id,
            "date_deadline": echeance, "description": "<p>%s</p><p>Responsable : %s.</p>" % (description, role),
            "recurring_task": True, "repeat_interval": 1, "repeat_unit": unite, "repeat_type": "forever",
            "user_ids": [(6, 0, [])],
        }
        login = RESPONSABLES.get(role)
        if login:
            u = Users.search([("login", "=", login)], limit=1)
            if u:
                vals["user_ids"] = [(6, 0, u.ids)]
            else:
                print("  ! utilisateur « %s » introuvable (%s)" % (login, role))
        env["project.task"].create(vals)
        crees += 1
    print("  %-16s %d tâches" % (projet.name, env["project.task"].search_count([("project_id", "=", projet.id)])))

env.cr.commit()
print("\nTâches des projets enregistrées (%d créée(s))." % crees)
