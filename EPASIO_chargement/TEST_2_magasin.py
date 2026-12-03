# -*- coding: utf-8 -*-
"""
9 - Magasin EPASIO (attentes du logisticien).
Prérequis : applications Inventaire et Achats installées, et le module « EPASIO - Magasin ».

MODE = "catalogue" (production et développement)
    - opération « Sortie magasin » (engin obligatoire) dans l'entrepôt ;
    - catégories et 26 articles stockés du magasin : pneus, huiles, filtres, pièces d'usure,
      électricité, EPI. Sans prix ni quantité : le logisticien fournira son stock de départ.

MODE = "test" (base de DÉVELOPPEMENT seulement : crée des mouvements de stock qu'on ne peut plus effacer)
    - fait d'abord le catalogue, puis :
    - prix indicatifs, stock de départ au 01/09/2026 (inventaire), règles de stock minimum/maximum ;
    - une commande de 4 pneus de dumper chez Kon Tass Business, reçue le 15/10/2026 ;
    - des sorties de magasin sur 3 mois (septembre à novembre 2026) pour 8 engins ;
    - le stock de pneus de chargeuse finit sous son minimum, pour voir l'alerte.

À lancer dans le SHELL Odoo.sh, depuis le dossier EPASIO_chargement :
    odoo-bin shell < TEST_2_magasin.py
"""
from datetime import datetime

MODE = "test"      # données fictives : base de développement seulement

company = env["res.company"].search([("name", "=", "EPASIO")], limit=1) or env.company
env = env(context=dict(env.context, allowed_company_ids=company.ids, tracking_disable=True))
print("Société utilisée :", company.name)

if "stock.warehouse" not in env:
    raise SystemExit("Installez d'abord l'application Inventaire.")
if "epasio_engin_requis" not in env["stock.picking.type"]._fields:
    raise SystemExit("Installez d'abord le module « EPASIO - Magasin » (Applications, enlever le filtre, chercher EPASIO).")


def fcfa(x):
    return "{:,.0f}".format(x).replace(",", " ")


warehouse = env["stock.warehouse"].search([("company_id", "=", company.id)], limit=1)
if not warehouse:
    warehouse = env["stock.warehouse"].create({"name": "Magasin EPASIO", "code": "EPA", "company_id": company.id})
    print("Entrepôt créé : %s" % warehouse.name)
stock_loc = warehouse.lot_stock_id
sortie_type = env["stock.picking.type"]._epasio_sortie_magasin(warehouse)
print("Entrepôt : %s | opération : %s" % (warehouse.name, sortie_type.display_name))

# ---------------------------------------------------------------- catalogue
U = env.ref("uom.product_uom_unit")
L = env.ref("uom.product_uom_litre")
KG = env.ref("uom.product_uom_kgm")

