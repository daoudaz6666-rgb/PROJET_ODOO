# -*- coding: utf-8 -*-
{
    "name": "EPASIO - Magasin",
    "version": "19.0.1.0.0",
    "category": "Inventory/Inventory",
    "summary": "Sorties de magasin par engin et consommations par engin, par mois et par an",
    "description": "Ajoute à l'Inventaire standard le seul élément qui manque au logisticien d'EPASIO : "
                   "savoir pour quel engin chaque article sort du magasin.",
    "author": "Box Africa",
    "license": "LGPL-3",
    "depends": ["stock", "stock_account", "purchase_stock", "maintenance", "epasio_complements"],
    "data": [
        "views/stock_views.xml",
        "views/maintenance_equipment_views.xml",
    ],
    "post_init_hook": "post_init_hook",
    "installable": True,
    "application": False,
}
