# -*- coding: utf-8 -*-
"""
14 - Application « Direction » : le tableau de bord du DG et de son assistante.

Une nouvelle icône « Direction » sur l'accueil d'Odoo, avec une vue d'ensemble par service.
Chaque écran est un tableau croisé ou un graphique ; un clic sur un chiffre ouvre le détail
(jusqu'à l'engin, la facture ou la ligne de caisse).

  Activité      Chiffre d'affaires par mois et par client
                Heures et carburant par engin et par mois
                Consommations du magasin par engin
  Projets       Revenus et coûts par site
                Rentabilité des projets
  Trésorerie    Clients à encaisser
                Fournisseurs à payer
                Décaissements à valider (si Approbations est installée)
                Montants dus à l'État et au social (TVA, retenues, CNSS, IUTS)
  Achats        Achats par fournisseur et par mois

Aucun module à mettre à jour : le script crée seulement des menus et des écrans.
Relancer le script remet les écrans à jour.

    odoo-bin shell < 14_tableau_de_bord_direction.py
"""
company = env["res.company"].search([("name", "=", "EPASIO")], limit=1) or env.company
env = env(context=dict(env.context, allowed_company_ids=company.ids, tracking_disable=True))
print("Société utilisée :", company.name)

Menu = env["ir.ui.menu"]
Action = env["ir.actions.act_window"]
PREFIXE = "[EPASIO Direction] "


def action(nom, modele, vues, domaine="[]", contexte="{}", aide=""):
    if modele not in env:
        return None
    vals = {"name": nom, "res_model": modele, "view_mode": vues, "domain": domaine, "context": contexte,
            "help": "<p>%s</p>" % aide if aide else False}
    act = Action.search([("name", "=", nom), ("res_model", "=", modele)], limit=1)
    if act:
        act.write(vals)
    else:
        act = Action.create(vals)
    return act


def menu(nom, parent=None, act=None, seq=10, icone=None):
    dom = [("name", "=", nom), ("parent_id", "=", parent.id if parent else False)]
    m = Menu.with_context(active_test=False).search(dom, limit=1)
    vals = {"name": nom, "parent_id": parent.id if parent else False, "sequence": seq, "active": True,
            "action": "ir.actions.act_window,%d" % act.id if act else False}
    if icone:
        vals["web_icon"] = icone
    if m:
        m.write(vals)
    else:
        m = Menu.create(vals)
    return m


# ---------------------------------------------------------------- écrans
plan_sites = env["account.analytic.plan"].search([("name", "=", "Sites")], limit=1)
col_site = plan_sites._column_name() if plan_sites else "account_id"

