# -*- coding: utf-8 -*-
"""
Chargement des données réelles EPASIO dans Odoo 19 ou 20 (fonctions standard uniquement).

Sources : Facture N°85/10/2026 (SEMAFO), Paiement.xlsx, Points de factures fournisseur de pièces.xlsx,
Rapport Financier de Septembre.xlsx, Caisse.xlsx, comptes rendus de recueil des besoins.

À lancer dans le SHELL Odoo.sh (branche de développement d'abord) :
    odoo-bin shell < charger_donnees_epasio.py

Le script peut être relancé : il ne recrée pas ce qui existe déjà (recherche par nom).
Toutes les factures sont créées en BROUILLON, pour vérification avant validation.
"""
from datetime import date

from odoo import Command

DRY_RUN = False   # True = tout créer puis annuler à la fin (test sans rien enregistrer)

journal = []


def log(msg):
    journal.append(msg)
    print(msg)


company = env.company
ctx = dict(env.context, tracking_disable=True, mail_create_nolog=True)
if env["res.lang"]._lang_get("fr_FR"):
    ctx["lang"] = "fr_FR"
env = env(context=ctx)

# ---------------------------------------------------------------------------
# 0. Vérifications préalables
# ---------------------------------------------------------------------------
installes = set(env["ir.module.module"].search([("state", "=", "installed")]).mapped("name"))
requis = {"account": "Facturation/Comptabilité", "sale": "Ventes", "purchase": "Achats", "maintenance": "Maintenance"}
manquants = [label for mod, label in requis.items() if mod not in installes]
if manquants:
    raise SystemExit("Installez d'abord ces applications : %s" % ", ".join(manquants))

if "l10n_bf" not in installes:
    raise SystemExit("Installez d'abord l'application « Burkina Faso - Accounting » (l10n_bf), "
                     "puis relancez le script.")

Company = env["res.company"]
BF = env.ref("base.bf")
NOMS_PAR_DEFAUT = ("My Company", "YourCompany", "Ma société", "BF Company")

# Société cible : une société qui a déjà le plan Burkina Faso (EPASIO en priorité).
cible = (Company.search([("chart_template", "=", "bf"), ("name", "=", "EPASIO")], limit=1)
         or Company.search([("chart_template", "=", "bf")], limit=1))
if not cible:
    if company.name in NOMS_PAR_DEFAUT and not env["account.move"].search_count([("company_id", "=", company.id)]):
        cible = company
    else:
        cible = Company.create({"name": "EPASIO", "country_id": BF.id, "city": "Ouagadougou"})
        log("Société EPASIO créée (la société « %s » est déjà utilisée)." % company.name)
    log("Installation du plan comptable Burkina Faso (SYSCOHADA) pour « %s »…" % cible.name)
    cible.country_id = BF
    env["account.chart.template"].with_company(cible).try_loading("bf", cible, install_demo=False)
    if cible.chart_template != "bf":
        raise SystemExit(
            "Odoo n'a pas pu installer le plan Burkina Faso sur « %s » (plan actuel : %s). "
            "Créez une nouvelle société dans Paramètres > Sociétés avec le pays Burkina Faso, "
            "puis relancez le script." % (cible.name, cible.chart_template))

# Une autre société s'appelle déjà EPASIO sans le plan BF (essai précédent) : on la renomme.
for autre in Company.search([("name", "=", "EPASIO"), ("id", "!=", cible.id)]):
    autre.name = "Essai sans TVA (à ignorer)"
    log("Ancienne société « EPASIO » sans plan Burkina Faso renommée « Essai sans TVA (à ignorer) ».")
if cible.name != "EPASIO" and cible.name in NOMS_PAR_DEFAUT:
    log("Société « %s » renommée EPASIO." % cible.name)
    cible.name = "EPASIO"

env.user.sudo().write({"company_ids": [Command.link(cible.id)]})
company = cible
env = env(context=dict(env.context, allowed_company_ids=[cible.id]))
log("Société utilisée : %s (plan %s, devise %s)" % (company.name, company.chart_template, company.currency_id.name))

chart = env["account.chart.template"].with_company(company)


def tax(xmlid):
    return chart.ref(xmlid, raise_if_not_found=False) or env["account.tax"]


TVA_VENTE_18 = tax("tva_sale_18")
TVA_ACHAT_18 = tax("tva_purchase_18")
if not (TVA_VENTE_18 and TVA_ACHAT_18):
    raise SystemExit("TVA 18 %% introuvable dans la société %s : arrêt pour ne pas créer de factures sans TVA."
                     % company.name)

