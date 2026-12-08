# -*- coding: utf-8 -*-
"""
19 – Facturation mensuelle à partir du suivi journalier (relevés)
=================================================================
À lancer chaque début de mois, après la saisie complète du mois précédent :

    odoo-bin shell < 19_facturation_mensuelle.py 2>&1 | grep -v " INFO "

Ce que fait le script, pour le MOIS et le CLIENT ci-dessous :
  1. prend les relevés journaliers du mois (heures > 0) qui ne sont pas encore facturés ;
  2. les regroupe par engin, activité et prix de l'heure ;
  3. crée (ou complète) UNE commande client « Location engins MM/AAAA » :
     une ligne par engin et activité  →  Nb engins × Heures × Prix de l'heure ;
  4. rattache chaque relevé à sa ligne : la quantité livrée = total des heures relevées ;
  5. confirme la commande et crée la facture en BROUILLON (rien n'est validé).

La comptable relit la facture brouillon, puis clique sur « Confirmer ».
On peut relancer le script autant de fois que voulu : il complète la commande sans doublon
(tant que la facture du mois n'est pas confirmée).
"""
import calendar
from collections import defaultdict
from datetime import date

from odoo import Command

# ------------------------------------------------------------------ PARAMÈTRES
MOIS = "2026-11"              # mois à facturer, au format AAAA-MM
CLIENT = "SEMAFO"             # début du nom du client
SITES = []                    # [] = tous les relevés du mois ; sinon ex. ["Wona"]
FACTURER_CARBURANT = False    # True = ajoute une ligne « Carburant » (litres × prix du carburant)
CREER_FACTURE = True          # False = s'arrête à la commande confirmée
# ------------------------------------------------------------------------------

company = env["res.company"].search([("name", "=", "EPASIO")], limit=1)
if not company:
    raise SystemExit("Société EPASIO introuvable.")
env = env(context=dict(env.context, allowed_company_ids=company.ids, tracking_disable=True,
                       lang="fr_FR"))

annee, mois = (int(x) for x in MOIS.split("-"))
debut = date(annee, mois, 1)
fin = date(annee, mois, calendar.monthrange(annee, mois)[1])
libelle_mois = "%02d/%d" % (mois, annee)
REF = "RELEVES-%s" % MOIS

client = env["res.partner"].search([("name", "=ilike", CLIENT + "%"), ("is_company", "=", True)], limit=1) \
    or env["res.partner"].search([("name", "=ilike", CLIENT + "%")], limit=1)
if not client:
    raise SystemExit("Client « %s » introuvable." % CLIENT)

heure = env.ref("uom.product_uom_hour")
Product = env["product.product"]
tva = env["account.tax"].search([("company_id", "=", company.id), ("type_tax_use", "=", "sale"),
                                 ("amount", "=", 18)], limit=1)


def article_generique():
    p = Product.search([("default_code", "=", "LOC-ENGIN"), ("company_id", "in", (False, company.id))], limit=1)
    if not p:
        p = Product.create({"name": "Location d'engin (heures)", "default_code": "LOC-ENGIN", "type": "service",
                            "uom_id": heure.id, "sale_ok": True, "purchase_ok": False,
                            "invoice_policy": "delivery",
                            "taxes_id": [Command.set(tva.ids)] if tva else False})
    return p


# ------------------------------------------------------------------ 1. relevés du mois
print("1. Relevés du %s au %s pour %s" % (debut.strftime("%d/%m/%Y"), fin.strftime("%d/%m/%Y"), client.name))
dom = [("company_id", "=", company.id), ("date", ">=", debut), ("date", "<=", fin), ("heures", ">", 0)]
if SITES:
    dom.append(("site_id.name", "in", SITES))
releves = env["epasio.releve"].search(dom)

so = env["sale.order"].search([("company_id", "=", company.id), ("client_order_ref", "=", REF),
                               ("state", "!=", "cancel")], limit=1)

deja_factures = releves.filtered(lambda r: r.sale_line_id and r.sale_line_id.qty_invoiced
                                 and r.sale_line_id.order_id != so)
