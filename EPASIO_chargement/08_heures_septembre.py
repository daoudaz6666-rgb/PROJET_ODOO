# -*- coding: utf-8 -*-
"""
08 - Heures de travail de septembre 2026 (source : Rapport Financier de Septembre.xlsx).

1. Factures SEMAFO de septembre (75 à 84/09/2026) : la ligne unique « montant global » est remplacée
   par le détail engin par engin : heures (ou jours) × prix unitaire. Les totaux HT ne changent pas.
   Seules les factures encore en brouillon sont modifiées.
2. Sous-traitants : une commande d'achat par propriétaire de camion (TT19 à TT29), en heures,
   avec les heures relevées en interne (feuille « Camions ») comme quantité reçue.
   La facture du sous-traitant se contrôle ensuite sur ces heures.
   Le tarif horaire de chaque sous-traitant n'est pas dans les fichiers : renseignez-le dans TARIFS
   ci-dessous (FCFA par heure) ou directement dans la commande.

À lancer dans le SHELL Odoo.sh, depuis le dossier EPASIO_chargement :
    odoo-bin shell < 08_heures_septembre.py

Active aussi le réglage « Unités de mesure », sans lequel la colonne « Unité » (Heures, Jours)
n'apparaît ni sur les commandes ni sur les factures.
"""
import json
from datetime import datetime
from odoo import Command

# Tarif horaire HT de chaque sous-traitant (à compléter avec la DAF ; 0 = à saisir plus tard)
TARIFS = {
    "RAMDE": 0, "Sourougou Salifou": 0, "Lalalé et Frère": 0, "Hassan Nitiema": 0,
    "Dailiz Transport": 0, "Boulangerie Matene Yedan": 0, "Sahel Innova Plus": 0,
}

company = env["res.company"].search([("name", "=", "EPASIO")], limit=1) or env.company
env = env(context=dict(env.context, allowed_company_ids=company.ids, tracking_disable=True))
print("Société utilisée :", company.name)

# Afficher l'unité (Heures, Jours) sur les commandes et les factures : réglage « Unités de mesure »
if env.ref("uom.group_uom") not in env.ref("base.group_user").implied_ids:
    env["res.config.settings"].create({"group_uom": True}).execute()
    print("Réglage activé : Unités de mesure (la colonne « Unité » apparaît : Heures, Jours)")


def fcfa(x):
    return "{:,.0f}".format(x).replace(",", " ")


def hrs(x):
    return ("%.2f" % x).rstrip("0").rstrip(".").replace(".", ",")