UOM_HEURE = env.ref("uom.product_uom_hour")
UOM_JOUR = env.ref("uom.product_uom_day")
UOM_UNITE = env.ref("uom.product_uom_unit")


def fcfa(x):
    return f"{x:,.0f}".replace(",", " ")


def get_or_create(model, domain, vals, label=None):
    if "company_id" in env[model]._fields:
        domain = domain + [("company_id", "in", [company.id, False])]
    rec = env[model].search(domain, limit=1)
    if rec:
        return rec, False
    rec = env[model].create(vals)
    if label:
        log("  + %s" % label)
    return rec, True


# ---------------------------------------------------------------------------
# 1. Comptabilité analytique : sites et activités
# ---------------------------------------------------------------------------
log("\n1. Analytique")
plan_sites, _ = get_or_create("account.analytic.plan", [("name", "=", "Sites")], {"name": "Sites"}, "Plan Sites")
plan_act, _ = get_or_create("account.analytic.plan", [("name", "=", "Activités")], {"name": "Activités"}, "Plan Activités")

SITES = ["Wona", "Bagassi", "Manga", "Houndé", "Bureau"]                       # Caisse.xlsx
ACTIVITES = ["UG DANGOUNA", "WONA UG", "SIOU UG", "USINE",                      # zones (facture SEMAFO)
             "Mining", "Mining ADT", "TSF", "Rock Buttress", "TDRT", "Tour à lumière"]  # rapport financier
site = {}
for n in SITES:
    site[n], _ = get_or_create("account.analytic.account", [("name", "=", n), ("plan_id", "=", plan_sites.id)],
                               {"name": n, "plan_id": plan_sites.id, "company_id": company.id}, "Site %s" % n)
act = {}
for n in ACTIVITES:
    act[n], _ = get_or_create("account.analytic.account", [("name", "=", n), ("plan_id", "=", plan_act.id)],
                              {"name": n, "plan_id": plan_act.id, "company_id": company.id}, "Activité %s" % n)


def analytique(site_name, act_name=None):
    ids = [str(site[site_name].id)]
    if act_name:
        ids.append(str(act[act_name].id))
    return {",".join(ids): 100}


# ---------------------------------------------------------------------------
# 2. Fiscalité : fournisseurs non assujettis à la TVA
# ---------------------------------------------------------------------------
log("\n2. Position fiscale")
fp_non_assujetti, created = get_or_create(
    "account.fiscal.position",
    [("name", "=", "Fournisseur non assujetti à la TVA"), ("company_id", "=", company.id)],
    {"name": "Fournisseur non assujetti à la TVA", "company_id": company.id,
     "note": "<p>Fournisseur non soumis à la TVA : la TVA 18 % d'achat est remplacée par 0 %.</p>"},
    "Position fiscale « Fournisseur non assujetti à la TVA »")
if created and TVA_ACHAT_18:
    env["account.tax"].create({
        "name": "TVA 0 % (fournisseur non assujetti)",
        "amount": 0.0, "type_tax_use": "purchase", "company_id": company.id,
        "tax_group_id": TVA_ACHAT_18.tax_group_id.id,
        "fiscal_position_ids": [Command.link(fp_non_assujetti.id)],
        "original_tax_ids": [Command.link(TVA_ACHAT_18.id)],
    })
    log("  + Taxe « TVA 0 % (fournisseur non assujetti) » remplaçant la TVA 18 % d'achat")

# ---------------------------------------------------------------------------
# 3. Client
# ---------------------------------------------------------------------------
log("\n3. Client")
bf = env.ref("base.bf")
semafo, _ = get_or_create("res.partner", [("name", "=", "SEMAFO BURKINA FASO SA")], {
    "name": "SEMAFO BURKINA FASO SA", "is_company": True,
    "street": "Ouaga 2000, Zone A, Secteur 54 Section B Lot 35 Parcelle 9",
    "street2": "06 BP 9214 Ouagadougou 06", "city": "Ouagadougou", "country_id": bf.id,
    "phone": "+226 25 37 59 44",
    "comment": "<p>N° RCCM : BF OUA 2020M11403<br/>N° IFU : 00009763S<br/>"
               "Division fiscale : DGE<br/>Régime d'imposition : RN-DF</p>",
    "customer_rank": 1,
}, "SEMAFO BURKINA FASO SA")
if "company_registry" in semafo._fields and not semafo.company_registry:
    semafo.company_registry = "BF OUA 2020M11403"
if not semafo.vat:
    try:
        with env.cr.savepoint():
            semafo.vat = "00009763S"
    except Exception:
        log("  ! IFU non accepté dans le champ N° TVA : conservé dans les notes du contact")

