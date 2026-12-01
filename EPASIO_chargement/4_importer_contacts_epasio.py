# -*- coding: utf-8 -*-
"""
Import des contacts EPASIO dans Odoo 19 : le client SEMAFO et 41 fournisseurs (avec RIB et catégories).
Sources : facture N°85/10/2026, Paiement.xlsx, Points de factures fournisseur de pièces, rapport financier.

À lancer dans le SHELL Odoo.sh :
    cd ~
    odoo-bin shell < importer_contacts_epasio.py

Ne crée que ce qui manque (recherche par nom) : peut être relancé sans doublon.
"""
from odoo import Command

company = env["res.company"].search([("name", "=", "EPASIO")], limit=1) or env.company
env = env(context=dict(env.context, allowed_company_ids=company.ids, tracking_disable=True))
print("Société utilisée :", company.name)
bf = env.ref("base.bf")
Partner = env["res.partner"]
a_compta = "supplier_rank" in Partner._fields
fp_non_assujetti = (env["account.fiscal.position"].search(
    [("name", "=", "Fournisseur non assujetti à la TVA"), ("company_id", "=", company.id)], limit=1)
    if "account.fiscal.position" in env else None)
crees = {"clients": 0, "fournisseurs": 0, "rib": 0}

# ---------------------------------------------------------------- Client
vals = {
    "name": "SEMAFO BURKINA FASO SA", "is_company": True,
    "street": "Ouaga 2000, Zone A, Secteur 54 Section B Lot 35 Parcelle 9",
    "street2": "06 BP 9214 Ouagadougou 06", "city": "Ouagadougou", "country_id": bf.id,
    "phone": "+226 25 37 59 44",
    "comment": "<p>N° RCCM : BF OUA 2020M11403<br/>N° IFU : 00009763S<br/>"
               "Division fiscale : DGE<br/>Régime d'imposition : RN-DF</p>",
}
for champ, valeur in (("company_registry", "BF OUA 2020M11403"), ("epasio_division_fiscale", "DGE"),
                      ("epasio_regime_imposition", "RN-DF"), ("customer_rank", 1)):
    if champ in Partner._fields:
        vals[champ] = valeur
semafo = Partner.search([("name", "=ilike", "SEMAFO BURKINA FASO SA")], limit=1)
if not semafo:
    semafo = Partner.create(vals)
    crees["clients"] += 1
    print("  + Client SEMAFO BURKINA FASO SA")
    try:
        with env.cr.savepoint():
            semafo.vat = "00009763S"
    except Exception:
        print("  ! IFU conservé dans les notes du contact")

# ---------------------------------------------------------------- Fournisseurs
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

categorie = {}
for nom, banque, compte, assujetti, cat in FOURNISSEURS:
    if cat not in categorie:
        categorie[cat] = (env["res.partner.category"].search([("name", "=", cat)], limit=1)
                          or env["res.partner.category"].create({"name": cat}))
    p = Partner.search([("name", "=ilike", nom)], limit=1)
    if not p:
        vals = {"name": nom, "is_company": True, "country_id": bf.id,
                "category_id": [Command.link(categorie[cat].id)]}
        if a_compta:
            vals["supplier_rank"] = 1
        if assujetti is None:
            vals["comment"] = "<p>Assujettissement à la TVA à confirmer.</p>"
        p = Partner.create(vals)
        crees["fournisseurs"] += 1
        print("  + %s (%s)" % (nom, cat))
    if assujetti is False and fp_non_assujetti and not p.with_company(company).property_account_position_id:
        p.with_company(company).property_account_position_id = fp_non_assujetti
    if banque and compte:
        Bank = env["res.partner.bank"]
        if "account_number" in Bank._fields:                       # Odoo 20
            existe = Bank.search_count([("account_number", "=", compte), ("partner_id", "=", p.id)])
            vals_rib = {"account_number": compte, "bank_name": banque, "partner_id": p.id}
        else:                                                        # Odoo 19
            existe = Bank.search_count([("acc_number", "=", compte), ("partner_id", "=", p.id)])
            bank = (env["res.bank"].search([("name", "=", banque)], limit=1)
                    or env["res.bank"].create({"name": banque, "country": bf.id}))
            vals_rib = {"acc_number": compte, "bank_id": bank.id, "partner_id": p.id}
        if not existe:
            Bank.create(vals_rib)
            crees["rib"] += 1
            print("    RIB %s %s" % (banque, compte))

print("\nCréés : %(clients)d client(s), %(fournisseurs)d fournisseur(s), %(rib)d RIB." % crees)
if not fp_non_assujetti:
    print("Position fiscale « Fournisseur non assujetti à la TVA » absente : à affecter plus tard "
          "aux fournisseurs non assujettis (lancer charger_donnees_epasio.py ou la créer à la main).")
env.cr.commit()
print("Contacts enregistrés.")