DONNEES = json.loads(r'''{"factures": {"75/09/2026": [["Location Camion benne", "Camion benne – UG DANGOUNA", 10, 33000], ["Location Camion benne", "Camion benne – UG DANGOUNA", 10, 33000], ["Location Camion benne", "Camion benne – UG DANGOUNA", 1, 33000], ["Location Camion benne", "Camion benne – UG DANGOUNA", 6, 33000], ["Location Camion benne", "Camion benne – UG DANGOUNA", 6, 33000], ["Location Camion benne", "Camion benne – UG DANGOUNA", 4, 33000], ["Location Camion benne", "Camion benne – UG DANGOUNA", 23.75, 33000], ["Location Camion benne", "Camion benne – UG DANGOUNA", 33.75, 33000], ["Location Camion benne", "Camion benne – UG DANGOUNA", 9.75, 33000], ["Location Camion benne", "Camion benne – UG DANGOUNA", 7.75, 33000], ["Location Camion benne", "Camion benne – UG DANGOUNA", 10, 33000], ["Location Camion benne", "Camion benne – UG DANGOUNA", 17.75, 33000], ["Location Camion benne", "Camion benne – WONA UG", 140.5, 33000], ["Location Camion benne", "Camion benne – WONA UG", 201.95, 33000], ["Location Camion benne", "Camion benne – WONA UG", 104.25, 33000], ["Location Camion benne", "Camion benne – WONA UG", 136.5, 33000], ["Location Camion benne", "Camion benne – WONA UG", 167.75, 33000], ["Location Camion benne", "Camion benne – WONA UG", 141.8, 33000], ["Location Camion benne", "Camion benne – WONA UG", 148.45, 33000], ["Location Camion benne", "Camion benne – WONA UG", 180.2, 33000], ["Location Camion benne", "Camion benne – WONA UG", 228.65, 33000], ["Location Camion benne", "Camion benne – WONA UG", 291.35, 33000], ["Location Camion benne", "Camion benne – WONA UG", 396.15, 33000], ["Location Camion benne", "Camion benne – WONA UG", 214.9, 33000], ["Location Camion benne", "Camion benne – WONA UG", 62.6, 33000], ["Location Camion benne", "Camion benne – WONA UG", 338.9, 33000], ["Location Camion benne", "Camion benne – WONA UG", 148.8, 33000], ["Location Camion benne", "Camion benne – WONA UG", 142.15, 33000]], "76/09/2026": [[null, "EXCAVATOR CAT 05 EP – UG DANGOUNA", 2, 110000], [null, "EXCAVATOR CAT 06 EP – UG DANGOUNA", 89, 110000], [null, "EXCAVATOR CAT 01 EP – UG DANGOUNA", 130, 110000], [null, "EXCAVATOR CAT 03 RB – UG DANGOUNA", 8, 100000], [null, "GRADER GR CAT 04 EP – UG DANGOUNA", 5, 69850], [null, "WHELL LOADER 05 EP – UG DANGOUNA", 59, 99500], [null, "EXCAVATOR CAT 05 EP – WONA UG", 15, 110000], [null, "EXCAVATOR CAT 06 EP – WONA UG", 30, 110000], [null, "EXCAVATOR CAT 01 EP – WONA UG", 139, 110000], [null, "EXCAVATOR CAT 03 RB – WONA UG", 141, 100000], [null, "GRADER GR CAT 04 EP – WONA UG", 97, 69850], [null, "WHELL LOADER 04 EP – WONA UG", 155, 99500], [null, "WHELL LOADER 05 EP – WONA UG", 315, 99500], [null, "WHELL LOADER 02 EP – WONA UG", 52, 99500], [null, "WHELL LOADER 03 EP – WONA UG", 62, 99500], [null, "DOZER 07 EP – WONA UG", 31, 110000], [null, "GRADER GR CAT 04 EP – WONA UG", 7, 69850]], "77/09/2026": [["Location Dumper articulé (ADT)", "Dumper articulé (ADT) – UG DANGOUNA", 80, 111750], ["Location Dumper articulé (ADT)", "Dumper articulé (ADT) – UG DANGOUNA", 252.9, 126000], ["Location Dumper articulé (ADT)", "Dumper articulé (ADT) – UG DANGOUNA", 134, 120000], ["Location Dumper articulé (ADT)", "Dumper articulé (ADT) – UG DANGOUNA", 274.5, 120000], ["Location Dumper articulé (ADT)", "Dumper articulé (ADT) – UG DANGOUNA", 148, 111750], ["Location Dumper articulé (ADT)", "Dumper articulé (ADT) – WONA UG", 82, 111750], ["Location Dumper articulé (ADT)", "Dumper articulé (ADT) – WONA UG", 148.5, 126000], ["Location Dumper articulé (ADT)", "Dumper articulé (ADT) – WONA UG", 85, 120000], ["Location Dumper articulé (ADT)", "Dumper articulé (ADT) – WONA UG", 225, 120000], ["Location Dumper articulé (ADT)", "Dumper articulé (ADT) – WONA UG", 155, 111750]], "82/09/2026": [["Location Tour d'éclairage", "LIGHT POWER 01 (jours)", 31, 200000], ["Location Tour d'éclairage", "LIGHT POWER 02 (jours)", 31, 200000]], "83/09/2026": [[null, "BULL D8R - CAT -02 EPASIO – Rock Buttress", 55, 103200], [null, "BULL D8R - CAT -04 – Rock Buttress", 71, 103200], [null, "BULL D8R - CAT -05 – Rock Buttress", 58, 103200], [null, "BULL D8R - CAT -06 – Rock Buttress", 55, 103200], [null, "BULL D8R - CAT -07 – Rock Buttress", 7, 103200], [null, "PELLE PC 345 - CAT – Rock Buttress", 49, 100300], [null, "PELLE PC 349 - CAT – Rock Buttress", 144, 150300], [null, "CITERNE A EAU – Rock Buttress", 102.5, 23750], [null, "CITERNE A EAU – Rock Buttress", 97.5, 23750], [null, "CITERNE A GASOIL – Rock Buttress", 86, 40500], [null, "CAMION  - SINOTRUCK – Rock Buttress", 100.3, 23750], [null, "CAMION  - SINOTRUCK – Rock Buttress", 139.7, 23750], [null, "CAMION  - SINOTRUCK – Rock Buttress", 160.3, 23750], [null, "CAMION  - SINOTRUCK – Rock Buttress", 130.8, 23750], [null, "CAMION  - SINOTRUCK – Rock Buttress", 141.2, 23750], [null, "CAMION  - SINOTRUCK – Rock Buttress", 144.7, 23750], [null, "CAMION  - SINOTRUCK – Rock Buttress", 137.2, 23750], [null, "CAMION  - SINOTRUCK – Rock Buttress", 110.7, 23750], [null, "CAMION  - SINOTRUCK – Rock Buttress", 85.7, 23750], [null, "CAMION  - SINOTRUCK – Rock Buttress", 97.7, 23750], [null, "CAMION  - SINOTRUCK – Rock Buttress", 9, 23750], [null, "CAMION  - SINOTRUCK – Rock Buttress", 84, 23750], [null, "CAMION  - SINOTRUCK – Rock Buttress", 35, 23750], [null, "CAMION  - SINOTRUCK – Rock Buttress", 59.6, 23750], [null, "CAMION  - SINOTRUCK – Rock Buttress", 103.5, 23750], [null, "CAMION  - SINOTRUCK – Rock Buttress", 143.1, 23750], [null, "CAMION  - SINOTRUCK – Rock Buttress", 101.5, 23750], [null, "CAMION  - SINOTRUCK – Rock Buttress", 122, 23750], [null, "CAMION  - SINOTRUCK – Rock Buttress", 43, 23750], [null, "CAMION  - SINOTRUCK – Rock Buttress", 134, 23750], [null, "CAMION  - SINOTRUCK – Rock Buttress", 166.5, 23750], [null, "CAMION  - SINOTRUCK – Rock Buttress", 50, 23750], [null, "CAMION  - SINOTRUCK – Rock Buttress", 60, 23750], [null, "CAMION  - SINOTRUCK – Rock Buttress", 28.5, 23750], [null, "CAMION  - SINOTRUCK – Rock Buttress", 153, 23750], [null, "CAMION  - SINOTRUCK – Rock Buttress", 124, 23750], [null, "CAMION  - SINOTRUCK – Rock Buttress", 161, 23750], [null, "CAMION  - SINOTRUCK – Rock Buttress", 46, 23750], [null, "CAMION  - SINOTRUCK – Rock Buttress", 46, 23750], [null, "FLAGMAN/SPOTTER – Rock Buttress", 3, 170000]], "84/09/2026": [[null, "BULL D8R - CAT -01 – TSF", 80, 103200], [null, "BULL D8R - CAT -02 – TSF", 48, 103200], [null, "BULL D8R - CAT -04 – TSF", 27, 103200], [null, "BULL D8R - CAT -05 – TSF", 146, 103200], [null, "BULL D8R - CAT -06 – TSF", 104, 103200], [null, "BULL D8R - CAT -07 – TSF", 74, 103200], [null, "PELLE PC 349- CAT – TSF", 64, 150300], [null, "PELLE PC 349 - CAT – TSF", 239, 150300], [null, "CHARGEUSE 966-CAT – TSF", 9, 59000], [null, "NEVELLEUSE 140 H – TSF", 63, 71950], [null, "NEVELLEUSE 140 H – TSF", 3, 71950], [null, "CITERNE A EAU – TSF", 59, 22750], [null, "CITERNE A GASOIL – TSF", 38, 40500], [null, "COMPACTEUR(SMOOTH) – TSF", 74, 52500], [null, "COMPACTEUR(SHEEP FOOT) – TSF", 49, 52500], [null, "COMPACTEUR(SHEEP FOOT) – TSF", 41, 52500], [null, "CAMION  - SINOTRUCK – TSF", 69, 22750], [null, "CAMION  - SINOTRUCK – TSF", 46.5, 22750], [null, "CAMION  - SINOTRUCK – TSF", 110, 22750], [null, "CAMION  - SINOTRUCK – TSF", 99.5, 22750], [null, "CAMION  - SINOTRUCK – TSF", 62, 22750], [null, "CAMION  - SINOTRUCK – TSF", 48, 22750], [null, "CAMION  - SINOTRUCK – TSF", 87.5, 22750], [null, "CAMION  - SINOTRUCK – TSF", 45.5, 22750], [null, "CAMION  - SINOTRUCK – TSF", 40.5, 22750], [null, "CAMION  - SINOTRUCK – TSF", 64.5, 22750], [null, "CAMION  - SINOTRUCK – TSF", 9, 22750], [null, "CAMION  - SINOTRUCK – TSF", 15, 22750], [null, "CAMION  - SINOTRUCK – TSF", 26.5, 22750], [null, "CAMION  - SINOTRUCK – TSF", 17.5, 22750], [null, "CAMION  - SINOTRUCK – TSF", 63.5, 22750], [null, "CAMION  - SINOTRUCK – TSF", 46, 22750], [null, "CAMION  - SINOTRUCK – TSF", 82, 22750], [null, "CAMION  - SINOTRUCK – TSF", 64.5, 22750], [null, "CAMION  - SINOTRUCK – TSF", 91, 22750], [null, "CAMION  - SINOTRUCK – TSF", 63.5, 22750], [null, "CAMION  - SINOTRUCK – TSF", 60.5, 22750], [null, "CAMION  - SINOTRUCK – TSF", 50.5, 22750], [null, "CAMION  - SINOTRUCK – TSF", 35, 22750], [null, "CAMION  - SINOTRUCK – TSF", 74, 22750], [null, "CAMION  - SINOTRUCK – TSF", 46, 22750], [null, "FLAGMAN/SPOTTER – TSF", 4, 170000]]}, "camions": [["TT01", 100.3, 69, 10, 179.3, "EPASIO"], ["TT02", 139.7, 46.5, 10, 196.2, "EPASIO"], ["TT03", 160.3, 110, 1, 271.3, "EPASIO"], ["TT04", 130.8, 99.5, 6, 236.3, "EPASIO"], ["TT05", 141.2, 62, 6, 209.2, "EPASIO"], ["TT06", 144.7, 48, 4, 196.7, "EPASIO"], ["TT07", 137.2, 87.5, 23.75, 248.45, "EPASIO"], ["TT08", 110.7, 45.5, 33.75, 189.95, "EPASIO"], ["TT09", 85.7, 40.5, 9.75, 135.95, "EPASIO"], ["TT10", 97.7, 64.5, 7.75, 169.95, "EPASIO"], ["TT11", 9, 9, 10, 28, "EPASIO"], ["TT12", 84, 15, 17.75, 116.75, "EPASIO"], ["TT13", 35, 26.5, 140.5, 202, "EPASIO"], ["TT14", 59.6, 17.5, 201.95, 279.04999999999995, "EPASIO"], ["TT15", 103.5, 63.5, 104.25, 271.25, "EPASIO"], ["TT16", 143.1, 46, 136.5, 325.6, "EPASIO"], ["TT17", 101.5, 82, 167.75, 351.25, "EPASIO"], ["TT18", 122, 64.5, 141.8, 328.3, "EPASIO"], ["TT19", 43, 91, 148.45, 282.45, "RAMDE"], ["TT20", 134, 63.5, 180.2, 377.7, "SOURGOU"], ["TT21", 166.5, 60.5, 228.65, 455.65, "SOURGOU"], ["TT22", 50, 50.5, 291.35, 391.85, "Lalalé et frere"], ["TT23", 60, 35, 396.15, 491.15, "Hassan Nitiema"], ["TT24", 28.5, 74, 214.9, 317.4, "DALIZ TRANSPORT"], ["TT25", 153, 46, 62.6, 261.6, "DALIZ TRANSPORT"], ["TT26", 124, 0, 338.9, 462.9, "DALIZ TRANSPORT"], ["TT27", 161, 0, 148.8, 309.8, "Boulangerie Matene Yedan"], ["TT28", 46, 0, 142.15, 188.15, "Boulangerie Matene Yedan"], ["TT29", 46, 0, 0, 46, "Sahel INNOVA"], ["TT30", 0, 0, 0, 0, null]]}''')

