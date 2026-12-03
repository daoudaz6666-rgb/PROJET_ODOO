# -*- coding: utf-8 -*-
"""
00 - Installe les applications utilisées par EPASIO, en une fois :
Ventes, Achats, Inventaire, Maintenance, Facturation, Projet, Employés,
la comptabilité du Burkina Faso (SYSCOHADA) et les deux modules EPASIO.

    odoo-bin shell < 00_installer_applications.py
"""
MODULES = [
    "sale_management", "purchase", "stock", "purchase_stock", "maintenance", "account",
    "project", "hr", "l10n_bf", "epasio_complements", "epasio_magasin",
]
Module = env["ir.module.module"]
Module.update_list()
a_installer = Module.search([("name", "in", MODULES), ("state", "!=", "installed")])
introuvables = set(MODULES) - set(Module.search([("name", "in", MODULES)]).mapped("name"))
if introuvables:
    raise SystemExit("Modules introuvables : %s. Vérifiez que les dossiers epasio_complements et "
                     "epasio_magasin sont bien dans src/user." % ", ".join(sorted(introuvables)))
if a_installer:
    print("Installation de : %s (quelques minutes)..." % ", ".join(a_installer.mapped("name")))
    a_installer.button_immediate_install()
env.cr.commit()
etat = Module.search([("name", "in", MODULES)])
print("\n".join("  %-20s %s" % (m.name, m.state) for m in etat))
print("Applications installées." if all(m.state == "installed" for m in etat) else "ATTENTION : module non installé.")