# ---------------------------------------------------------------------------
# 4. Fournisseurs (+ banques)
# ---------------------------------------------------------------------------
log("\n4. Fournisseurs")
# nom, banque, n° de compte, assujetti TVA (None = inconnu), catégorie
FOURNISSEURS = [
    # --- Paiement.xlsx (prestataires et loueurs d'engins) ---
    ("BZ Cleaning", "BCB", "50114464101", True, "Prestataire"),
    ("Nerwaya Transport Logistics", "ECOBANK", "170453123001", None, "Prestataire"),
    ("Don Maike", "ECOBANK", "117152791900159", True, "Prestataire"),
    ("Gout d'Afrique", None, None, False, "Restauration"),
    ("EOKF", "ECOBANK", "170900796001", True, "Prestataire"),
    ("GGK Group", None, None, False, "Prestataire"),
    ("DONKINO BTP SARL", "WBI", "000 105981701 55", True, "Prestataire"),
    ("GTPB", None, None, False, "Prestataire"),
    ("Wendtoin", "Coris Bank", "040876024101 56", False, "Prestataire"),
    ("Entreprise Sombe", None, None, False, "Prestataire"),
    ("EJF", None, None, True, "Prestataire"),
    ("Sourougou Salifou", None, None, False, "Loueur d'engins"),
    ("Boulangerie Matene Yedan", None, None, False, "Loueur d'engins"),
    ("Lalalé et Frère", None, None, False, "Loueur d'engins"),
    ("Hassan Nitiema", None, None, False, "Loueur d'engins"),
    ("RAMDE", None, None, False, "Loueur d'engins"),
    ("Soludar", None, None, True, "Prestataire"),
    ("Athena Space", None, None, True, "Prestataire"),
    ("Wokevoin Bus", None, None, True, "Transport du personnel"),
    # --- Rapport financier (fournisseurs à payer) ---
    ("Sahel Innova Plus", None, None, None, "Loueur d'engins"),
    ("Dailiz Transport", None, None, None, "Loueur d'engins"),
    ("LTL", None, None, None, "Prestataire"),
    ("Central des Affaires", None, None, None, "Prestataire"),
    ("Fluiconecto", None, None, None, "Prestataire"),
    ("Loro Tongo", None, None, None, "Prestataire"),
    ("G.Z Services", None, None, None, "Fournisseur de pièces"),
    # --- Points de factures fournisseur de pièces ---
    ("Construction Métallique Wend-Toumdé", None, None, None, "Fournisseur de pièces"),
    ("Osher Group", None, None, None, "Fournisseur de pièces"),
    ("Maintenance Solution", None, None, None, "Fournisseur de pièces"),
    ("Palais des Jantes", None, None, None, "Fournisseur de pièces"),
    ("Tans OTF", None, None, None, "Fournisseur de pièces"),
    ("Auto Master", None, None, None, "Fournisseur de pièces"),
    ("All Service Africa", None, None, None, "Fournisseur de pièces"),
    ("Kon Tass Business", None, None, None, "Fournisseur de pièces"),
    ("ICMG", None, None, None, "Fournisseur de pièces"),
    ("Ouanga Ablassé", None, None, None, "Fournisseur de pièces"),
    ("2S Caterpillar", None, None, None, "Fournisseur de pièces"),
    ("SFAE", None, None, None, "Fournisseur de pièces"),
    ("Yatenga Informatique", None, None, None, "Fournisseur de pièces"),
    ("Arouneson Global Service", None, None, None, "Fournisseur de pièces"),
    ("Afrix Pro", None, None, None, "Fournisseur de pièces"),
]
categories = {}
fournisseur = {}
for nom, banque, compte, assujetti, cat in FOURNISSEURS:
    if cat not in categories:
        categories[cat], _ = get_or_create("res.partner.category", [("name", "=", cat)], {"name": cat})
    vals = {"name": nom, "is_company": True, "country_id": bf.id, "supplier_rank": 1,
            "category_id": [Command.link(categories[cat].id)]}
    if assujetti is False:
        vals["property_account_position_id"] = fp_non_assujetti.id
    if assujetti is None:
        vals["comment"] = "<p>Assujettissement à la TVA à confirmer.</p>"
    p, _ = get_or_create("res.partner", [("name", "=ilike", nom)], vals, nom)
    fournisseur[nom] = p
    if banque and compte:
        if "account_number" in env["res.partner.bank"]._fields:          # Odoo 20
            get_or_create("res.partner.bank", [("account_number", "=", compte), ("partner_id", "=", p.id)],
                          {"account_number": compte, "bank_name": banque, "partner_id": p.id},
                          "  RIB %s %s" % (banque, compte))
        else:                                                             # Odoo 19
            bank, _ = get_or_create("res.bank", [("name", "=", banque)], {"name": banque, "country": bf.id})
            get_or_create("res.partner.bank", [("acc_number", "=", compte), ("partner_id", "=", p.id)],
                          {"acc_number": compte, "bank_id": bank.id, "partner_id": p.id},
                          "  RIB %s %s" % (banque, compte))

