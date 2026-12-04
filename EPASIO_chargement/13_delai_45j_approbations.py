# -*- coding: utf-8 -*-
"""
13 - Attentes n°4 et n°5 de la DAF.

n°4  Échéance fournisseurs à 45 jours : la condition « 45 jours » est mise sur tous les fournisseurs
     qui n'en ont pas. Chaque nouvelle facture fournisseur reçoit ainsi son échéance toute seule
     (date de facture + 45 jours). Les factures déjà saisies gardent leur échéance.

n°5  Validation des décaissements par le DG : installe l'application Approbations et crée la
     catégorie « Décaissement » (montant, date, bénéficiaire, motif, justificatif).
     Circuit : le demandeur (logisticien, chef de site…) crée la demande -> le DG approuve ou refuse
     avec un commentaire -> la caisse paie et note la référence de la demande dans le libellé.
     Approbateur : DG_LOGIN ci-dessous (e-mail de connexion du DG) ; vide = l'administrateur, à changer.

À lancer deux fois de suite (la première installe Approbations, la seconde crée la catégorie) :
    nohup bash -c "odoo-bin shell < 13_delai_45j_approbations.py; odoo-bin shell < 13_delai_45j_approbations.py" > ~/daf.log 2>&1 &
"""
DG_LOGIN = ""   # ex. "dg@epasio.com" ; vide = administrateur

company = env["res.company"].search([("name", "=", "EPASIO")], limit=1) or env.company
env = env(context=dict(env.context, allowed_company_ids=company.ids, tracking_disable=True))
print("Société utilisée :", company.name)

# ================================================================ n°4 : 45 jours
print("\nn°4 Échéance fournisseurs à 45 jours")
Term = env["account.payment.term"].with_context(active_test=False)
terme = env.ref("account.account_payment_term_45days", raise_if_not_found=False)
if not terme or not terme.exists():
    terme = Term.search([("line_ids.nb_days", "=", 45), ("line_ids.value_amount", "=", 100)], limit=1)
if not terme:
    terme = Term.create({"name": "45 jours", "note": "Paiement à 45 jours",
                         "line_ids": [(0, 0, {"value": "percent", "value_amount": 100.0, "nb_days": 45})]})
terme.active = True
fournisseurs = env["res.partner"].search([("supplier_rank", ">", 0), ("is_company", "=", True)]) \
    | env["account.move"].search([("company_id", "=", company.id),
                                  ("move_type", "in", ("in_invoice", "in_refund"))]).partner_id
sans = fournisseurs.with_company(company).filtered(lambda p: not p.property_supplier_payment_term_id)
sans.with_company(company).write({"property_supplier_payment_term_id": terme.id})
print("  Condition « %s » mise sur %d fournisseur(s) (sur %d)." % (terme.name, len(sans), len(fournisseurs)))
env.cr.commit()

# ================================================================ n°5 : approbations
print("\nn°5 Validation des décaissements par le DG")
Module = env["ir.module.module"]
appro = Module.search([("name", "=", "approvals")], limit=1)
if not appro:
    raise SystemExit("  L'application Approbations n'existe pas sur cette base (version Enterprise requise).")
if appro.state != "installed":
    print("  Installation de l'application Approbations (quelques minutes)...")
    appro.button_immediate_install()
    env.cr.commit()
    print("  Approbations installée. RELANCEZ ce script pour créer la catégorie « Décaissement ».")
    raise SystemExit

Cat = env["approval.category"]
champs = Cat._fields
dg = env["res.users"].search([("login", "=", DG_LOGIN)], limit=1) if DG_LOGIN else env.ref("base.user_admin")
if DG_LOGIN and not dg:
    print("  ! utilisateur « %s » introuvable : l'administrateur est mis comme approbateur." % DG_LOGIN)
    dg = env.ref("base.user_admin")

cat = Cat.search([("name", "=", "Décaissement"), ("company_id", "in", [company.id, False])], limit=1)
vals = {
    "name": "Décaissement",
    "description": "Demande de sortie d'argent (caisse ou banque) à faire valider par le DG avant paiement. "
                   "Indiquer le montant, le bénéficiaire, le projet ou l'engin concerné et le motif ; "
                   "joindre le devis ou la facture.",
}
souhaites = {
    "company_id": company.id,
    "has_amount": "required",
    "has_date": "required",
    "has_partner": "optional",
    "has_reference": "optional",
    "requirer_document": "optional",
    "approval_minimum": 1,
    "sequence_code": "DEC",
    "sequence_prefix": "DEC/",
}
for champ, valeur in souhaites.items():
    if champ in champs:
        vals[champ] = valeur
if "automated_sequence" in champs and ("sequence_code" in champs or "sequence_prefix" in champs):
    vals["automated_sequence"] = True     # demandes numérotées DEC/0001, DEC/0002...
if "manager_approval" in champs:
    vals["manager_approval"] = False
if cat:
    cat.write(vals)
    print("  Catégorie « Décaissement » mise à jour.")
else:
    cat = Cat.create(vals)
    print("  Catégorie « Décaissement » créée.")

if "approver_ids" in champs:
    if not cat.approver_ids.filtered(lambda a: a.user_id == dg):
        ligne = {"user_id": dg.id}
        if "required" in cat.approver_ids._fields:
            ligne["required"] = True
        cat.write({"approver_ids": [(0, 0, ligne)]})
    print("  Approbateur : %s%s" % (dg.name, "" if DG_LOGIN else "  (à remplacer par le DG : Approbations > Configuration > Catégories)"))

env.cr.commit()
print("\nRéglages de la DAF enregistrés.")
