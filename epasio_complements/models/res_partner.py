# -*- coding: utf-8 -*-
from odoo import fields, models


class ResPartner(models.Model):
    _inherit = "res.partner"

    # RCCM = company_registry et IFU = vat, champs standard d'Odoo
    epasio_division_fiscale = fields.Char("Division fiscale", help="Ex. : DGE, DME-Centre…")
    epasio_regime_imposition = fields.Char("Régime d'imposition", help="Ex. : RN-DF, RSI…")