# ---------------------------------------------------------------------------
# 5. Articles (services de location, achats, retenues)
# ---------------------------------------------------------------------------
log("\n5. Articles")
ARTICLES_VENTE = [  # (nom, unité)
    ("Location Dumper articulé (ADT)", UOM_HEURE),
    ("Location Excavatrice", UOM_HEURE),
    ("Location Niveleuse (grader)", UOM_HEURE),
    ("Location Chargeuse sur pneus", UOM_HEURE),
    ("Location Camion benne", UOM_HEURE),
    ("Location Bulldozer", UOM_HEURE),
    ("Location Pelle hydraulique", UOM_HEURE),
    ("Location Citerne à eau", UOM_HEURE),
    ("Location Citerne à gasoil", UOM_HEURE),
    ("Location Compacteur", UOM_HEURE),
    ("Location Tour d'éclairage", UOM_JOUR),
    ("Flagman / Spotter", UOM_JOUR),
    ("Mobilisation d'engin", UOM_UNITE),
]
article = {}
for nom, uom in ARTICLES_VENTE:
    vals = {"name": nom, "type": "service", "uom_id": uom.id, "sale_ok": True, "purchase_ok": True,
            "invoice_policy": "delivery", "purchase_method": "receive"}
    if TVA_VENTE_18:
        vals["taxes_id"] = [Command.set(TVA_VENTE_18.ids)]
    if TVA_ACHAT_18:
        vals["supplier_taxes_id"] = [Command.set(TVA_ACHAT_18.ids)]
    tmpl, cree = get_or_create("product.template", [("name", "=", nom)], vals, nom)
    if not cree:   # article commun déjà existant : on ajoute les taxes de cette société
        tmpl.write({"taxes_id": [Command.link(TVA_VENTE_18.id)], "supplier_taxes_id": [Command.link(TVA_ACHAT_18.id)]})
    article[nom] = tmpl.product_variant_id

ARTICLES_ACHAT = ["Pièces de rechange", "Pneus", "EPI", "Huile et lubrifiants", "Réparation et soudure",
                  "Matériel informatique", "Location d'engins (sous-traitant)", "Prestation de service",
                  "Retenue : repas opérateurs", "Retenue : carburant", "Retenue : pièces",
                  "Retenue : dépenses imputées"]
for nom in ARTICLES_ACHAT:
    vals = {"name": nom, "type": "service" if not nom.startswith(("Pièces", "Pneus", "EPI", "Huile", "Matériel"))
            else "consu", "sale_ok": False, "purchase_ok": True, "purchase_method": "receive"}
    if nom == "Location d'engins (sous-traitant)":
        vals["uom_id"] = UOM_HEURE.id          # heures : les relevés alimentent la quantité reçue
    if TVA_ACHAT_18:
        vals["supplier_taxes_id"] = [Command.set(TVA_ACHAT_18.ids)]
    tmpl, cree = get_or_create("product.template", [("name", "=", nom)], vals, nom)
    if not cree:
        tmpl.write({"supplier_taxes_id": [Command.link(TVA_ACHAT_18.id)]})
    article[nom] = tmpl.product_variant_id

# ---------------------------------------------------------------------------
# 6. Engins (Maintenance > Équipements)
# ---------------------------------------------------------------------------
log("\n6. Engins")
CAT = {}
for nom in ["Dumper articulé (ADT)", "Excavatrice", "Niveleuse", "Chargeuse", "Camion benne", "Bulldozer",
            "Pelle hydraulique", "Citerne", "Compacteur", "Tour d'éclairage"]:
    CAT[nom], _ = get_or_create("maintenance.equipment.category", [("name", "=", nom)], {"name": nom})