Product = env["product.product"]


def article(nom):
    p = Product.search([("name", "=", nom)], limit=1)
    if not p:
        raise SystemExit("Produit « %s » introuvable : lancez d'abord 01 et 05." % nom)
    return p


def article_engin(designation):
    d = designation.upper()
    for motif, nom in [("BULL", "Location Bulldozer"), ("DOZER", "Location Bulldozer"),
                       ("CAMION", "Location Camion benne"), ("CHARGEUSE", "Location Chargeuse sur pneus"),
                       ("LOADER", "Location Chargeuse sur pneus"), ("CITERNE A EAU", "Location Citerne à eau"),
                       ("CITERNE A GASOIL", "Location Citerne à gasoil"), ("COMPACTEUR", "Location Compacteur"),
                       ("EXCAVATOR", "Location Excavatrice"), ("PELLE", "Location Pelle hydraulique"),
                       ("GRADER", "Location Niveleuse (grader)"), ("NEVELLEUSE", "Location Niveleuse (grader)"),
                       ("FLAGMAN", "Flagman / Spotter"), ("LIGHT", "Location Tour d'éclairage")]:
        if motif in d:
            return article(nom)
    raise SystemExit("Pas d'article pour « %s »" % designation)


# ================================================================ 1. factures clients
print("\n1. Factures SEMAFO de septembre : détail des heures par engin")
Move = env["account.move"]
for ancien, lignes in DONNEES["factures"].items():
    facture = Move.search([("invoice_origin", "=", "Facture %s" % ancien), ("company_id", "=", company.id),
                           ("move_type", "=", "out_invoice")], limit=1)
    if not facture:
        print("  ! Facture %s introuvable (lancez d'abord 01)" % ancien)
        continue
    if len(facture.invoice_line_ids) > 1:
        print("  = %s : déjà détaillée (%d lignes)" % (ancien, len(facture.invoice_line_ids)))
        continue
    if facture.state != "draft":
        print("  ! %s : déjà validée, non modifiée" % ancien)
        continue
    ancienne = facture.invoice_line_ids
    total_avant = facture.amount_untaxed
    nouvelles = []
    heures = 0.0
    for nom_article, libelle, qte, pu in lignes:
        prod = article(nom_article) if nom_article else article_engin(libelle)
        nouvelles.append(Command.create({
            "product_id": prod.id, "name": libelle, "quantity": qte, "product_uom_id": prod.uom_id.id,
            "price_unit": pu, "tax_ids": [Command.set(ancienne.tax_ids.ids)],
            "analytic_distribution": ancienne.analytic_distribution,
        }))
        heures += qte
    facture.write({"invoice_line_ids": [Command.delete(ancienne.id)] + nouvelles})
    ecart = round(facture.amount_untaxed - total_avant)
    print("  + %s : %d lignes, %s h/j, HT %s FCFA %s"
          % (ancien, len(lignes), hrs(heures), fcfa(facture.amount_untaxed), "OK" if not ecart else "ÉCART %s" % fcfa(ecart)))

