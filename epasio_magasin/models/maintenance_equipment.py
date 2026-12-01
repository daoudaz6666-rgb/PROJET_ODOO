# -*- coding: utf-8 -*-
from odoo import fields, models


class MaintenanceEquipment(models.Model):
    _inherit = "maintenance.equipment"

    epasio_sortie_count = fields.Integer("Consommations", compute="_compute_epasio_sortie_count")

    def _epasio_domaine_consommations(self):
        return [("epasio_equipment_id", "in", self.ids), ("state", "=", "done")]

    def _compute_epasio_sortie_count(self):
        groupes = dict(self.env["stock.move"]._read_group(
            self._epasio_domaine_consommations(), ["epasio_equipment_id"], ["__count"]))
        for eq in self:
            eq.epasio_sortie_count = groupes.get(eq, 0)

    def action_epasio_consommations(self):
        self.ensure_one()
        action = self.env["ir.actions.act_window"]._for_xml_id("epasio_magasin.action_epasio_consommations")
        action["domain"] = self._epasio_domaine_consommations()
        action["context"] = {"search_default_grp_mois": 1}
        action["display_name"] = "Consommations – %s" % self.name
        return action