ENGINS = [  # (code, catégorie, modèle, propriétaire (None = EPASIO), autres noms trouvés dans les fichiers)
    ("DT-02-EP", "Dumper articulé (ADT)", "CAT 745 C", None, "DT02-EPASIO"),
    ("DT-03-EP", "Dumper articulé (ADT)", "", None, "DT03-EPASIO"),
    ("DT-04-EP", "Dumper articulé (ADT)", "", None, "DT04-EPASIO"),
    ("DT-05-EP", "Dumper articulé (ADT)", "", None, "DT05-EPASIO"),
    ("DT-06-EP", "Dumper articulé (ADT)", "", None, ""),
    ("DT-07-EP", "Dumper articulé (ADT)", "", None, ""),
    ("EX-01-EP", "Excavatrice", "CAT", None, "EXCAVATOR CAT 01 EP"),
    ("EX-03-RB-EP", "Excavatrice", "CAT", None, "EXCAVATOR CAT 03 RB"),
    ("EX-05-EP", "Excavatrice", "CAT", None, "EXCAVATOR CAT 05 EP"),
    ("EX-06-EP", "Excavatrice", "CAT", None, "EXCAVATOR CAT 06 EP"),
    ("GR-04-EP", "Niveleuse", "GRADER CAT", None, "GRADER GR CAT 04 EP ; GR04-EPASIO"),
    ("NIVELEUSE 140 H", "Niveleuse", "140 H", None, ""),
    ("WL-02-EP", "Chargeuse", "", None, "WHELL LOADER 02 EP"),
    ("WL-03-EP", "Chargeuse", "", None, "WHELL LOADER 03 EP"),
    ("WL-04-EP", "Chargeuse", "", None, "WHELL LOADER 04 EP"),
    ("WL-05-EP", "Chargeuse", "", None, "WHELL LOADER 05 EP"),
    ("WL-06-EP", "Chargeuse", "", None, ""),
    ("CHARGEUSE 966 CAT", "Chargeuse", "CAT 966", None, "LD01-EPASIO ?"),
    ("DZ-07-EP", "Bulldozer", "", None, "DOZER 07 EP ; DZ06-EPASIO ?"),
    ("PELLE PC 345", "Pelle hydraulique", "CAT PC 345", None, "P02-EPASIO ?"),
    ("PELLE PC 349", "Pelle hydraulique", "CAT PC 349", None, "P03-EPASIO ?"),
    ("LP-01", "Tour d'éclairage", "", None, "LIGHT POWER 01"),
    ("LP-02", "Tour d'éclairage", "", None, "LIGHT POWER 02 ; LP02-EPASIO"),
]
ENGINS += [("BULL D8R CAT %02d" % i, "Bulldozer", "CAT D8R", None, "") for i in range(1, 8)]
PROPRIO_CAMIONS = {19: "RAMDE", 20: "Sourougou Salifou", 21: "Sourougou Salifou", 22: "Lalalé et Frère",
                   23: "Hassan Nitiema", 24: "Dailiz Transport", 25: "Dailiz Transport", 26: "Dailiz Transport",
                   27: "Boulangerie Matene Yedan", 28: "Boulangerie Matene Yedan", 29: "Sahel Innova Plus"}
ENGINS += [("TT%02d" % i, "Camion benne", "SINOTRUCK", PROPRIO_CAMIONS.get(i), "TIPPER TRUCK %02d EP" % i)
           for i in range(1, 31)]
engin = {}
for code, cat, modele, proprio, alias in ENGINS:
    vals = {"name": code, "category_id": CAT[cat].id, "model": modele or False, "company_id": company.id}
    if proprio:
        vals["partner_id"] = fournisseur[proprio].id
    if alias:
        vals["note"] = "<p>Autres noms dans les fichiers Excel : %s</p>" % alias
    engin[code], _ = get_or_create("maintenance.equipment", [("name", "=", code)], vals,
                                   "%s%s" % (code, " (propriétaire : %s)" % proprio if proprio else ""))

# ---------------------------------------------------------------------------
# 7. Commande client = facture N°85/10/2026 (26/09 → 25/10/2026), puis facture brouillon
# ---------------------------------------------------------------------------
log("\n7. Commande et facture SEMAFO d'octobre 2026")
TYPE = {"DT": "Location Dumper articulé (ADT)", "EX": "Location Excavatrice", "GR": "Location Niveleuse (grader)",
        "WL": "Location Chargeuse sur pneus", "TT": "Location Camion benne"}
