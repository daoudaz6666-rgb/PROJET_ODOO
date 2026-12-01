# -*- coding: utf-8 -*-
"""
Import des 70 équipements EPASIO dans Odoo 19 (Maintenance > Équipements).
Source : fichiers Excel transmis (facture N°85/10/2026, rapport financier de septembre).

À lancer dans le SHELL Odoo.sh :
    cd ~
    odoo-bin shell < importer_engins_epasio.py

Le script ne crée que ce qui manque (recherche par nom) : il peut être relancé sans doublon.
"""
from odoo import Command

# Société : EPASIO si elle existe, sinon la société par défaut
company = env["res.company"].search([("name", "=", "EPASIO")], limit=1) or env.company
env = env(context=dict(env.context, allowed_company_ids=company.ids, tracking_disable=True))
print("Société utilisée :", company.name)

PROPRIO = {19: "RAMDE", 20: "Sourougou Salifou", 21: "Sourougou Salifou", 22: "Lalalé et Frère",
           23: "Hassan Nitiema", 24: "Dailiz Transport", 25: "Dailiz Transport", 26: "Dailiz Transport",
           27: "Boulangerie Matene Yedan", 28: "Boulangerie Matene Yedan", 29: "Sahel Innova Plus"}

# (name, category_id, model, partner_id, note, source, ajout)
E = []
E += [("DT-02-EP", "Dumper articulé (ADT)", "CAT 745C", "", "Autres noms : DT02-EPASIO", "Facture N°85 ; Sheet4", False)]
for code, mod, alias in [("DT-03-EP", "Volvo A40F", "DT03-EPASIO"), ("DT-04-EP", "Volvo A40F", "DT04-EPASIO"),
                         ("DT-05-EP", "Volvo A30F", "DT05-EPASIO"), ("DT-06-EP", "CAT 745C", ""),
                         ("DT-07-EP", "CAT 745C", "")]:
    E.append((code, "Dumper articulé (ADT)", mod, "",
              ("Autres noms : %s. " % alias if alias else "") + "Modèle déduit du tarif : à confirmer",
              "Facture N°85 ; Sheet4", False))
for code, alias in [("EX-01-EP", "EXCAVATOR CAT 01 EP"), ("EX-03-RB-EP", "EXCAVATOR CAT 03 RB"),
                    ("EX-05-EP", "EXCAVATOR CAT 05 EP"), ("EX-06-EP", "EXCAVATOR CAT 06 EP")]:
    E.append((code, "Excavatrice", "CAT", "", "Autres noms : " + alias, "Facture N°85 ; Détails par équipement", False))
for n in (2, 3, 4, 5, 6):
    E.append(("WL-%02d-EP" % n, "Chargeuse", "", "", "Autres noms : WHELL LOADER %02d EP. Marque à compléter" % n,
              "Facture N°85 ; Détails par équipement", False))
E.append(("CHARGEUSE 966 CAT", "Chargeuse", "CAT 966", "", "Correspond peut-être à LD01-EPASIO (à confirmer)", "Sheet4", False))
E.append(("GR-04-EP", "Niveleuse", "CAT (grader)", "", "Autres noms : GRADER GR CAT 04 EP, GR04-EPASIO", "Facture N°85 ; Sheet4", False))
E.append(("NIVELEUSE 140 H", "Niveleuse", "CAT 140H", "", "Autres noms : NEVELLEUSE 140 H", "Sheet4", False))
for n in range(1, 8):
    E.append(("BULL D8R CAT %02d" % n, "Bulldozer", "CAT D8R", "", "", "Sheet4 ; Détails par équipement", False))
E.append(("DZ-07-EP", "Bulldozer", "", "", "Autres noms : DOZER 07 EP ; DZ06-EPASIO ? (à confirmer)", "Détails par équipement", False))
E.append(("BULL KOMATSU 155A-05", "Bulldozer", "Komatsu D155A", "",
          "À confirmer : même engin que BULL D8R CAT 05 ? Si oui, ne pas l'importer", "Sheet4", True))