ecrans = {
    "ca": action("Chiffre d'affaires par mois et par client", "account.invoice.report", "pivot,graph,list",
                 "[('move_type', 'in', ('out_invoice', 'out_refund')), ('state', '!=', 'cancel')]",
                 "{'pivot_row_groupby': ['partner_id'], 'pivot_column_groupby': ['invoice_date:month'], "
                 "'pivot_measures': ['price_subtotal'], 'graph_groupbys': ['invoice_date:month', 'partner_id']}",
                 "Montants hors taxes facturés, brouillons compris."),
    "heures": action("Heures et carburant par engin", "epasio.releve", "pivot,graph,list", "[]",
                     "{'pivot_row_groupby': ['activite_id', 'equipment_id'], 'pivot_column_groupby': ['date:month'], "
                     "'pivot_measures': ['heures', 'cout_location', 'carburant', 'cout_carburant', 'cout_total'], 'graph_groupbys': ['date:month']}",
                     "Somme des relevés journaliers."),
    "magasin": action("Consommations du magasin par engin", "stock.move", "pivot,graph,list",
                      "[('epasio_equipment_id', '!=', False), ('state', '=', 'done')]",
                      "{'pivot_row_groupby': ['epasio_equipment_id'], 'pivot_column_groupby': ['date:month'], "
                      "'pivot_measures': ['value']}") if "epasio_equipment_id" in env["stock.move"]._fields else None,
    "sites": action("Revenus et coûts par site", "account.analytic.line", "pivot,graph,list",
                    "[('%s', '!=', False)]" % col_site,
                    "{'pivot_row_groupby': ['%s'], 'pivot_column_groupby': ['date:month'], "
                    "'pivot_measures': ['amount'], 'graph_groupbys': ['%s']}" % (col_site, col_site),
                    "Montants positifs = revenus, négatifs = coûts (factures, caisse, pièces sorties)."),
    "projets": action("Rentabilité des projets", "project.project", "kanban,list,form",
                      "[('name', 'in', ['Projet Wona', 'Projet Bagassi', 'Projet Manga', 'Projet Houndé'])]",
                      "{}", "Ouvrir un projet puis son tableau de bord pour voir revenus, coûts et marge."),
    "clients": action("Clients à encaisser", "account.move", "list,form",
                      "[('move_type', '=', 'out_invoice'), ('state', '!=', 'cancel'), "
                      "('payment_state', 'in', ('not_paid', 'partial'))]",
                      "{'group_by': ['partner_id']}"),
    "fournisseurs": action("Fournisseurs à payer", "account.move", "list,form",
                           "[('move_type', '=', 'in_invoice'), ('state', '!=', 'cancel'), "
                           "('payment_state', 'in', ('not_paid', 'partial'))]",
                           "{'group_by': ['invoice_date_due:month'], 'default_move_type': 'in_invoice'}",
                           "Regroupées par mois d'échéance."),
    "decaissements": action("Décaissements à valider", "approval.request", "list,kanban,form",
                            "[('category_id.name', '=', 'Décaissement')]",
                            "{'search_default_filter_to_review': 1}") if "approval.request" in env else None,
    "etat": action("Montants dus à l'État et au social", "account.move.line", "pivot,list",
                   "[('parent_state', '=', 'posted'), '|', '|', ('account_id.code', '=like', '44%'), "
                   "('account_id.code', '=like', '43%'), ('account_id.code', '=like', '42%')]",
                   "{'pivot_row_groupby': ['account_id'], 'pivot_column_groupby': ['date:month'], "
                   "'pivot_measures': ['balance']}",
                   "Comptes 42 (personnel), 43 (organismes sociaux : CNSS) et 44 (État : TVA, retenues, IUTS). "
                   "Solde négatif = montant dû. Seules les écritures confirmées comptent."),
    "achats": action("Achats par fournisseur et par mois", "purchase.report", "pivot,graph,list",
                     "[('state', 'in', ('purchase', 'done'))]",
                     "{'pivot_row_groupby': ['partner_id'], 'pivot_column_groupby': ['date_order:month'], "
                     "'pivot_measures': ['price_total']}"),
}

# ---------------------------------------------------------------- menus
icone = "spreadsheet_dashboard,static/description/icon.png"
racine = menu("Direction", seq=1, icone=icone)
groupes = [
    ("Activité", ["ca", "heures", "magasin"]),
    ("Projets", ["sites", "projets"]),
    ("Trésorerie", ["clients", "fournisseurs", "decaissements", "etat"]),
    ("Achats", ["achats"]),
]
nb = 0
for i, (titre, cles) in enumerate(groupes, start=1):
    sous = menu(titre, racine, seq=i * 10)
    for j, cle in enumerate(cles, start=1):
        act = ecrans.get(cle)
        if act:
            menu(act.name, sous, act, seq=j * 10)
            nb += 1
            print("  %-12s %s" % (titre, act.name))

# Visible par les administrateurs et les responsables comptables
acces = env.ref("base.group_system") | env.ref("account.group_account_manager", raise_if_not_found=False)
champ_groupes = "group_ids" if "group_ids" in Menu._fields else "groups_id"
racine.write({champ_groupes: [(6, 0, acces.ids)]})

env.cr.commit()
print("\nApplication « Direction » enregistrée (%d écrans). Rechargez Odoo (F5)." % nb)
