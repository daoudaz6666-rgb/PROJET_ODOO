# -*- coding: utf-8 -*-
"""
17 - Vérification complète de la base avant de la confier aux utilisateurs (ou avant la production).

Ne modifie rien. Affiche une ligne par contrôle : OK, ATTENTION (à regarder) ou MANQUE (à corriger),
puis un bilan. À lancer après le chargement, en développement comme en production :

    odoo-bin shell < 17_verification.py 2>&1 | grep -v " INFO "
"""
company = env["res.company"].search([("name", "=", "EPASIO")], limit=1)
env = env(context=dict(env.context, allowed_company_ids=company.ids)) if company else env
bilan = {"OK": 0, "ATTENTION": 0, "MANQUE": 0}


def ligne(etat, texte):
    bilan[etat] += 1
    print("  %-9s %s" % (etat, texte))


def controle(condition, texte, si_non="MANQUE"):
    ligne("OK" if condition else si_non, texte)


def fcfa(x):
    return "{:,.0f}".format(x or 0).replace(",", " ")


def nb(modele, domaine=None):
    return env[modele].search_count(domaine or []) if modele in env else 0


print("\n1. Société et comptabilité")
controle(bool(company), "Société EPASIO présente")
if company:
    controle(company.chart_template == "bf", "Plan comptable SYSCOHADA du Burkina (bf) : %s" % company.chart_template)
    controle(company.currency_id.name == "XOF", "Devise XOF : %s" % company.currency_id.name)
    tva = env["account.chart.template"].with_company(company).ref("tva_sale_18", raise_if_not_found=False)
    controle(bool(tva), "TVA de vente 18 %")
    if tva:
        controle(not tva.price_include, "TVA hors taxes (prix HT + 18 %)")
    controle(bool(company.vat) and "%" not in (company.vat or ""), "IFU renseigné sur la société : %s" % (company.vat or "vide"), "ATTENTION")
    controle(bool(company.company_registry), "RCCM renseigné : %s" % (company.company_registry or "vide"), "ATTENTION")
    controle(bool(company.street) and "Secteur 54" not in (company.street or ""), "Adresse d'EPASIO : %s" % (company.street or "vide"), "ATTENTION")
    if "epasio_prix_carburant" in company._fields:
        controle(company.epasio_prix_carburant > 0, "Prix du carburant : %s FCFA/L" % fcfa(company.epasio_prix_carburant), "ATTENTION")

print("\n2. Modules")
for nom, version in [("epasio_complements", "19.0.1.2.0"), ("epasio_magasin", "19.0.1.1.0"), ("l10n_bf", None),
                     ("sale_management", None), ("purchase", None), ("stock", None), ("maintenance", None),
                     ("project", None), ("hr_holidays", None), ("hr_recruitment", None), ("approvals", None)]:
    m = env["ir.module.module"].search([("name", "=", nom)], limit=1)
    ok = m.state == "installed" and (not version or (m.latest_version or "").endswith(version.split(".", 2)[-1]))
    controle(ok, "%-20s %s %s" % (nom, m.state or "absent", m.latest_version or ""), "MANQUE" if nom != "approvals" else "ATTENTION")
lang = env["res.lang"].search([("code", "=", "fr_FR"), ("active", "=", True)])
controle(bool(lang) and env.user.lang == "fr_FR", "Français (France) installé et utilisé", "ATTENTION")

print("\n3. Données de base")
controle(nb("maintenance.equipment") >= 70, "Engins : %d (70 attendus au minimum)" % nb("maintenance.equipment"))
sans_prix = env["maintenance.equipment"].search([("epasio_tarif_vente", "=", 0), ("epasio_product_id", "!=", False)]) \
    if "epasio_tarif_vente" in env["maintenance.equipment"]._fields else []