FACTURE_85 = [  # (activité, engin, quantité, prix unitaire) — lignes 2 à 42 de la facture
    ("SIOU UG", "GR-04-EP", 7, 69850), ("UG DANGOUNA", "DT-02-EP", 227, 126000),
    ("UG DANGOUNA", "DT-03-EP", 17, 120000), ("UG DANGOUNA", "DT-04-EP", 263, 120000),
    ("UG DANGOUNA", "DT-05-EP", 163, 111750), ("UG DANGOUNA", "DT-06-EP", 107, 126000),
    ("UG DANGOUNA", "DT-07-EP", 20, 126000), ("UG DANGOUNA", "EX-01-EP", 228, 115000),
    ("UG DANGOUNA", "GR-04-EP", 9, 69850), ("UG DANGOUNA", "WL-05-EP", 26, 99500),
    ("UG DANGOUNA", "WL-06-EP", 95, 127500), ("USINE", "WL-06-EP", 10, 127500),
    ("WONA UG", "DT-02-EP", 186, 126000), ("WONA UG", "DT-03-EP", 1, 120000),
    ("WONA UG", "DT-04-EP", 225, 120000), ("WONA UG", "DT-05-EP", 161, 111750),
    ("WONA UG", "DT-06-EP", 86, 126000), ("WONA UG", "DT-07-EP", 29, 126000),
    ("WONA UG", "EX-01-EP", 129, 115000), ("WONA UG", "EX-03-RB-EP", 111, 100000),
    ("WONA UG", "GR-04-EP", 42, 69850),
]
FACTURE_85 += [("WONA UG", "TT%02d" % n, q, 33000) for n, q in [
    (1, 34), (2, 37), (3, 56), (4, 188), (5, 276), (6, 152.5), (7, 35), (8, 252), (9, 86.5), (10, 225.5),
    (11, 102.5), (12, 181), (13, 164.5), (14, 243.5), (17, 42), (18, 72)]]
FACTURE_85 += [("WONA UG", "WL-04-EP", 80, 99500), ("WONA UG", "WL-05-EP", 96, 99500),
               ("WONA UG", "WL-06-EP", 79, 127500), ("WONA UG", "WL-02-EP", 278, 96000)]

ref_commande = "Location d'engins au mining – 26/09 au 25/10/2026"
so = env["sale.order"].search([("partner_id", "=", semafo.id), ("origin", "=", ref_commande),
                              ("company_id", "=", company.id)], limit=1)
if not so:
    lignes = [Command.create({
        "product_id": article["Mobilisation d'engin"].id, "name": "Mobilisation ADT",
        "product_uom_qty": 3, "price_unit": 1500000, "analytic_distribution": analytique("Wona")})]
    for activite, code, qte, pu in FACTURE_85:
        lignes.append(Command.create({
            "product_id": article[TYPE[code[:2]]].id,
            "name": "%s – %s" % (activite, code),
            "product_uom_qty": qte, "price_unit": pu,
            "analytic_distribution": analytique("Wona", activite)}))
    so = env["sale.order"].create({
        "partner_id": semafo.id, "origin": ref_commande, "date_order": date(2026, 10, 29),
        "client_order_ref": False, "order_line": lignes})
    so.action_confirm()
    for line in so.order_line:
        line.qty_delivered = line.product_uom_qty
    facture = so._create_invoices()
    facture.write({"invoice_date": date(2026, 10, 29),
                   "narration": "Reprise de la facture N° 85/10/2026/SEMAFO/EPASIO – période du 26/09 au 25/10/2026"})
    log("  + Commande %s (%d lignes) et facture brouillon : HT %s, TVA %s, TTC %s FCFA"
        % (so.name, len(so.order_line), fcfa(facture.amount_untaxed), fcfa(facture.amount_tax),
           fcfa(facture.amount_total)))

# ---------------------------------------------------------------------------
# 8. Factures clients de septembre (suivi des PO) — brouillons, montant HT global
# ---------------------------------------------------------------------------
log("\n8. Factures SEMAFO de septembre (suivi des PO)")
FACTURES_SEPT = [  # (ancien n°, date, montant HT, PO, activité)
    ("75/09/2026", date(2026, 9, 28), 105093450, None, "Mining"),
    ("76/09/2026", date(2026, 9, 28), 134452150, None, "Mining"),
    ("77/09/2026", date(2026, 9, 28), 188760150, "41196582", "Mining ADT"),
    ("82/09/2026", date(2026, 10, 3), 12400000, None, "Tour à lumière"),
    ("83/09/2026", date(2026, 10, 5), 129990600, None, "Rock Buttress"),
    ("84/09/2026", date(2026, 10, 5), 144672775, None, "TSF"),
]
for ancien, d, ht, po, activite in FACTURES_SEPT:
    origine = "Facture %s" % ancien
    if env["account.move"].search_count([("invoice_origin", "=", origine), ("company_id", "=", company.id)]):
        continue
    env["account.move"].create({
        "move_type": "out_invoice", "partner_id": semafo.id, "invoice_date": d, "invoice_origin": origine,
        "ref": po or False,
        "invoice_line_ids": [Command.create({
            "name": "Location d'engins – %s – septembre 2026 (reprise %s)" % (activite, ancien),
            "quantity": 1, "price_unit": ht,
            "tax_ids": [Command.set(TVA_VENTE_18.ids)] if TVA_VENTE_18 else [],
            "analytic_distribution": analytique("Wona", activite)})],
    })
    log("  + %s : %s FCFA HT – %s" % (origine, fcfa(ht), "PO %s" % po if po else "en attente de PO"))

