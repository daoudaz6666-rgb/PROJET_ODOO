# -*- coding: utf-8 -*-
"""Archive les produits de démonstration d'Odoo (meubles, etc.). Réversible : filtre « Archivé ».
Garde : les produits créés par les scripts EPASIO (sans identifiant technique), le produit d'acompte
utilisé par Ventes, et tout produit déjà utilisé dans une commande ou une facture d'EPASIO."""
P = env["product.template"].with_context(active_test=False)
demo = env["ir.model.data"].search([("model", "=", "product.template")]).mapped("res_id")
garder = set()
depot = env["ir.config_parameter"].sudo().get_param("sale.default_deposit_product_id")
if depot:
    garder.add(env["product.product"].browse(int(depot)).product_tmpl_id.id)
epasio = env["res.company"].search([("name", "=", "EPASIO")], limit=1)
if epasio:
    # Factures de démonstration héritées dans la société EPASIO (identifiant technique de démo) : supprimées
    ids_demo = env["ir.model.data"].search([("model", "=", "account.move")]).mapped("res_id")
    factures_demo = env["account.move"].browse(ids_demo).exists().filtered(lambda m: m.company_id == epasio)
    for m in factures_demo:
        if m.state != "draft":
            m.button_draft()
    nb_factures = len(factures_demo)
    factures_demo.with_context(force_delete=True).unlink()
    print("Factures de démonstration supprimées dans EPASIO : %d" % nb_factures)
    utilises = env["account.move.line"].search([("company_id", "=", epasio.id), ("product_id", "!=", False)])
    garder |= set(utilises.product_id.product_tmpl_id.ids)
    garder |= set(env["sale.order.line"].search([("company_id", "=", epasio.id)]).product_id.product_tmpl_id.ids)
a_archiver = P.browse([i for i in demo if i not in garder]).exists().filtered("active")
noms = a_archiver.mapped("name")
a_archiver.write({"active": False})
env.cr.commit()
print("Produits de démonstration archivés : %d" % len(noms))
print("Produits actifs restants :", ", ".join(sorted(P.search([("active", "=", True)]).mapped("name"))))

# Projets de démonstration (Construction de maison, Office Design...) archivés avec leurs tâches
if "project.project" in env:
    demo_projets = env["project.project"].browse(
        env["ir.model.data"].search([("model", "=", "project.project")]).mapped("res_id")).exists()
    demo_projets.task_ids.write({"active": False})
    demo_projets.write({"active": False})
    env.cr.commit()
    print("Projets de démonstration archivés : %s" % (", ".join(demo_projets.mapped("name")) or "aucun"))
