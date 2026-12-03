# -*- coding: utf-8 -*-
"""
Jeu de données de TEST EPASIO : un mois d'activité simulé (26/10 → 25/11/2026), pour vérifier
chaque fonction avant la mise en production. Tout est marqué « TEST ».

Prérequis : 01_societe_et_factures.py lancé, module « EPASIO - Compléments » installé.

À lancer dans le SHELL Odoo.sh :
    cd ~
    odoo-bin shell < TEST_1_location_novembre.py

Pour tout supprimer ensuite : mettre MODE = "supprimer" ci-dessous et relancer.
"""
from datetime import date, timedelta

from odoo import Command

MODE = "creer"            # "creer" ou "supprimer"
REF = "TEST"
DEBUT, FIN = date(2026, 10, 26), date(2026, 11, 25)

company = env["res.company"].search([("name", "=", "EPASIO")], limit=1)
if not company:
    raise SystemExit("Société EPASIO introuvable : lancez d'abord 01_societe_et_factures.py.")
if "epasio.releve" not in env:
    raise SystemExit("Installez d'abord le module « EPASIO - Compléments ».")
env = env(context=dict(env.context, allowed_company_ids=company.ids, tracking_disable=True))


def trouver(model, nom, **dom):
    rec = env[model].search([("name", "=", nom)] + [(k, "=", v) for k, v in dom.items()], limit=1)
    if not rec:
        raise SystemExit("%s « %s » introuvable : lancez d'abord 01_societe_et_factures.py." % (model, nom))
    return rec


# ------------------------------------------------------------------------------------------ SUPPRESSION
if MODE == "supprimer":
    env["epasio.releve"].search([("note", "like", REF)]).unlink()
    env["epasio.document"].search([("name", "like", REF)]).unlink()
    moves = env["account.move"].search([("company_id", "=", company.id), "|", ("ref", "like", REF),
                                        ("invoice_origin", "like", REF)])
    for m in moves.filtered(lambda m: m.state == "posted"):
        m.button_draft()
    moves.unlink()
    for so in env["sale.order"].search([("client_order_ref", "like", REF)]):
        so._action_cancel()
        so.unlink()
    for po in env["purchase.order"].search([("partner_ref", "like", REF)]):
        po.button_cancel()
        po.unlink()
    env["maintenance.request"].search([("name", "like", "Révision"), ("company_id", "=", company.id)]).unlink()
    env["hr.employee"].search([("name", "like", "Opérateur TEST")]).unlink()
    for code in ("DT-02-EP", "TT05", "TT19", "LP-01"):
        e = env["maintenance.equipment"].search([("name", "=", code), ("company_id", "=", company.id)], limit=1)
        e.write({"epasio_sale_line_id": False, "epasio_purchase_line_id": False,
                 "epasio_intervalle_revision": 0, "epasio_heures_derniere_revision": 0})
    env.cr.commit()
    raise SystemExit("Données de TEST supprimées.")

if env["sale.order"].search_count([("client_order_ref", "=", "%s-PO-11-2026" % REF)]):
    raise SystemExit("Les données de TEST existent déjà. Pour recommencer : MODE = \"supprimer\", puis relancer.")

semafo = trouver("res.partner", "SEMAFO BURKINA FASO SA")
ramde = trouver("res.partner", "RAMDE")
wona = trouver("account.analytic.account", "Wona", company_id=company.id)
act = {n: trouver("account.analytic.account", n, company_id=company.id) for n in ("UG DANGOUNA", "WONA UG", "Mining")}
art = {n: env["product.product"].search([("name", "=", n)], limit=1) for n in (
    "Location Dumper articulé (ADT)", "Location Camion benne", "Location Tour d'éclairage",
    "Location d'engins (sous-traitant)", "Retenue : repas opérateurs")}
engin = {c: trouver("maintenance.equipment", c, company_id=company.id) for c in ("DT-02-EP", "TT05", "TT19", "LP-01")}


def ana(activite=None):
    ids = [str(wona.id)] + ([str(act[activite].id)] if activite else [])
    return {",".join(ids): 100}


# Le produit de location des sous-traitants doit être en heures (version corrigée du script de données)
heure = env.ref("uom.product_uom_hour")
if art["Location d'engins (sous-traitant)"].uom_id != heure:
    art["Location d'engins (sous-traitant)"].product_tmpl_id.uom_id = heure
    print("Produit « Location d'engins (sous-traitant) » passé en heures.")

print("1. Commande SEMAFO de novembre (PO %s-PO-11-2026)" % REF)
so = env["sale.order"].create({
    "partner_id": semafo.id, "client_order_ref": "%s-PO-11-2026" % REF, "date_order": DEBUT,
    "origin": "%s – Location d'engins 26/10 au 25/11/2026" % REF,
    "order_line": [
        Command.create({"product_id": art["Location Dumper articulé (ADT)"].id, "name": "UG DANGOUNA – DT-02-EP",
                        "product_uom_qty": 240, "price_unit": 126000, "analytic_distribution": ana("UG DANGOUNA")}),
        Command.create({"product_id": art["Location Camion benne"].id, "name": "WONA UG – TT05",
                        "product_uom_qty": 240, "price_unit": 33000, "analytic_distribution": ana("WONA UG")}),
        Command.create({"product_id": art["Location Camion benne"].id, "name": "Mining – TT19 (sous-traitant RAMDE)",
                        "product_uom_qty": 240, "price_unit": 33000, "analytic_distribution": ana("Mining")}),
        Command.create({"product_id": art["Location Tour d'éclairage"].id, "name": "Tour à lumière – LP-01",
                        "product_uom_qty": 31, "price_unit": 200000, "analytic_distribution": ana()}),
    ]})
