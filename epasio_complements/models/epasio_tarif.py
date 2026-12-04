# -*- coding: utf-8 -*-
from odoo import fields, models


class EpasioTarif(models.Model):
    """Prix de l'heure d'un engin pour une activité (un camion : 33 000 au Mining, 23 750 au Rock Buttress)."""
    _name = "epasio.tarif"
    _description = "Prix de l'heure d'un engin par activité"
    _order = "equipment_id, activite_id"

    equipment_id = fields.Many2one("maintenance.equipment", "Engin", required=True, ondelete="cascade", index=True)
    activite_id = fields.Many2one("account.analytic.account", "Activité", required=True,
                                  domain="[('plan_id.name', '=', 'Activités')]")
    taux = fields.Float("Prix de l'heure (FCFA)", digits="Product Price", required=True)

    _engin_activite_unique = models.Constraint(
        "UNIQUE(equipment_id, activite_id)", "Un seul prix de l'heure par engin et par activité.")


class ResCompany(models.Model):
    _inherit = "res.company"

    epasio_prix_carburant = fields.Float(
        "Prix du carburant (FCFA par litre)", default=1140.0,
        help="Sert à calculer le coût carburant des relevés journaliers.")