# (code, nom, catégorie, unité, prix de test, stock de départ test, minimum test, maximum test)
ARTICLES = [
    ("MAG-PN-ADT", "Pneu dumper articulé (ADT)", "Pneus", U, 1900000, 6, 4, 12),
    ("MAG-PN-CHG", "Pneu chargeuse", "Pneus", U, 1700000, 4, 2, 8),
    ("MAG-PN-NIV", "Pneu niveleuse", "Pneus", U, 650000, 4, 2, 6),
    ("MAG-PN-CAM", "Pneu camion benne", "Pneus", U, 330000, 10, 6, 20),
    ("MAG-PN-CIT", "Pneu citerne", "Pneus", U, 82000, 4, 2, 8),
    ("MAG-PN-LV", "Pneu pick-up (LV)", "Pneus", U, 75000, 6, 4, 12),
    ("MAG-HU-MOT", "Huile moteur 15W40", "Huiles et lubrifiants", L, 2250, 600, 200, 1000),
    ("MAG-HU-HYD", "Huile hydraulique", "Huiles et lubrifiants", L, 2500, 400, 200, 800),
    ("MAG-HU-PON", "Huile de pont et boîte (SAE 90)", "Huiles et lubrifiants", L, 2000, 200, 60, 400),
    ("MAG-HU-TRA", "Huile de transmission", "Huiles et lubrifiants", L, 2800, 200, 60, 400),
    ("MAG-HU-LRF", "Liquide de refroidissement", "Huiles et lubrifiants", L, 1500, 100, 40, 200),
    ("MAG-HU-GRA", "Graisse", "Huiles et lubrifiants", KG, 3000, 50, 20, 100),
    ("MAG-FI-HUI", "Filtre à huile", "Filtres", U, 7000, 20, 8, 30),
    ("MAG-FI-GAS", "Filtre à gasoil", "Filtres", U, 7000, 20, 8, 30),
    ("MAG-FI-AIR", "Filtre à air", "Filtres", U, 25000, 12, 6, 20),
    ("MAG-FI-HYD", "Filtre hydraulique", "Filtres", U, 30000, 10, 4, 20),
    ("MAG-US-DEN", "Dent de godet", "Pièces d'usure", U, 45000, 24, 12, 48),
    ("MAG-US-FLX", "Flexible hydraulique", "Pièces d'usure", U, 35000, 10, 4, 20),
    ("MAG-US-BOU", "Boulon de roue", "Pièces d'usure", U, 3000, 50, 20, 100),
    ("MAG-EL-BAT", "Batterie 12 V", "Électricité", U, 75000, 6, 3, 10),
    ("MAG-EL-H4", "Ampoule H4 12 V", "Électricité", U, 3000, 30, 10, 50),
    ("MAG-EL-REL", "Relais", "Électricité", U, 7500, 10, 4, 20),
    ("MAG-EP-GAN", "Gants de travail (paire)", "EPI", U, 3500, 60, 30, 120),
    ("MAG-EP-CAS", "Casque de chantier", "EPI", U, 7500, 20, 10, 40),
    ("MAG-EP-GIL", "Gilet haute visibilité", "EPI", U, 4000, 30, 10, 60),
    ("MAG-EP-CHA", "Chaussures de sécurité (paire)", "EPI", U, 25000, 15, 8, 30),
]

Categ = env["product.category"]
parent = Categ.search([("name", "=", "Magasin"), ("parent_id", "=", False)], limit=1) \
    or Categ.create({"name": "Magasin"})
categs = {}
for nom in sorted({a[2] for a in ARTICLES}):
    categs[nom] = Categ.search([("name", "=", nom), ("parent_id", "=", parent.id)], limit=1) \
        or Categ.create({"name": nom, "parent_id": parent.id})

Product = env["product.product"]
produits = {}
crees = 0
for code, nom, categ, uom, *_ in ARTICLES:
    p = Product.with_context(active_test=False).search([("default_code", "=", code)], limit=1)
    if not p:
        p = Product.create({
            "name": nom, "default_code": code, "type": "consu", "is_storable": True,
            "categ_id": categs[categ].id, "uom_id": uom.id,
            "sale_ok": False, "purchase_ok": True, "standard_price": 0.0, "list_price": 0.0,
        })
        crees += 1
    produits[code] = p
print("Catalogue magasin : %d article(s) créé(s), %d au total." % (crees, len(produits)))

if MODE != "test":
    env.cr.commit()
    print("Magasin enregistré (catalogue). Stock de départ : à charger à partir du fichier du logisticien.")
    raise SystemExit

# ================================================================ TEST (développement seulement)
if env["stock.picking"].search_count([("origin", "=", "TEST magasin")]):
    raise SystemExit("Les données de test du magasin existent déjà : rien n'est recréé.")

DEBUT = datetime(2026, 9, 1, 8, 0)

# 1. Prix indicatifs (uniquement si l'article n'a pas encore de prix)
for code, nom, categ, uom, prix, *_ in ARTICLES:
    if not produits[code].standard_price:
        produits[code].standard_price = prix

