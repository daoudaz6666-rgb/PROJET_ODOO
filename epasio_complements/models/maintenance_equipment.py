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

    epasio_code = fields.Char(
        "Code de suivi", index=True,
        help="Code de l'engin dans le suivi journalier (ex. TT01, ADT 02, BULL1, WT03).")
    epasio_propriete = fields.Selection(
        [("epasio", "EPASIO"), ("location", "Location")], "Propriété",
        compute="_compute_epasio_propriete", store=True, readonly=False,
        help="EPASIO = engin de la société ; Location = engin loué à un tiers (sous-traitant, Soludar…).")
    epasio_tarif_ids = fields.One2many("epasio.tarif", "equipment_id", "Prix de l'heure par activité")

    @api.depends("partner_id")
    def _compute_epasio_propriete(self):
        for eq in self:
            if eq.partner_id:
                eq.epasio_propriete = "location"
            elif not eq.epasio_propriete:
                eq.epasio_propriete = "epasio"

    def _epasio_taux(self, activite):
        """Prix de l'heure de l'engin pour une activité, sinon son prix de l'heure général."""
        self.ensure_one()
        tarif = self.epasio_tarif_ids.filtered(lambda t: t.activite_id == activite)[:1]
        return tarif.taux if tarif else self.epasio_tarif_vente

    # Location : article et prix de l'heure proposés quand on choisit l'engin sur une ligne
    epasio_product_id = fields.Many2one(
        "product.product", "Article de location", domain="[('sale_ok', '=', True)]",
        help="Article utilisé sur les devis, commandes et factures quand on choisit cet engin.")
    epasio_tarif_vente = fields.Float(
        "Prix de l'heure (client)", digits="Product Price",
        help="Prix de l'heure (ou du jour) facturé au client pour cet engin. "
             "Il peut être modifié sur chaque ligne (tarif propre à une activité).")
    epasio_tarif_achat = fields.Float(
        "Prix de l'heure (sous-traitant)", digits="Product Price",
        help="Pour un engin d'un sous-traitant : prix de l'heure payé au propriétaire.")

    epasio_releve_ids = fields.One2many("epasio.releve", "equipment_id", "Relevés")
    epasio_document_ids = fields.One2many("epasio.document", "equipment_id", "Documents à échéance")
    epasio_compteur_heures = fields.Float("Compteur d'heures", compute="_compute_epasio_compteur")
    epasio_conso_horaire = fields.Float("Consommation moyenne (L/h)", compute="_compute_epasio_compteur")
    epasio_carburant_total = fields.Float("Carburant total (L)", compute="_compute_epasio_compteur")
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
            equipment.epasio_carburant_total = litres

    def action_epasio_releves(self):
        """Bouton « Heures » de la fiche : tous les relevés journaliers de l'engin."""
        self.ensure_one()
        action = self.env["ir.actions.act_window"]._for_xml_id("epasio_complements.epasio_releve_action")
        action.update({"name": "Suivi journalier – %s" % self.name,
                       "domain": [("equipment_id", "=", self.id)],
                       "context": {"default_equipment_id": self.id, "search_default_par_mois": 1}})
        return action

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