controle(not sans_prix, "Engins loués sans prix de l'heure : %d %s" % (len(sans_prix), ", ".join(sans_prix[:5].mapped("name")) if sans_prix else ""), "ATTENTION")
fournisseurs = env["res.partner"].search([("supplier_rank", ">", 0), ("is_company", "=", True)])
controle(len(fournisseurs) >= 41, "Fournisseurs : %d" % len(fournisseurs))
sans_45 = fournisseurs.with_company(company).filtered(lambda p: not p.property_supplier_payment_term_id) if company else fournisseurs
controle(not sans_45, "Fournisseurs sans condition de paiement : %d" % len(sans_45), "ATTENTION")
controle(nb("res.partner", [("name", "ilike", "SEMAFO")]) >= 1, "Client SEMAFO")
controle(nb("project.project", [("name", "in", ["Projet Wona", "Projet Bagassi", "Projet Manga", "Projet Houndé"])]) == 4, "4 projets EPASIO")
controle(nb("project.task", [("project_id.name", "like", "Projet ")]) >= 20, "Tâches récurrentes des projets : %d" % nb("project.task", [("project_id.name", "like", "Projet ")]), "ATTENTION")
controle(nb("sale.order.template") >= 6, "Modèles de devis : %d" % nb("sale.order.template"), "ATTENTION")
controle(nb("product.product", [("default_code", "=like", "MAG-%")]) >= 26, "Articles du magasin : %d" % nb("product.product", [("default_code", "=like", "MAG-%")]))

print("\n4. Factures et montants")
Move = env["account.move"]
f85 = Move.search([("narration", "like", "N° 85")], limit=1)
controle(f85 and round(f85.amount_total) == 449927274, "Facture N°85 : %s FCFA TTC (449 927 274 attendus)" % fcfa(f85.amount_total if f85 else 0))
sept = Move.search([("invoice_origin", "like", "/09/2026"), ("move_type", "=", "out_invoice")])
controle(round(sum(sept.mapped("amount_untaxed"))) == 715369125, "Factures de septembre : %s FCFA HT (715 369 125 attendus)" % fcfa(sum(sept.mapped("amount_untaxed"))))
caisse = env["account.bank.statement"].search([("name", "like", "Caisse mars 2026")], limit=1)
controle(caisse and round(sum(caisse.line_ids.mapped("amount"))) == 2368575, "Caisse de mars : solde %s FCFA (2 368 575 attendus)" % fcfa(sum(caisse.line_ids.mapped("amount")) if caisse else 0))
brouillons = Move.search_count([("state", "=", "draft"), ("move_type", "!=", "entry")])
ligne("ATTENTION" if brouillons else "OK", "Factures en brouillon à faire valider par le comptable : %d" % brouillons)

print("\n5. Réglages des services")
controle(nb("approval.category", [("name", "=", "Décaissement")]) == 1 if "approval.category" in env else False,
         "Approbation des décaissements", "ATTENTION")
if "approval.category" in env:
    cat = env["approval.category"].search([("name", "=", "Décaissement")], limit=1)
    if cat and "approver_ids" in cat._fields:
        admin = cat.approver_ids.user_id.filtered(lambda u: u == env.ref("base.user_admin"))
        controle(not admin, "Approbateur des décaissements = le DG (pas l'administrateur)", "ATTENTION")
controle(bool(env["ir.ui.menu"].search([("name", "=", "Direction"), ("parent_id", "=", False)])), "Application Direction")
controle(nb("hr.department", [("company_id", "=", company.id)]) >= 5 if company else False, "Départements RH : %d" % (nb("hr.department", [("company_id", "=", company.id)]) if company else 0), "ATTENTION")
utilisateurs = env["res.users"].search([("share", "=", False), ("id", "!=", env.ref("base.user_root").id)])
controle(len(utilisateurs) > 2, "Utilisateurs internes : %d (%s)" % (len(utilisateurs), ", ".join(utilisateurs[:6].mapped("name"))), "ATTENTION")

print("\n6. Données de test et de démonstration (à zéro en production)")
tests = nb("sale.order", [("client_order_ref", "like", "TEST")]) + nb("stock.picking", [("origin", "=", "TEST magasin")])
ligne("ATTENTION" if tests else "OK", "Données de test (TEST_1, TEST_2) : %d document(s)" % tests)
demo = env["ir.module.module"].search([("name", "=", "base")]).demo
ligne("ATTENTION" if demo else "OK", "Base %s données de démonstration d'Odoo" % ("avec" if demo else "sans"))

print("\nBilan : %d OK, %d ATTENTION, %d MANQUE" % (bilan["OK"], bilan["ATTENTION"], bilan["MANQUE"]))
print("MANQUE = à corriger avant d'utiliser la base ; ATTENTION = à regarder (normal en développement pour la partie 6).")