# 2. Stock de départ par inventaire
Quant = env["stock.quant"].with_context(inventory_mode=True)
quants = Quant
for code, nom, categ, uom, prix, depart, *_ in ARTICLES:
    q = Quant.create({"product_id": produits[code].id, "location_id": stock_loc.id, "inventory_quantity": depart})
    quants |= q
quants.action_apply_inventory()
moves_inv = env["stock.move"].search([("product_id", "in", [p.id for p in produits.values()]),
                                      ("is_inventory", "=", True), ("state", "=", "done")])
moves_inv.write({"date": DEBUT})
moves_inv.move_line_ids.write({"date": DEBUT})
print("Stock de départ chargé au 01/09/2026 (%d articles)." % len(quants))

# 3. Règles de stock minimum / maximum
OP = env["stock.warehouse.orderpoint"]
for code, nom, categ, uom, prix, depart, mini, maxi in ARTICLES:
    if not OP.search_count([("product_id", "=", produits[code].id), ("location_id", "=", stock_loc.id)]):
        OP.create({"product_id": produits[code].id, "location_id": stock_loc.id, "warehouse_id": warehouse.id,
                   "product_min_qty": mini, "product_max_qty": maxi, "trigger": "manual"})
print("Règles de stock minimum créées.")

# 4. Achat reçu : 4 pneus de dumper chez Kon Tass Business
fournisseur = env["res.partner"].search([("name", "ilike", "kon tass")], limit=1) \
    or env["res.partner"].create({"name": "Kon Tass Business", "supplier_rank": 1})
po = env["purchase.order"].create({
    "partner_id": fournisseur.id, "partner_ref": "TEST magasin", "origin": "TEST magasin",
    "date_order": datetime(2026, 10, 10, 9, 0),
    "order_line": [(0, 0, {"product_id": produits["MAG-PN-ADT"].id, "product_qty": 4, "price_unit": 1900000,
                           "tax_ids": [(6, 0, [])]})],
})
po.button_confirm()
reception = po.picking_ids
for m in reception.move_ids:
    m.quantity = m.product_uom_qty
    m.picked = True
reception.button_validate()
reception.write({"date_done": datetime(2026, 10, 15, 10, 0)})
reception.move_ids.write({"date": datetime(2026, 10, 15, 10, 0)})
reception.move_ids.move_line_ids.write({"date": datetime(2026, 10, 15, 10, 0)})
print("Achat %s reçu : 4 pneus de dumper (stock mis à jour)." % po.name)