# ================================================================ 2. sous-traitants
print("\n2. Heures des camions des sous-traitants (26/08 au 25/09/2026)")
PROPRIO = {19: "RAMDE", 20: "Sourougou Salifou", 21: "Sourougou Salifou", 22: "Lalalé et Frère",
           23: "Hassan Nitiema", 24: "Dailiz Transport", 25: "Dailiz Transport", 26: "Dailiz Transport",
           27: "Boulangerie Matene Yedan", 28: "Boulangerie Matene Yedan", 29: "Sahel Innova Plus"}
produit_st = article("Location d'engins (sous-traitant)")
site_wona = env["account.analytic.account"].search([("name", "=", "Wona"), ("company_id", "in", [company.id, False])], limit=1)
par_proprio = {}
for code, rb, tsf, mining, total, _ in DONNEES["camions"]:
    num = int(code[2:])
    if num in PROPRIO and total:
        par_proprio.setdefault(PROPRIO[num], []).append((code, rb, tsf, mining, total))

PO = env["purchase.order"]
for proprio, camions in par_proprio.items():
    ref = "Heures septembre 2026"
    partner = env["res.partner"].search([("name", "=", proprio)], limit=1)
    if not partner:
        print("  ! fournisseur %s introuvable" % proprio)
        continue
    if PO.search_count([("partner_id", "=", partner.id), ("partner_ref", "=", ref)]):
        print("  = %s : commande déjà créée" % proprio)
        continue
    tarif = TARIFS.get(proprio, 0)
    po = PO.create({
        "partner_id": partner.id, "partner_ref": ref, "date_order": datetime(2026, 9, 25, 18, 0),
        "origin": "Rapport Financier de Septembre – feuille Camions",
        "order_line": [Command.create({
            "product_id": produit_st.id, "product_uom_id": produit_st.uom_id.id, "product_qty": total,
            "price_unit": tarif,
            "name": "%s – camion benne – 26/08 au 25/09/2026 (Rock Buttress %s h, TSF %s h, Mining %s h)"
                    % (code, hrs(rb), hrs(tsf), hrs(mining)),
            "analytic_distribution": {str(site_wona.id): 100} if site_wona else False,
        }) for code, rb, tsf, mining, total in camions],
    })
    po.button_confirm()
    for line in po.order_line:
        line.qty_received = line.product_qty
    print("  + %s %s : %s – %s h reçues (%s), tarif %s"
          % (po.name, proprio, ", ".join(c[0] for c in camions), hrs(sum(c[4] for c in camions)),
             " + ".join("%s %s h" % (c[0], hrs(c[4])) for c in camions),
             "%s FCFA/h" % fcfa(tarif) if tarif else "à saisir"))

env.cr.commit()
print("\nHeures enregistrées.")
