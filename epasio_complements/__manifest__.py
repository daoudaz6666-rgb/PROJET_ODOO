# -*- coding: utf-8 -*-
{
    "name": "EPASIO - Compléments",
    "version": "19.0.1.0.0",
    "category": "Operations/Maintenance",
    "summary": "Relevé journalier des engins, maintenance par heures, alertes d'échéance, mentions fiscales",
    "description": "Complète les applications standard (Ventes, Achats, Maintenance, Facturation) pour EPASIO. "
                   "Voir README.md.",
    "author": "Box Africa",
    "license": "LGPL-3",
    "depends": ["maintenance", "sale", "purchase", "account", "hr"],
    "data": [
        "security/ir.model.access.csv",
        "data/ir_cron.xml",
        "views/epasio_releve_views.xml",
        "views/epasio_document_views.xml",
        "views/maintenance_equipment_views.xml",
        "views/res_partner_views.xml",
        "views/epasio_menus.xml",
        "report/report_invoice.xml",
    ],
    "installable": True,
    "application": False,
}