# 5. Sorties de magasin par engin
Equip = env["maintenance.equipment"]
SORTIES = [
    # (date, engin, [(code article, quantité), ...])
    ("2026-09-04", "DT-02-EP", [("MAG-HU-MOT", 40), ("MAG-FI-HUI", 1), ("MAG-FI-GAS", 1)]),
    ("2026-09-08", "WL-02-EP", [("MAG-PN-CHG", 1), ("MAG-US-BOU", 6)]),
    ("2026-09-12", "EX-01-EP", [("MAG-US-DEN", 6), ("MAG-HU-HYD", 60)]),
    ("2026-09-18", "BULL D8R CAT 01", [("MAG-HU-MOT", 45), ("MAG-FI-AIR", 1), ("MAG-HU-GRA", 5)]),
    ("2026-09-22", "TT05", [("MAG-PN-CAM", 2), ("MAG-EL-H4", 2)]),
    ("2026-09-26", "DT-03-EP", [("MAG-PN-ADT", 2), ("MAG-HU-TRA", 30)]),
    ("2026-10-03", "DT-02-EP", [("MAG-PN-ADT", 2), ("MAG-HU-PON", 20)]),
    ("2026-10-07", "GR-04-EP", [("MAG-PN-NIV", 2), ("MAG-FI-HUI", 1)]),
    ("2026-10-11", "WL-02-EP", [("MAG-HU-MOT", 35), ("MAG-FI-HUI", 1), ("MAG-EL-BAT", 1)]),
    ("2026-10-16", "EX-01-EP", [("MAG-US-FLX", 2), ("MAG-HU-HYD", 40)]),
    ("2026-10-20", "CITERNE A EAU 01", [("MAG-PN-CIT", 2), ("MAG-HU-PON", 20)]),
    ("2026-10-24", "TT05", [("MAG-HU-MOT", 20), ("MAG-FI-GAS", 1), ("MAG-EL-REL", 1)]),
    ("2026-10-29", "BULL D8R CAT 01", [("MAG-US-DEN", 4), ("MAG-HU-LRF", 20)]),
    ("2026-11-03", "DT-02-EP", [("MAG-HU-MOT", 40), ("MAG-FI-HUI", 1), ("MAG-FI-AIR", 1)]),
    ("2026-11-06", "WL-03-EP", [("MAG-PN-CHG", 2)]),
    ("2026-11-10", "DT-03-EP", [("MAG-PN-ADT", 2), ("MAG-FI-HYD", 1)]),
    ("2026-11-14", "EX-01-EP", [("MAG-US-DEN", 6), ("MAG-HU-GRA", 5)]),
    ("2026-11-18", "TT05", [("MAG-PN-CAM", 2), ("MAG-US-BOU", 4)]),
    ("2026-11-21", "GR-04-EP", [("MAG-HU-MOT", 30), ("MAG-EL-H4", 2)]),
    ("2026-11-24", "BULL D8R CAT 01", [("MAG-FI-HYD", 1), ("MAG-HU-HYD", 50), ("MAG-US-FLX", 1)]),
]
nb = 0
engins_vus = set()
for jour, engin_nom, lignes in SORTIES:
    engin = Equip.search([("name", "=", engin_nom)], limit=1)
    if not engin:
        print("  ! engin %s introuvable, sortie ignorée" % engin_nom)
        continue
    quand = datetime.strptime(jour, "%Y-%m-%d").replace(hour=9)
    picking = env["stock.picking"].create({
        "picking_type_id": sortie_type.id,
        "location_id": sortie_type.default_location_src_id.id,
        "location_dest_id": sortie_type.default_location_dest_id.id,
        "epasio_equipment_id": engin.id,
        "origin": "TEST magasin",
        "scheduled_date": quand,
        "move_ids": [(0, 0, {
            "product_id": produits[code].id, "product_uom_qty": qte, "product_uom": produits[code].uom_id.id,
            "location_id": sortie_type.default_location_src_id.id,
            "location_dest_id": sortie_type.default_location_dest_id.id,
        }) for code, qte in lignes],
    })
    picking.action_confirm()
    picking.action_assign()
    for m in picking.move_ids:
        m.quantity = m.product_uom_qty
        m.picked = True
    picking.button_validate()
    picking.write({"date_done": quand})
    picking.move_ids.write({"date": quand})
    picking.move_ids.move_line_ids.write({"date": quand})
    nb += 1
    engins_vus.add(engin_nom)
print("%d bons de sortie validés pour %d engins (septembre à novembre 2026)." % (nb, len(engins_vus)))

# ---------------------------------------------------------------- résumé
print("\nStock restant :")
for code, nom, categ, uom, prix, depart, mini, maxi in ARTICLES:
    p = produits[code].with_context(location=stock_loc.id)
    alerte = "  <-- SOUS LE MINIMUM (%s)" % fcfa(mini) if p.qty_available < mini else ""
    print("  %-34s %8s %s%s" % (nom, fcfa(p.qty_available), p.uom_id.name, alerte))

print("\nConsommations par engin (valeur au prix indicatif) :")
moves = env["stock.move"].search([("epasio_equipment_id", "!=", False), ("state", "=", "done"),
                                  ("picking_id.origin", "=", "TEST magasin")])
par_engin = {}
for m in moves:
    par_engin.setdefault(m.epasio_equipment_id.name, 0.0)
    par_engin[m.epasio_equipment_id.name] += m.quantity * m.product_id.standard_price
for nom, val in sorted(par_engin.items(), key=lambda x: -x[1]):
    print("  %-20s %15s FCFA" % (nom, fcfa(val)))

env.cr.commit()
print("\nMagasin de test enregistré.")