# ---------------------------------------------------------------------------
# 9. Factures fournisseurs de pièces non payées (au 20/11/2026) — brouillons
# ---------------------------------------------------------------------------
log("\n9. Factures fournisseurs de pièces non payées")
PIECES = [  # (date, fournisseur, description, montant, échéance)
    (date(2026, 7, 15), "Construction Métallique Wend-Toumdé", "Transformation de citerne à eau", 800000, date(2026, 8, 14)),
    (date(2026, 8, 25), "Osher Group", "Achat de pièces de rechange", 555000, date(2026, 9, 24)),
    (date(2026, 8, 28), "Maintenance Solution", "Achat de tour à lumière et de chenille", 18594335, date(2026, 9, 27)),
    (date(2026, 9, 7), "Palais des Jantes", "Achat de pneus", 820000, date(2026, 10, 6)),
    (date(2026, 9, 16), "Tans OTF", "Achat de pneus", 5550000, date(2026, 10, 15)),
    (date(2026, 9, 19), "Auto Master", "Achat de pièces de rechange", 6875000, date(2026, 10, 18)),
    (date(2026, 9, 23), "All Service Africa", "Achat de pièces de rechange", 639500, date(2026, 10, 22)),
    (date(2026, 9, 25), "Kon Tass Business", "Achat de pneus", 11370000, date(2026, 10, 24)),
    (date(2026, 9, 28), "Osher Group", "Achat de pièces de rechange", 613000, date(2026, 10, 27)),
    (date(2026, 9, 28), "Osher Group", "Achat de pièces de rechange", 613500, date(2026, 10, 27)),
    (date(2026, 9, 28), "ICMG", "Soudure", 350000, date(2026, 10, 27)),
    (date(2026, 9, 30), "Ouanga Ablassé", "Achat d'EPI", 440000, date(2026, 10, 29)),
    (date(2026, 9, 30), "2S Caterpillar", "Achat de pièces de rechange", 3680000, date(2026, 10, 29)),
    (date(2026, 10, 7), "Osher Group", "Achat de pièces de rechange", 440000, date(2026, 11, 6)),
    (date(2026, 10, 12), "SFAE", "Réparation de climatisation", 2022000, date(2026, 11, 11)),
    (date(2026, 10, 15), "Osher Group", "Achat de pièces de rechange", 510000, date(2026, 11, 14)),
    (date(2026, 10, 21), "Osher Group", "Achat de pièces de rechange", 1070000, date(2026, 11, 20)),
    (date(2026, 10, 22), "Yatenga Informatique", "Achat d'ordinateurs", 800000, date(2026, 11, 21)),
    (date(2026, 10, 28), "SFAE", "Réparation de climatisation", 2739000, date(2026, 11, 27)),
    (date(2026, 10, 29), "Kon Tass Business", "Achat de pneus", 2044000, date(2026, 11, 28)),
    (date(2026, 10, 31), "Arouneson Global Service", "Achat de radio et EPI", 1307500, date(2026, 11, 30)),
    (date(2026, 11, 3), "SFAE", "Réparation de climatisation", 740000, date(2026, 12, 2)),
    (date(2026, 11, 3), "Afrix Pro", "Achat de pneus", 8235000, date(2026, 12, 2)),
    (date(2026, 11, 4), "Ouanga Ablassé", "Achat de pièces de rechange", 851900, date(2026, 12, 3)),
]


def article_pour(desc):
    d = desc.lower()
    if "pneu" in d:
        return article["Pneus"]
    if "epi" in d:
        return article["EPI"]
    if "ordinateur" in d:
        return article["Matériel informatique"]
    if "soudure" in d or "réparation" in d or "transformation" in d:
        return article["Réparation et soudure"]
    return article["Pièces de rechange"]


total_pieces = nb_pieces = 0
for d, nom, desc, montant, echeance in PIECES:
    p = fournisseur[nom]
    ref = "%s – %s – %s FCFA" % (desc, d.strftime("%d/%m/%Y"), fcfa(montant))
    if env["account.move"].search_count([("partner_id", "=", p.id), ("ref", "=", ref), ("move_type", "=", "in_invoice"),
                                         ("company_id", "=", company.id)]):
        continue
    env["account.move"].create({
        "move_type": "in_invoice", "partner_id": p.id, "invoice_date": d, "invoice_date_due": echeance, "ref": ref,
        "invoice_line_ids": [Command.create({
            "product_id": article_pour(desc).id, "name": desc, "quantity": 1, "price_unit": montant,
            "tax_ids": [], "analytic_distribution": analytique("Wona")})],
    })
    total_pieces += montant
    nb_pieces += 1
