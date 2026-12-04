# -*- coding: utf-8 -*-
"""
10 - Modèles de devis EPASIO (Ventes > Configuration > Modèles de devis).

Six modèles, à choisir dans le champ « Modèle de devis » d'un nouveau devis :
  1. Location mensuelle – Mine (heures relevées) : une section par activité, comme les factures SEMAFO
  2. Location ponctuelle d'engins
  3. Mobilisation et démobilisation d'engins
  4. Transport de minerais
  5. Vente de sable et gravillons
  6. Vente d'engin

Comme le standard d'Odoo, aucun engin n'est pré-rempli : le modèle apporte les sections, les
conditions et la validité ; on ajoute ensuite seulement les lignes utiles (Engin, Nb engins, Heures).
Relancer le script remet les modèles à jour.
Les conditions écrites en bas sont à compléter (délai de paiement…) dans le modèle.

    odoo-bin shell < 10_modeles_devis.py
"""
company = env["res.company"].search([("name", "=", "EPASIO")], limit=1) or env.company
env = env(context=dict(env.context, allowed_company_ids=company.ids, tracking_disable=True))
print("Société utilisée :", company.name)
if "sale.order.template" not in env:
    raise SystemExit("Installez d'abord l'application Ventes (module sale_management).")

# Les modèles doivent être activés dans les réglages de Ventes
groupe = env.ref("sale_management.group_sale_order_template", raise_if_not_found=False)
if groupe and groupe not in env.ref("base.group_user").implied_ids:
    env["res.config.settings"].create({"group_sale_order_template": True}).execute()
    print("Réglage activé : Modèles de devis")

Product = env["product.product"]
manquants = []


def article(nom):
    p = Product.search([("name", "=", nom), ("company_id", "in", [company.id, False])], limit=1)
    if not p:
        manquants.append(nom)
    return p


# Article pour la vente d'un engin (créé s'il n'existe pas)
if not Product.search([("name", "=", "Vente d'engin d'occasion")], limit=1):
    categ = env["product.category"].search([("name", "=", "Vente d'engins")], limit=1)
    vals = {"name": "Vente d'engin d'occasion", "type": "consu", "sale_ok": True, "purchase_ok": False,
            "list_price": 0.0, "uom_id": env.ref("uom.product_uom_unit").id,
            "description_sale": "Marque, modèle, numéro de série, année et heures au compteur : à préciser."}
    if categ:
        vals["categ_id"] = categ.id
    tva = env["account.chart.template"].with_company(company).ref("tva_sale_18", raise_if_not_found=False)
    if tva:
        vals["taxes_id"] = [(6, 0, tva.ids)]
    env["product.template"].create(vals)
    print("  + article créé : Vente d'engin d'occasion")


def section(nom):
    return ("section", nom)


def note(texte):
    return ("note", texte)


def ligne(nom_article, libelle=None, qte=0.0):
    return ("ligne", nom_article, libelle, qte)


CONDITIONS_LOCATION = (
    "<p><b>Conditions de location</b></p><ul>"
    "<li>Période de facturation : du 26 du mois au 25 du mois suivant.</li>"
    "<li>Les heures facturées sont celles des relevés journaliers des engins.</li>"
    "<li>Mobilisation et démobilisation facturées à part.</li>"
    "<li>Prix hors taxes ; TVA 18 % en sus.</li>"
    "<li>Délai de paiement : [à compléter].</li></ul>")
CONDITIONS_VENTE = (
    "<p><b>Conditions de vente</b></p><ul>"
    "<li>Prix hors taxes ; TVA 18 % en sus.</li>"
    "<li>Livraison : [lieu et délai à compléter].</li>"
    "<li>Délai de paiement : [à compléter].</li></ul>")

MODELES = [
    # Comme le standard d'Odoo : pas d'engins pré-remplis. On ajoute seulement les lignes utiles.
    ("Location mensuelle – Mine (heures relevées)", 30, CONDITIONS_LOCATION, [
        section("Mining"), section("Mining ADT"), section("Camions benne (Tipper trucks)"),
        section("Rock Buttress"), section("TSF"), section("Éclairage"),
    ]),
    ("Location ponctuelle d'engins", 15, CONDITIONS_LOCATION, [
        ligne("Mobilisation d'engin", "Mobilisation d'engin", 1),
        ligne("Mobilisation d'engin", "Démobilisation d'engin", 1),
    ]),
    ("Mobilisation et démobilisation d'engins", 15, CONDITIONS_LOCATION, [
        ligne("Mobilisation d'engin", "Mobilisation d'engin – [engin, site de départ et d'arrivée]", 1),
        ligne("Mobilisation d'engin", "Démobilisation d'engin – [engin, site de départ et d'arrivée]", 1),
    ]),
    ("Transport de minerais", 30, CONDITIONS_LOCATION, []),
    ("Vente de sable et gravillons", 15, CONDITIONS_VENTE, []),
    ("Vente d'engin", 30, CONDITIONS_VENTE, [
        ligne("Vente d'engin d'occasion", "Vente d'engin d'occasion – [marque, modèle, n° de série, année, heures]", 1),
    ]),
]

Template = env["sale.order.template"]
crees = 0
for nom, jours, conditions, contenu in MODELES:
    existant = Template.search([("name", "=", nom), ("company_id", "in", [company.id, False])], limit=1)
    lignes = [(5, 0, 0)] if existant else []
    for seq, item in enumerate(contenu, start=1):
        if item[0] == "section":
            lignes.append((0, 0, {"display_type": "line_section", "name": item[1], "sequence": seq * 10}))
        elif item[0] == "note":
            lignes.append((0, 0, {"display_type": "line_note", "name": item[1], "sequence": seq * 10}))
        else:
            _, nom_article, libelle, qte = item
            p = article(nom_article)
            if not p:
                continue
            vals = {"product_id": p.id, "product_uom_qty": qte, "product_uom_id": p.uom_id.id, "sequence": seq * 10}
            if libelle:
                vals["name"] = libelle
            lignes.append((0, 0, vals))
    vals = {"name": nom, "company_id": company.id, "number_of_days": jours,
            "note": conditions, "sale_order_template_line_ids": lignes}
    if existant:
        existant.write(vals)
        print("  ~ %s : mis à jour (%d ligne(s))" % (nom, len(lignes) - 1))
    else:
        Template.create(vals)
        crees += 1
        print("  + %s (%d ligne(s), validité %d jours)" % (nom, len(lignes), jours))

if manquants:
    print("Articles introuvables (lancez 05_produits.py) : %s" % ", ".join(sorted(set(manquants))))
env.cr.commit()
print("\nModèles de devis enregistrés (%d créé(s))." % crees)
