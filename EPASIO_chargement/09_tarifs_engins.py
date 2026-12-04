# -*- coding: utf-8 -*-
"""
09 - Prix de l'heure de chaque engin, et engins reliés aux lignes déjà chargées.
Prérequis : module « EPASIO - Compléments » à jour (version 19.0.1.1.0 : champs Engin, Nb engins, Heures).

1. Chaque engin reçoit son article de location et son prix de l'heure client, repris des factures
   SEMAFO (octobre en priorité, sinon septembre). Quand on choisit l'engin sur un devis, une commande
   ou une facture, Odoo propose l'article et ce prix ; on saisit Nb engins et Heures,
   et Total = Nb engins × Heures × Prix de l'heure.
2. Les lignes déjà chargées (commande et facture N°85, factures de septembre, commandes des
   sous-traitants) sont reliées à leur engin, sans changer aucun prix.

Prix de l'heure des sous-traitants : à compléter dans TARIFS_SOUS_TRAITANTS (0 = inconnu).

    odoo-bin shell < 09_tarifs_engins.py
"""
import re

TARIFS_SOUS_TRAITANTS = {  # FCFA par heure payés au propriétaire du camion
    "RAMDE": 0, "Sourougou Salifou": 0, "Lalalé et Frère": 0, "Hassan Nitiema": 0,
    "Dailiz Transport": 0, "Boulangerie Matene Yedan": 0, "Sahel Innova Plus": 0,
}

# (engin, prix de l'heure client) – source : facture N°85 (octobre 2026), sinon rapport de septembre
TARIFS = {
    "DT-02-EP": 126000, "DT-03-EP": 120000, "DT-04-EP": 120000, "DT-05-EP": 111750,
    "DT-06-EP": 126000, "DT-07-EP": 126000,
    "EX-01-EP": 115000, "EX-03-RB-EP": 100000, "EX-05-EP": 110000, "EX-06-EP": 110000,
    "GR-04-EP": 69850, "NIVELEUSE 140 H": 71950,
    "WL-02-EP": 96000, "WL-03-EP": 99500, "WL-04-EP": 99500, "WL-05-EP": 99500, "WL-06-EP": 127500,
    "CHARGEUSE 966 CAT": 59000,
    "DZ-07-EP": 110000, "PELLE PC 345": 100300, "PELLE PC 349": 150300,
    "CITERNE A GASOIL 01": 40500, "LP-01": 200000, "LP-02": 200000,
}
for i in range(1, 8):
    TARIFS["BULL D8R CAT %02d" % i] = 103200
for i in range(1, 31):
    TARIFS["TT%02d" % i] = 33000          # tarif Mining ; Rock Buttress 23 750, TSF 22 750 (à modifier sur la ligne)
for nom in ["CITERNE A EAU 01", "CITERNE A EAU 02", "CITERNE A EAU 03"]:
    TARIFS[nom] = 23750                   # Rock Buttress ; TSF 22 750
for nom in ["COMPACTEUR SHEEP FOOT 01", "COMPACTEUR SHEEP FOOT 02", "COMPACTEUR SMOOTH 01",
            "COMPACTEUR SMOOTH 02", "COMPACTEUR SMOOTH 03"]:
    TARIFS[nom] = 52500

ARTICLE_PAR_CATEGORIE = {
    "Dumper articulé (ADT)": "Location Dumper articulé (ADT)", "Excavatrice": "Location Excavatrice",
    "Niveleuse": "Location Niveleuse (grader)", "Chargeuse": "Location Chargeuse sur pneus",
    "Camion benne": "Location Camion benne", "Bulldozer": "Location Bulldozer",
    "Pelle hydraulique": "Location Pelle hydraulique", "Compacteur": "Location Compacteur",
    "Tour d'éclairage": "Location Tour d'éclairage",
}

company = env["res.company"].search([("name", "=", "EPASIO")], limit=1) or env.company
env = env(context=dict(env.context, allowed_company_ids=company.ids, tracking_disable=True))
print("Société utilisée :", company.name)
if "epasio_tarif_vente" not in env["maintenance.equipment"]._fields:
    raise SystemExit("Mettez d'abord à jour le module EPASIO - Compléments :  odoo-update epasio_complements")


def fcfa(x):
    return "{:,.0f}".format(x).replace(",", " ")


def norm(t):
    return re.sub(r"[^A-Z0-9]", "", (t or "").upper().replace("NEVELLEUSE", "NIVELEUSE"))


