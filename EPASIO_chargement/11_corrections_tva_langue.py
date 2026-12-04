# -*- coding: utf-8 -*-
"""
11 - Corrections : TVA hors taxes, langue française, fiche de la société EPASIO.

1. TVA : les prix d'EPASIO sont HORS TAXES. Si la société a été créée en « prix TTC », la TVA était
   prise DANS le prix (5 520 000 TTC au lieu de 5 520 000 HT + 18 %). Le script force les taxes
   en « hors taxes » et recalcule les devis, commandes et factures encore en brouillon.
2. Langue : installe le français (France) et le met pour les utilisateurs et les contacts,
   pour avoir les devis et factures en français (« Devis », « Heures », 6 600 000).
3. Fiche société : retire « 18% » écrit à la place du numéro IFU et l'adresse de SEMAFO
   recopiée dans l'adresse d'EPASIO. L'IFU et le RCCM restent à saisir (Paramètres > Sociétés).

    odoo-bin shell < 11_corrections_tva_langue.py
"""
company = env["res.company"].search([("name", "=", "EPASIO")], limit=1) or env.company
env = env(context=dict(env.context, allowed_company_ids=company.ids, tracking_disable=True))
print("Société utilisée :", company.name)

# ---------------------------------------------------------------- 1. TVA hors taxes
print("\n1. TVA")
print("  Réglage de la société : %s" % ("prix TTC" if company.account_price_include == "tax_included" else "prix HT"))
taxes = env["account.tax"].with_context(active_test=False).search([("company_id", "=", company.id)])
ttc = taxes.filtered("price_include")
if ttc:
    ttc.write({"price_include_override": "tax_excluded"})
    print("  %d taxe(s) passée(s) en hors taxes : %s" % (len(ttc), ", ".join(sorted(set(ttc.mapped("name"))))))
else:
    print("  Toutes les taxes sont déjà hors taxes.")

if ttc:
    so_lines = env["sale.order.line"].search([("order_id.company_id", "=", company.id),
                                              ("order_id.state", "in", ("draft", "sent")),
                                              ("tax_ids", "in", ttc.ids)])
    for l in so_lines:
        l.tax_ids = [(6, 0, l.tax_ids.ids)]
    po_lines = env["purchase.order.line"].search([("order_id.company_id", "=", company.id),
                                                  ("order_id.state", "in", ("draft", "sent")),
                                                  ("tax_ids", "in", ttc.ids)])
    for l in po_lines:
        l.tax_ids = [(6, 0, l.tax_ids.ids)]
    moves = env["account.move"].search([("company_id", "=", company.id), ("state", "=", "draft"),
                                        ("invoice_line_ids.tax_ids", "in", ttc.ids)])
    for m in moves:
        for l in m.invoice_line_ids.filtered(lambda x: x.tax_ids & ttc):
            l.tax_ids = [(6, 0, l.tax_ids.ids)]
    print("  Recalculés : %d ligne(s) de devis, %d ligne(s) d'achat, %d facture(s) en brouillon."
          % (len(so_lines), len(po_lines), len(moves)))
    confirmees = env["account.move"].search_count([("company_id", "=", company.id), ("state", "=", "posted"),
                                                   ("invoice_line_ids.tax_ids", "in", ttc.ids)])
    if confirmees:
        print("  ATTENTION : %d facture(s) déjà confirmée(s) avec la TVA comprise : à corriger par avoir." % confirmees)

# ---------------------------------------------------------------- 2. langue française
print("\n2. Langue")
Lang = env["res.lang"].with_context(active_test=False)
fr = Lang.search([("code", "=", "fr_FR")], limit=1)
if not fr.active:
    env["base.language.install"].create({"lang_ids": [(6, 0, fr.ids)], "overwrite": False}).lang_install()
    print("  Français (France) installé.")
env["res.users"].search([("share", "=", False)]).write({"lang": "fr_FR"})
env["res.partner"].with_context(active_test=False).search([("lang", "!=", "fr_FR")]).write({"lang": "fr_FR"})
print("  Utilisateurs et contacts en français (France).")

# ---------------------------------------------------------------- 3. fiche société
print("\n3. Fiche de la société EPASIO")
vals = {}
if company.vat and "%" in company.vat:
    vals["vat"] = False
    print("  « %s » retiré du champ IFU." % company.vat)
semafo = env["res.partner"].search([("name", "ilike", "SEMAFO")], limit=1)
for champ in ("street", "street2"):
    valeur = company[champ] or ""
    if semafo and valeur and (valeur == semafo.street or valeur == semafo.street2 or "Secteur 54" in valeur):
        vals[champ] = False
        print("  Adresse de SEMAFO retirée de « %s » : %s" % (champ, valeur))
if vals:
    company.write(vals)
print("  À saisir dans Paramètres > Sociétés > EPASIO : adresse exacte, IFU, RCCM, division fiscale, régime.")
print("  Adresse actuelle : %s" % ", ".join(filter(None, [company.street, company.street2, company.city])))

env.cr.commit()
print("\nCorrections enregistrées.")
