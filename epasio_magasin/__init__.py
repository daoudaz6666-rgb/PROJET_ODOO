# -*- coding: utf-8 -*-
from . import models


def post_init_hook(env):
    """Crée l'emplacement « Consommation engins » et l'opération « Sortie magasin » dans chaque entrepôt."""
    for warehouse in env["stock.warehouse"].search([]):
        env["stock.picking.type"]._epasio_sortie_magasin(warehouse)