autres_commandes = releves.filtered(lambda r: r.sale_line_id and not r.sale_line_id.qty_invoiced
                                    and r.sale_line_id.order_id != so)
releves -= deja_factures | autres_commandes
sans_prix = releves.filtered(lambda r: not r.taux_horaire)
releves -= sans_prix
print("   %d relevés à facturer, %.2f h" % (len(releves), sum(releves.mapped("heures"))))
if deja_factures:
    print("   %d relevés déjà facturés sur une autre commande : ignorés" % len(deja_factures))
if autres_commandes:
    print("   ATTENTION %d relevés rattachés à une autre commande non facturée (%s) : ignorés"
          % (len(autres_commandes), ", ".join(sorted(set(autres_commandes.sale_line_id.order_id.mapped("name"))))))
if sans_prix:
    print("   ATTENTION %d relevés SANS PRIX DE L'HEURE (%.2f h), non facturés :"
          % (len(sans_prix), sum(sans_prix.mapped("heures"))))
    manque = defaultdict(float)
    for r in sans_prix:
        manque[(r.equipment_id.name, r.activite_id.name or "sans activité")] += r.heures
    for (engin, act), h in sorted(manque.items()):
        print("      - %-20s %-15s %7.2f h  → mettre un prix (fiche engin, onglet Tarifs)" % (engin, act, h))
if not releves:
    raise SystemExit("Rien à facturer pour %s." % libelle_mois)

# ------------------------------------------------------------------ 2. commande
if so and so.invoice_ids.filtered(lambda m: m.state == "posted"):
    raise SystemExit("La facture de %s est déjà confirmée (%s) : rien n'est modifié."
                     % (libelle_mois, ", ".join(so.invoice_ids.mapped("name"))))
if not so:
    so = env["sale.order"].create({
        "partner_id": client.id, "company_id": company.id, "client_order_ref": REF,
        "date_order": fin, "origin": "Suivi journalier %s" % libelle_mois,
        "note": "Location d'engins – heures relevées du %s au %s."
                % (debut.strftime("%d/%m/%Y"), fin.strftime("%d/%m/%Y"))})
    print("2. Commande %s créée" % so.name)
else:
    # facture brouillon d'un passage précédent : on la supprime, elle sera refaite
    brouillons = so.invoice_ids.filtered(lambda m: m.state == "draft")
    if brouillons:
        brouillons.unlink()
    print("2. Commande %s complétée" % so.name)

groupes = defaultdict(lambda: env["epasio.releve"])
for r in releves:
    groupes[(r.equipment_id, r.activite_id, r.taux_horaire)] |= r

lignes_existantes = {(l.epasio_equipment_id, l.name, round(l.price_unit, 2)): l
                     for l in so.order_line if l.epasio_equipment_id}

nouvelles = 0
for (engin, activite, taux), rels in sorted(groupes.items(), key=lambda kv: (kv[0][1].name or "", kv[0][0].name)):
    nom_act = activite.name or "Location"
    nom_ligne = "%s – %s – %s" % (engin.name, nom_act, libelle_mois)
    cle = (engin, nom_ligne, round(taux, 2))
    ligne = lignes_existantes.get(cle)
    heures = sum(rels.mapped("heures"))
    if not ligne:
        produit = engin.epasio_product_id or article_generique()
        site = rels[0].site_id
        ids_ana = [str(a.id) for a in (site, activite) if a]
        vals = {"order_id": so.id, "product_id": produit.id, "product_uom_id": heure.id,
                "name": nom_ligne,
                "epasio_equipment_id": engin.id, "epasio_nb_engins": 1,
                "product_uom_qty": heures, "price_unit": taux}
        if "technical_price_unit" in env["sale.order.line"]._fields:
            vals["technical_price_unit"] = taux
        if ids_ana:
            vals["analytic_distribution"] = {",".join(ids_ana): 100}
        if not produit.taxes_id and tva:
            vals["tax_ids" if "tax_ids" in env["sale.order.line"]._fields else "tax_id"] = [Command.set(tva.ids)]
        ligne = env["sale.order.line"].create(vals)
        lignes_existantes[cle] = ligne
        nouvelles += 1
    rels.write({"sale_line_id": ligne.id})
    total_h = sum(env["epasio.releve"].search([("sale_line_id", "=", ligne.id)]).mapped("heures"))
    maj = {}
    if abs(ligne.product_uom_qty - total_h) > 0.001:
        maj["product_uom_qty"] = total_h
    if abs(ligne.price_unit - taux) > 0.001:
        maj["price_unit"] = taux
    if maj:
        ligne.write(maj)