E.append(("PELLE PC 345", "Pelle hydraulique", "PC 345", "", "Indiqué « CAT » dans le fichier (PC = référence Komatsu) ; P02-EPASIO ?", "Sheet4", False))
E.append(("PELLE PC 349", "Pelle hydraulique", "PC 349", "", "Indiqué « CAT » dans le fichier (PC = référence Komatsu) ; P03-EPASIO ?", "Sheet4", False))
for n in (1, 2, 3):
    E.append(("COMPACTEUR SMOOTH %02d" % n, "Compacteur", "Rouleau lisse", "", "", "Sheet4", True))
for n in (1, 2):
    E.append(("COMPACTEUR SHEEP FOOT %02d" % n, "Compacteur", "Pieds de mouton", "", "", "Sheet4", True))
for n in (1, 2, 3):
    E.append(("CITERNE A EAU %02d" % n, "Citerne", "Citerne à eau", "", "", "Sheet4", True))
E.append(("CITERNE A GASOIL 01", "Citerne", "Citerne à gasoil", "", "1 ou 2 citernes à gasoil ? à confirmer", "Sheet4", True))
E.append(("LP-01", "Tour d'éclairage", "", "", "Autres noms : LIGHT POWER 01", "Rapport financier (Tour à lumière)", False))
E.append(("LP-02", "Tour d'éclairage", "", "", "Autres noms : LIGHT POWER 02, LP02-EPASIO", "Rapport financier (Tour à lumière)", False))
for n in range(1, 31):
    note = "Autres noms : TIPPER TRUCK %02d EP" % n
    if n == 30:
        note += ". Propriétaire non indiqué dans le fichier : à confirmer"
    E.append(("TT%02d" % n, "Camion benne", "Sinotruck", PROPRIO.get(n, ""), note, "Rapport financier, feuille Camions", False))

CATS = ["Dumper articulé (ADT)", "Excavatrice", "Chargeuse", "Niveleuse", "Bulldozer", "Pelle hydraulique",
        "Compacteur", "Citerne", "Tour d'éclairage", "Camion benne"]

crees = {"categories": 0, "proprietaires": 0, "engins": 0}

categorie = {}
for nom in CATS:
    cat = env["maintenance.equipment.category"].search(
        [("name", "=", nom), ("company_id", "in", [company.id, False])], limit=1)
    if not cat:
        cat = env["maintenance.equipment.category"].create({"name": nom, "company_id": company.id})
        crees["categories"] += 1
    categorie[nom] = cat

proprietaire = {}
for nom in sorted(set(PROPRIO.values())):
    p = env["res.partner"].search([("name", "=ilike", nom)], limit=1)
    if not p:
        vals = {"name": nom, "is_company": True, "country_id": env.ref("base.bf").id}
        if "supplier_rank" in env["res.partner"]._fields:   # présent si Facturation est installée
            vals["supplier_rank"] = 1
        p = env["res.partner"].create(vals)
        crees["proprietaires"] += 1
    proprietaire[nom] = p

for nom, cat, modele, proprio, note, source, _nouveau in E:
    if env["maintenance.equipment"].search_count([("name", "=", nom), ("company_id", "in", [company.id, False])]):
        continue
    vals = {"name": nom, "category_id": categorie[cat].id, "model": modele or False, "company_id": company.id,
            "note": "<p>%s</p><p><i>Source : %s</i></p>" % (note, source) if note else "<p><i>Source : %s</i></p>" % source}
    if proprio:
        vals["partner_id"] = proprietaire[proprio].id
    env["maintenance.equipment"].create(vals)
    crees["engins"] += 1
    print("  + %s (%s%s)" % (nom, cat, ", propriétaire : " + proprio if proprio else ""))

E_ = env["maintenance.equipment"].search([("company_id", "=", company.id)])
print("\nCréés : %(categories)d catégorie(s), %(proprietaires)d propriétaire(s), %(engins)d engin(s)." % crees)
print("Total des engins de la société %s : %d, dont %d de sous-traitants."
      % (company.name, len(E_), len(E_.filtered("partner_id"))))
env.cr.commit()
print("Engins enregistrés.")
