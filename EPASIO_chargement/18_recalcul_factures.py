# -*- coding: utf-8 -*-
"""
18 - Recalcul des factures clients et devis en brouillon avec la TVA de 18 % hors taxes.

Corrige deux cas vus par la vérification (17) :
  - lignes de facture sans TVA (ex. facture N°85 : TTC = HT) -> TVA 18 % ajoutée ;
  - lignes calculées quand la TVA était « comprise dans le prix » (ex. septembre : HT = prix / 1,18)
    -> montants recalculés avec le prix hors taxes.
Factures en brouillon, et factures confirmées NON PAYÉES (remises en brouillon, recalculées puis
reconfirmées, voir REPASSER_VALIDEES) ; devis en brouillon. Les prix unitaires ne changent pas.

    odoo-bin shell < 18_recalcul_factures.py 2>&1 | grep -v " INFO "
"""
company = env["res.company"].search([("name", "=", "EPASIO")], limit=1) or env.company
env = env(context=dict(env.context, allowed_company_ids=company.ids, tracking_disable=True))
print("Société utilisée :", company.name)


def fcfa(x):
    return "{:,.0f}".format(x or 0).replace(",", " ")


tva = env["account.chart.template"].with_company(company).ref("tva_sale_18", raise_if_not_found=False)
if not tva:
    raise SystemExit("TVA de vente 18 % introuvable : lancez d'abord 01_societe_et_factures.py.")
if tva.price_include:
    tva.price_include_override = "tax_excluded"
    print("TVA 18 % passée en hors taxes.")

# ---------------------------------------------------------------- factures clients
# REPASSER_VALIDEES = True : une facture déjà confirmée mais non payée est remise en brouillon,
# recalculée puis reconfirmée (même numéro). À laisser à True en développement.
REPASSER_VALIDEES = True


def recalculer(ligne_):
    """Force le recalcul HT / TVA / TTC : écrire la même valeur ne déclenche rien, on passe par p + 1."""
    p = ligne_.price_unit
    ligne_.write({"price_unit": p + 1})
    ligne_.write({"price_unit": p})


domaine = [("company_id", "=", company.id), ("move_type", "in", ("out_invoice", "out_refund"))]
domaine += [("state", "in", ("draft", "posted")), ("payment_state", "in", ("not_paid", "partial"))] \
    if REPASSER_VALIDEES else [("state", "=", "draft")]
factures = env["account.move"].search(domaine)
ajoutees = corrigees = 0
for f in factures:
    avant = f.amount_total
    etait_validee = f.state == "posted"
    if etait_validee:
        f.button_draft()
    for l in f.invoice_line_ids.filtered(lambda l: l.display_type == "product"):
        if not l.tax_ids:
            l.tax_ids = [(6, 0, (f.fiscal_position_id.map_tax(tva) if f.fiscal_position_id else tva).ids)]
            ajoutees += 1
        recalculer(l)
    if etait_validee:
        f.action_post()
    if round(avant) != round(f.amount_total):
        corrigees += 1
        print("  %-28s %15s -> %15s TTC%s" % ((f.invoice_origin or f.ref or f.name)[:28], fcfa(avant), fcfa(f.amount_total),
                                              "  (reconfirmée)" if etait_validee else ""))
print("Factures clients contrôlées : %d, corrigées : %d (TVA ajoutée sur %d ligne(s))" % (len(factures), corrigees, ajoutees))

# ---------------------------------------------------------------- devis en brouillon
lignes_so = env["sale.order.line"].search([("order_id.company_id", "=", company.id),
                                           ("order_id.state", "in", ("draft", "sent")), ("display_type", "=", False)])
for l in lignes_so:
    taxes = l.tax_ids or (l.order_id.fiscal_position_id.map_tax(tva) if l.order_id.fiscal_position_id else tva)
    if not l.tax_ids:
        l.tax_ids = [(6, 0, taxes.ids)]
    p = l.price_unit
    l.write({"price_unit": p + 1, "technical_price_unit": p + 1})
    l.write({"price_unit": p, "technical_price_unit": p})
print("Lignes de devis recalculées : %d" % len(lignes_so))

# ---------------------------------------------------------------- contrôle
Move = env["account.move"]
f85 = Move.search([("narration", "like", "N° 85")], limit=1)
sept = Move.search([("invoice_origin", "like", "/09/2026"), ("move_type", "=", "out_invoice")])
print("\nFacture N°85 : %s TTC (449 927 274 attendus)" % fcfa(f85.amount_total if f85 else 0))
print("Factures de septembre : %s HT (715 369 125 attendus)" % fcfa(sum(sept.mapped("amount_untaxed"))))
env.cr.commit()
print("\nRecalcul terminé. Relancez 17_verification.py pour contrôler.")
