# -*- coding: utf-8 -*-
"""
20 – Numérotation des factures clients : N°/MM/AAAA (ex. 86/11/2026)
=====================================================================
Prérequis : module « EPASIO - Compléments » en version 19.0.1.3.0 (odoo-update epasio_complements).

    odoo-bin shell < 20_numerotation_factures.py 2>&1 | grep -v " INFO "

Crée (ou règle) la séquence des factures clients EPASIO. La prochaine facture CONFIRMÉE
prendra le numéro PROCHAIN_NUMERO, puis 87, 88… sans remise à zéro chaque mois ou chaque année.
Le mois et l'année viennent de la date de facture.
Pour changer le prochain numéro plus tard : Paramètres > Technique > Séquences,
« Factures clients EPASIO », champ « Prochain numéro » (mode développeur).
Sans effet sur les factures déjà confirmées et sur les avoirs.
"""
PROCHAIN_NUMERO = 86    # dernière facture papier : N° 85/10/2026

company = env["res.company"].search([("name", "=", "EPASIO")], limit=1)
if not company:
    raise SystemExit("Société EPASIO introuvable.")
if not hasattr(env["account.move"], "_epasio_sequence"):
    raise SystemExit("Mettez d'abord à jour le module : odoo-update epasio_complements")

Seq = env["ir.sequence"].sudo()
seq = Seq.search([("code", "=", "epasio.facture.client"), ("company_id", "=", company.id)], limit=1)
vals = {"name": "Factures clients EPASIO", "code": "epasio.facture.client", "company_id": company.id,
        "implementation": "no_gap", "prefix": False, "suffix": "/%(month)s/%(year)s", "padding": 0,
        "number_increment": 1, "use_date_range": False}
if seq:
    seq.write(vals)
    print("Séquence mise à jour")
else:
    seq = Seq.create(dict(vals, number_next=PROCHAIN_NUMERO))
    print("Séquence créée")

deja = env["account.move"].search_count([("company_id", "=", company.id), ("move_type", "=", "out_invoice"),
                                         ("name", "=like", "%/____"), ("state", "=", "posted"),
                                         ("name", "not like", "INV/")])
if not deja and seq.number_next_actual != PROCHAIN_NUMERO:
    seq.number_next = PROCHAIN_NUMERO
env.cr.commit()

from datetime import date
print("Prochaine facture client confirmée : %d/%s/%s (si datée de ce mois)"
      % (seq.number_next_actual, "%02d" % date.today().month, date.today().year))
