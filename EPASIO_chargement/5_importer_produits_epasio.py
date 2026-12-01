# -*- coding: utf-8 -*-
"""
Produits EPASIO pour les devis : catégories, articles du catalogue (transport de minerais, compacteurs,
citernes, flagman, sable, gravillons) et prix par défaut des produits de location.
Sources : site epasio.com (métiers), facture N°85/10/2026, rapport financier de septembre (Sheet4, Camions).

À lancer dans le SHELL Odoo.sh, après charger_donnees_epasio.py :
    cd ~
    odoo-bin shell < importer_produits_epasio.py

Ne crée que ce qui manque ; un prix par défaut n'est posé que si le prix actuel est à 0 ou 1 (valeur par défaut d'Odoo).
"""
from odoo import Command

company = env["res.company"].search([("name", "=", "EPASIO")], limit=1) or env.company
env = env(context=dict(env.context, allowed_company_ids=company.ids, tracking_disable=True))
print("Société utilisée :", company.name)
chart = env["account.chart.template"].with_company(company)
TVA_V = chart.ref("tva_sale_18", raise_if_not_found=False) or env["account.tax"]
TVA_A = chart.ref("tva_purchase_18", raise_if_not_found=False) or env["account.tax"]
U = {"h": env.ref("uom.product_uom_hour"), "j": env.ref("uom.product_uom_day"),
     "u": env.ref("uom.product_uom_unit"), "t": env.ref("uom.product_uom_ton"),
     "m3": env.ref("uom.product_uom_cubic_meter")}
crees = {"categories": 0, "produits": 0, "prix": 0}

categorie = {}
for nom in ("Location d'engins", "Transport de minerais", "Vente d'engins", "Matériaux BTP", "Pièces et consommables"):
    c = env["product.category"].search([("name", "=", nom)], limit=1)
    if not c:
        c = env["product.category"].create({"name": nom})
        crees["categories"] += 1
    categorie[nom] = c

# (nom, type, catégorie, unité, prix par défaut, vendu, acheté)
PRODUITS = [
    # Location d'engins (prix par défaut = tarif le plus courant des fichiers ; le tarif réel se met sur le devis)
    ("Location Dumper articulé (ADT)", "service", "Location d'engins", "h", 126000, True, True),
    ("Location Excavatrice", "service", "Location d'engins", "h", 115000, True, True),
    ("Location Niveleuse (grader)", "service", "Location d'engins", "h", 69850, True, True),
    ("Location Chargeuse sur pneus", "service", "Location d'engins", "h", 99500, True, True),
    ("Location Camion benne", "service", "Location d'engins", "h", 33000, True, True),
    ("Location Bulldozer", "service", "Location d'engins", "h", 110000, True, True),
    ("Location Pelle hydraulique", "service", "Location d'engins", "h", 100000, True, True),
    ("Location Citerne à eau", "service", "Location d'engins", "h", 23750, True, True),
    ("Location Citerne à gasoil", "service", "Location d'engins", "h", 40500, True, True),
    ("Location Compacteur", "service", "Location d'engins", "h", 52500, True, True),
    ("Location Tour d'éclairage", "service", "Location d'engins", "j", 200000, True, True),
    ("Flagman / Spotter", "service", "Location d'engins", "j", 175000, True, True),
    ("Mobilisation d'engin", "service", "Location d'engins", "u", 1500000, True, True),
    # Transport de minerais
    ("Transport de minerais (camion benne)", "service", "Transport de minerais", "h", 33000, True, False),
    ("Transport de minerais (à la tonne)", "service", "Transport de minerais", "t", 0, True, False),
    # Sable et gravillons (prix à fixer par EPASIO)
    ("Sable (fourniture et livraison)", "consu", "Matériaux BTP", "m3", 0, True, True),
    ("Gravillons (fourniture et livraison)", "consu", "Matériaux BTP", "m3", 0, True, True),
    # Location des sous-traitants (achats)
    ("Location d'engins (sous-traitant)", "service", "Location d'engins", "h", 0, False, True),
]
for nom, typ, cat, unite, prix, vendu, achete in PRODUITS:
    t = env["product.template"].search([("name", "=", nom)], limit=1)
    if not t:
        vals = {"name": nom, "type": typ, "categ_id": categorie[cat].id, "uom_id": U[unite].id,
                "list_price": prix, "sale_ok": vendu, "purchase_ok": achete}
        if vendu:
            vals["invoice_policy"] = "delivery"
            if TVA_V:
                vals["taxes_id"] = [Command.set(TVA_V.ids)]
        if achete:
            vals["purchase_method"] = "receive"
            if TVA_A:
                vals["supplier_taxes_id"] = [Command.set(TVA_A.ids)]
        env["product.template"].create(vals)
        crees["produits"] += 1
        print("  + %s (%s, %s FCFA)" % (nom, unite, f"{prix:,.0f}".replace(",", " ") if prix else "prix à fixer"))
        continue
    maj = {"categ_id": categorie[cat].id}
    if prix and t.list_price in (0.0, 1.0):     # 1,00 = prix posé par défaut par Odoo
        maj["list_price"] = prix
        crees["prix"] += 1
        print("  ~ %s : prix par défaut %s FCFA" % (nom, f"{prix:,.0f}".replace(",", " ")))
    if t.uom_id != U[unite] and not env["sale.order.line"].search_count([("product_id.product_tmpl_id", "=", t.id)]) \
            and not env["purchase.order.line"].search_count([("product_id.product_tmpl_id", "=", t.id)]):
        maj["uom_id"] = U[unite].id
    t.write(maj)

print("\nCréés : %(categories)d catégorie(s), %(produits)d produit(s) ; %(prix)d prix par défaut posé(s)." % crees)
print("À fixer par EPASIO : prix du sable, des gravillons et du transport à la tonne.")
env.cr.commit()
print("Produits enregistrés.")