Product = env["product.product"]
articles = {nom: Product.search([("name", "=", nom)], limit=1) for nom in
            list(ARTICLE_PAR_CATEGORIE.values()) + ["Location Citerne à eau", "Location Citerne à gasoil"]}

# ---------------------------------------------------------------- 1. engins
print("\n1. Article et prix de l'heure de chaque engin")
engins = env["maintenance.equipment"].search([("company_id", "in", [company.id, False]),
                                              ("category_id.name", "in", list(ARTICLE_PAR_CATEGORIE) + ["Citerne"])])
sans_prix = []
alias = {}
for e in engins:
    cat = e.category_id.name
    if cat == "Citerne":
        article = articles["Location Citerne à gasoil" if "GASOIL" in e.name.upper() else "Location Citerne à eau"]
    else:
        article = articles.get(ARTICLE_PAR_CATEGORIE.get(cat))
    vals = {"epasio_product_id": article.id if article else False}
    if not e.epasio_tarif_vente and TARIFS.get(e.name):
        vals["epasio_tarif_vente"] = TARIFS[e.name]
    if e.partner_id and not e.epasio_tarif_achat and TARIFS_SOUS_TRAITANTS.get(e.partner_id.name):
        vals["epasio_tarif_achat"] = TARIFS_SOUS_TRAITANTS[e.partner_id.name]
    e.write(vals)
    if not e.epasio_tarif_vente:
        sans_prix.append(e.name)
    # noms utilisés dans les fichiers Excel (notes de l'engin)
    noms = [e.name]
    m = re.search(r"Autres noms dans les fichiers Excel : ([^<]*)", e.note or "")
    if m:
        noms += [n.strip(" ?") for n in m.group(1).split(";")]
    for n in noms:
        if len(norm(n)) >= 4:
            alias[norm(n)] = e
print("  %d engins : article et prix renseignés." % len(engins))
if sans_prix:
    print("  Sans prix (à compléter sur la fiche de l'engin) : %s" % ", ".join(sorted(sans_prix)))


def engin_de(libelle):
    """L'engin dont le nom (ou un autre nom) apparaît dans le libellé ; le plus long l'emporte."""
    n = norm(libelle)
    trouves = [(len(a), e) for a, e in alias.items() if a in n]
    return max(trouves, key=lambda x: x[0])[1] if trouves else env["maintenance.equipment"]


# ---------------------------------------------------------------- 2. lignes existantes
print("\n2. Engins reliés aux lignes déjà chargées (aucun prix modifié)")
total = 0
for modele, domaine in [
    ("sale.order.line", [("order_id.company_id", "=", company.id)]),
    ("account.move.line", [("move_id.company_id", "=", company.id), ("move_id.state", "=", "draft"),
                           ("display_type", "=", "product"),
                           ("move_id.move_type", "in", ["out_invoice", "in_invoice", "out_refund", "in_refund"])]),
    ("purchase.order.line", [("order_id.company_id", "=", company.id)]),
]:
    lignes = env[modele].search(domaine + [("epasio_equipment_id", "=", False)])
    n = 0
    for line in lignes:
        if not line.epasio_location:
            continue
        engin = engin_de(line.name)
        if engin:
            prix = line.price_unit
            line.with_context(skip_uom_conversion=True).write({"epasio_equipment_id": engin.id})
            if line.price_unit != prix:            # sécurité : on ne change jamais un prix existant
                line.price_unit = prix
            n += 1
    total += n
    print("  %-22s %d ligne(s) reliée(s)" % (env[modele]._description, n))

# ---------------------------------------------------------------- 3. site des engins
# Les engins facturés à SEMAFO travaillent à Wona : leur site sert à imputer les sorties
# de magasin au projet (Projet Wona). Un engin déplacé se change sur sa fiche.
wona = env["account.analytic.account"].search([("name", "=", "Wona"), ("company_id", "in", [company.id, False])], limit=1)
factures = set()
for modele in ["sale.order.line", "account.move.line", "purchase.order.line"]:
    factures |= set(env[modele].search([("epasio_equipment_id", "!=", False)]).mapped("epasio_equipment_id").ids)
sans_site = env["maintenance.equipment"].browse(list(factures)).filtered(lambda e: not e.epasio_site_id)
if wona and sans_site:
    sans_site.write({"epasio_site_id": wona.id})
print("\n3. Site Wona donné à %d engin(s) facturés à SEMAFO (sorties de magasin imputées au Projet Wona)."
      % len(sans_site))

env.cr.commit()
print("\nPrix des engins enregistrés (%d lignes reliées)." % total)