so.action_confirm()
ligne = {l.name.split(" – ")[1].split(" ")[0]: l for l in so.order_line}
print("   %s confirmée, %d lignes" % (so.name, len(so.order_line)))

print("2. Commande fournisseur RAMDE pour le camion TT19 (tarif de test : 25 000 / h)")
po = env["purchase.order"].create({
    "partner_id": ramde.id, "partner_ref": "%s-RAMDE-11-2026" % REF, "date_order": DEBUT,
    "order_line": [Command.create({"product_id": art["Location d'engins (sous-traitant)"].id,
                                   "name": "Location TT19 – 26/10 au 25/11/2026", "product_qty": 240,
                                   "price_unit": 25000, "analytic_distribution": ana("Mining")})]})
po.button_confirm()
print("   %s confirmée" % po.name)

print("3. Affectation des engins (site, activité, commandes) et maintenance tous les 150 h sur DT-02-EP")
engin["DT-02-EP"].write({"epasio_site_id": wona.id, "epasio_activite_id": act["UG DANGOUNA"].id,
                         "epasio_sale_line_id": ligne["DT-02-EP"].id, "epasio_intervalle_revision": 150})
engin["TT05"].write({"epasio_site_id": wona.id, "epasio_activite_id": act["WONA UG"].id,
                     "epasio_sale_line_id": ligne["TT05"].id})
engin["TT19"].write({"epasio_site_id": wona.id, "epasio_activite_id": act["Mining"].id,
                     "epasio_sale_line_id": ligne["TT19"].id, "epasio_purchase_line_id": po.order_line.id})

print("4. Opérateurs de test")
ops = [env["hr.employee"].create({"name": "Opérateur TEST %d" % i, "company_id": company.id}) for i in (1, 2, 3)]

print("5. Relevés journaliers du 26/10 au 25/11 (heures, carburant, pannes)")
releves, jour, n = [], DEBUT, 0
while jour <= FIN:
    if jour.weekday() != 6:                                   # pas de travail le dimanche
        for i, (code, h, litres) in enumerate((("DT-02-EP", 9.0, 160), ("TT05", 10.0, 98), ("TT19", 9.5, 95))):
            panne = code == "TT05" and jour in (date(2026, 11, 4), date(2026, 11, 5))
            releves.append({
                "date": jour, "equipment_id": engin[code].id, "operateur_id": ops[i].id,
                "heures": 0.0 if panne else h + (n % 3) * 0.5, "carburant": 0.0 if panne else litres + (n % 4) * 5,
                "etat": "panne" if panne else "operationnel",
                "note": "%s%s" % (REF, " – panne de pompe hydraulique" if panne else "")})
        n += 1
    jour += timedelta(days=1)
env["epasio.releve"].create(releves)
print("   %d relevés créés" % len(releves))
for code, l in ligne.items():
    if code != "LP-01":
        print("   %s : quantité livrée = %s h (somme des relevés)" % (code, l.qty_delivered))
ligne["LP-01"].qty_delivered = 31          # tour d'éclairage : à la journée, saisie à la main
print("   TT19 : quantité reçue sur la commande fournisseur = %s h" % po.order_line.qty_received)

print("6. Maintenance préventive (le compteur de DT-02-EP dépasse 150 h)")
env["maintenance.equipment"]._cron_epasio_maintenance_preventive()
req = env["maintenance.request"].search([("equipment_id", "=", engin["DT-02-EP"].id)], order="id desc", limit=1)
print("   Demande créée : %s" % (req.name or "aucune"))

print("7. Documents à échéance (alertes)")
docs = env["epasio.document"].create([
    {"name": "%s – Assurance DT-02-EP" % REF, "type": "assurance", "equipment_id": engin["DT-02-EP"].id,
     "date_expiration": date.today() + timedelta(days=20)},
    {"name": "%s – Visite technique TT05" % REF, "type": "visite_technique", "equipment_id": engin["TT05"].id,
     "date_expiration": date.today() - timedelta(days=3)},
    {"name": "%s – Permis Opérateur TEST 1" % REF, "type": "permis", "employee_id": ops[0].id,
     "date_expiration": date.today() + timedelta(days=200)},
])
env["epasio.document"]._cron_alerte_expiration()
print("   %d documents, dont %d avec une activité d'alerte" % (len(docs), len(docs.filtered("activity_ids"))))

print("8. Retenues du mois pour RAMDE (repas de l'opérateur de TT19 : 26 jours × 2 000)")
avoir = env["account.move"].create({
    "move_type": "in_refund", "partner_id": ramde.id, "invoice_date": FIN, "ref": "%s – Retenues novembre RAMDE" % REF,
    "invoice_line_ids": [Command.create({"product_id": art["Retenue : repas opérateurs"].id,
                                         "name": "Repas opérateur TT19 – 26 jours", "quantity": 26,
                                         "price_unit": 2000, "tax_ids": []})]})
print("   Avoir brouillon : %s FCFA" % f"{avoir.amount_total:,.0f}".replace(",", " "))

env.cr.commit()
print("\nDonnées de TEST créées. Suivez la liste de vérification fournie avec ce script.")
