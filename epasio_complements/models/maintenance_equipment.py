# -*- coding: utf-8 -*-
from odoo import api, fields, models


class MaintenanceEquipment(models.Model):
    _inherit = "maintenance.equipment"

    # Affectation actuelle : proposée par défaut sur chaque relevé journalier
    epasio_site_id = fields.Many2one("account.analytic.account", "Site actuel",
                                     domain="[('plan_id.name', '=', 'Sites')]")
    epasio_activite_id = fields.Many2one("account.analytic.account", "Activité actuelle",
                                         domain="[('plan_id.name', '=', 'Activités')]")
    epasio_sale_line_id = fields.Many2one(
        "sale.order.line", "Ligne de commande client actuelle",
        domain="[('state', '=', 'sale')]",
        help="Ligne de la commande de la mine sur laquelle les heures de l'engin sont facturées.")
    epasio_purchase_line_id = fields.Many2one(
        "purchase.order.line", "Ligne de commande fournisseur actuelle",
        domain="[('state', '=', 'purchase')]",
        help="Pour un engin loué à un sous-traitant : ligne de la commande fournisseur du mois.")

    epasio_releve_ids = fields.One2many("epasio.releve", "equipment_id", "Relevés")
    epasio_document_ids = fields.One2many("epasio.document", "equipment_id", "Documents à échéance")
    epasio_compteur_heures = fields.Float("Compteur d'heures", compute="_compute_epasio_compteur")
    epasio_conso_horaire = fields.Float("Consommation moyenne (L/h)", compute="_compute_epasio_compteur")
    epasio_intervalle_revision = fields.Float(
        "Révision toutes les (h)", default=0.0,
        help="Crée une demande de maintenance préventive tous les N heures de fonctionnement. 0 = désactivé.")
    epasio_heures_derniere_revision = fields.Float("Compteur à la dernière révision")

    def _compute_epasio_compteur(self):
        totaux = {equipment: (heures, litres) for equipment, heures, litres in
                  self.env["epasio.releve"]._read_group(
                      [("equipment_id", "in", self.ids)], ["equipment_id"], ["heures:sum", "carburant:sum"])}
        for equipment in self:
            heures, litres = totaux.get(equipment, (0.0, 0.0))
            equipment.epasio_compteur_heures = heures
            equipment.epasio_conso_horaire = litres / heures if heures else 0.0

    def _epasio_equipe(self):
        """Équipe de l'engin, sinon la première équipe de la société, sinon une équipe créée."""
        self.ensure_one()
        if self.maintenance_team_id:
            return self.maintenance_team_id
        Team = self.env["maintenance.team"]
        company = self.company_id or self.env.company
        return (Team.search([("company_id", "in", [company.id, False])], limit=1)
                or Team.create({"name": "Maintenance", "company_id": company.id}))

    @api.model
    def _cron_epasio_maintenance_preventive(self):
        Request = self.env["maintenance.request"]
        for equipment in self.search([("epasio_intervalle_revision", ">", 0)]):
            compteur = equipment.epasio_compteur_heures
            if compteur - equipment.epasio_heures_derniere_revision < equipment.epasio_intervalle_revision:
                continue
            if Request.search_count([("equipment_id", "=", equipment.id),
                                     ("maintenance_type", "=", "preventive"),
                                     ("stage_id.done", "=", False)]):
                continue
            Request.create({
                "name": "Révision %s (%.0f h)" % (equipment.name, compteur),
                "equipment_id": equipment.id,
                "maintenance_type": "preventive",
                "user_id": equipment.technician_user_id.id,
                "maintenance_team_id": equipment._epasio_equipe().id,
                "company_id": (equipment.company_id or self.env.company).id,
            })
            equipment.epasio_heures_derniere_revision = compteur