log("  + %d factures créées, total %s FCFA (fichier : 24 factures, 71 659 735)" % (nb_pieces, fcfa(total_pieces)))

# ---------------------------------------------------------------------------
# 10. Factures des prestataires et loueurs (Paiement.xlsx) + retenues (dépenses imputées)
# ---------------------------------------------------------------------------
log("\n10. Factures prestataires / loueurs à payer (Paiement.xlsx)")
PAIEMENTS = [  # (fournisseur, montant HT, dépenses imputées, avance à couper, TVA dans le fichier)
    ("BZ Cleaning", 2100000, 119000, 0, 378000), ("Nerwaya Transport Logistics", 3970000, 0, 0, 26500),
    ("Don Maike", 2015000, 57000, 0, 362700), ("Gout d'Afrique", 7204000, 100000, 0, 0),
    ("EOKF", 5057500, 57000, 0, 910350), ("GGK Group", 1395000, 0, 0, 0),
    ("DONKINO BTP SARL", 7310000, 710000, 0, 1315800), ("GTPB", 13020000, 575000, 0, 0),
    ("Wendtoin", 3100000, 5752500, 7500000, 0), ("Entreprise Sombe", 450000, 0, 0, 0),
    ("EJF", 1665000, 170500, 0, 299700), ("Sourougou Salifou", 3575000, 67000, 0, 0),
    ("Boulangerie Matene Yedan", 110000, 623500, 0, 0), ("Lalalé et Frère", 1155000, 197000, 0, 0),
    ("Hassan Nitiema", 1100000, 211000, 0, 0), ("RAMDE", 1232000, 754000, 0, 0),
    ("Soludar", 1560000, 488000, 0, 280800), ("Athena Space", 1500000, 780000, 0, 270000),
    ("Wokevoin Bus", 1200000, 0, 0, 216000),
]
LOUEURS = {"Sourougou Salifou", "Boulangerie Matene Yedan", "Lalalé et Frère", "Hassan Nitiema", "RAMDE"}
for nom, ht, depenses, avance, tva_fichier in PAIEMENTS:
    p = fournisseur[nom]
    ref = "Paiement.xlsx – %s" % nom
    if env["account.move"].search_count([("partner_id", "=", p.id), ("ref", "=", ref),
                                         ("company_id", "=", company.id)]):
        continue
    prod = article["Location d'engins (sous-traitant)"] if nom in LOUEURS else article["Prestation de service"]
    taxes = TVA_ACHAT_18 if (tva_fichier and abs(tva_fichier - ht * 0.18) < 1) else env["account.tax"]
    env["account.move"].create({
        "move_type": "in_invoice", "partner_id": p.id, "ref": ref,
        "invoice_line_ids": [Command.create({
            "product_id": prod.id, "name": prod.name, "quantity": 1, "price_unit": ht,
            "tax_ids": [Command.set(taxes.ids)], "analytic_distribution": analytique("Wona")})],
    })
    detail = "TVA 18 %" if taxes else ("sans TVA" if not tva_fichier else "TVA du fichier (%s) à vérifier" % fcfa(tva_fichier))
    if depenses:
        env["account.move"].create({
            "move_type": "in_refund", "partner_id": p.id, "ref": "Retenues (dépenses imputées) – %s" % nom,
            "invoice_line_ids": [Command.create({
                "product_id": article["Retenue : dépenses imputées"].id,
                "name": "Dépenses imputées (repas, carburant, pièces…) – détail à reprendre",
                "quantity": 1, "price_unit": depenses, "tax_ids": []})],
        })
        detail += ", avoir de retenues %s" % fcfa(depenses)
    if avance:
        detail += ", AVANCE de %s à lettrer (paiement d'avance à saisir)" % fcfa(avance)
    log("  + %s : %s HT (%s)" % (nom, fcfa(ht), detail))

# ---------------------------------------------------------------------------
log("\nTerminé. Factures créées en brouillon : vérifiez-les avant de les valider.")
log("Non repris (à saisir) : soldes d'ouverture (caisse, banque), retenue à la source 5 % "
    "(module Withholding Tax à configurer), avance Wendtoin, engins sans code (citernes, compacteurs, Sinotruck TSF).")
if DRY_RUN:
    env.cr.rollback()
    print("DRY_RUN : rien n'a été enregistré.")
else:
    env.cr.commit()
    print("Données enregistrées.")