if FACTURER_CARBURANT:
    tous = env["epasio.releve"].search([("sale_line_id", "in", so.order_line.ids)])
    litres = sum(tous.mapped("carburant"))
    prix = company.epasio_prix_carburant
    carb = Product.search([("default_code", "=", "CARBURANT-REFAC")], limit=1) or Product.create({
        "name": "Carburant refacturé", "default_code": "CARBURANT-REFAC", "type": "service",
        "sale_ok": True, "invoice_policy": "order",
        "taxes_id": [Command.set(tva.ids)] if tva else False})
    l_carb = so.order_line.filtered(lambda l: l.product_id == carb)
    vals = {"product_uom_qty": litres, "price_unit": prix,
            "name": "Carburant – %s – %.0f L × %.0f" % (libelle_mois, litres, prix)}
    if l_carb:
        l_carb.write(vals)
    elif litres:
        env["sale.order.line"].create(dict(vals, order_id=so.id, product_id=carb.id))

print("   %d lignes (%d nouvelles)" % (len(so.order_line), nouvelles))

# ------------------------------------------------------------------ 3. confirmation et quantités livrées
if so.state in ("draft", "sent"):
    so.action_confirm()
for l in so.order_line.filtered(lambda l: l.epasio_equipment_id):
    h = sum(env["epasio.releve"].search([("sale_line_id", "=", l.id)]).mapped("heures"))
    if abs(l.qty_delivered - h) > 0.001:
        l.qty_delivered = h
print("3. Commande %s confirmée" % so.name)

# ------------------------------------------------------------------ 4. facture brouillon
facture = env["account.move"]
if CREER_FACTURE:
    facture = so.with_context(default_invoice_date=fin)._create_invoices()
    facture.write({"invoice_date": fin})
    print("4. Facture brouillon créée pour %s" % client.name)

env.cr.commit()

# ------------------------------------------------------------------ synthèse
print()
print("=" * 78)
print("%-22s %-16s %9s %12s %16s" % ("Engin", "Activité", "Heures", "Prix/h", "Montant HT"))
print("-" * 78)
for l in so.order_line.sorted(lambda l: (l.name or "")):
    act = (l.name or "").split(" – ")[1] if " – " in (l.name or "") else ""
    print("%-22s %-16s %9.2f %12s %16s" % ((l.epasio_equipment_id.name or l.product_id.name)[:22], act[:16],
                                            l.product_uom_qty, "{:,.0f}".format(l.price_unit).replace(",", " "),
                                            "{:,.0f}".format(l.price_subtotal).replace(",", " ")))
print("-" * 78)
f = lambda x: "{:,.0f}".format(x).replace(",", " ")
print("Commande %s : HT %s   TVA %s   TTC %s" % (so.name, f(so.amount_untaxed), f(so.amount_tax), f(so.amount_total)))
if facture:
    print("Facture (brouillon)  : HT %s   TVA %s   TTC %s" % (f(sum(facture.mapped("amount_untaxed"))),
          f(sum(facture.mapped("amount_tax"))), f(sum(facture.mapped("amount_total")))))
attendu = sum(env["epasio.releve"].search([("sale_line_id", "in", so.order_line.ids)]).mapped("cout_location"))
loc_ht = sum(so.order_line.filtered("epasio_equipment_id").mapped("price_subtotal"))
print("Contrôle : coût de location des relevés = %s, lignes engins HT = %s  %s"
      % (f(attendu), f(loc_ht), "OK" if abs(attendu - loc_ht) < 1 else "← ÉCART"))
print("=" * 78)
print("Ouvrir : Facturation > Clients > Factures (filtre Brouillon), relire puis Confirmer.")
