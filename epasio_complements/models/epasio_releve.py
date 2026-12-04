# -*- coding: utf-8 -*-
from odoo import api, fields, models
from odoo.exceptions import ValidationError


class EpasioReleve(models.Model):
    """Relevé journalier d'un engin : heures, carburant, état, opérateur.

    Les heures s'ajoutent automatiquement à la quantité livrée de la ligne de commande client
    (facturation de la mine) et à la quantité reçue de la ligne de commande fournisseur
    (contrôle des heures du sous-traitant), quand ces lignes sont en heures.
    """
    _name = "epasio.releve"
    _description = "Relevé journalier d'engin"
    _order = "date desc, id desc"

    date = fields.Date(required=True, default=fields.Date.context_today, index=True)
    equipment_id = fields.Many2one("maintenance.equipment", "Engin", required=True, index=True)
    proprietaire_id = fields.Many2one(related="equipment_id.partner_id", store=True, string="Propriétaire")
    operateur_id = fields.Many2one("hr.employee", "Opérateur")
    heures = fields.Float("Heures", required=True)
    carburant = fields.Float("Carburant (L)")
    conso_horaire = fields.Float("L/h", compute="_compute_conso_horaire", store=True, aggregator="avg")
    huile = fields.Float("Huile (L)")
    pneus = fields.Integer("Pneus (nb)")
    propriete = fields.Selection(related="equipment_id.epasio_propriete", store=True, string="Propriété")
    taux_horaire = fields.Float("Prix de l'heure", digits="Product Price",
                                compute="_compute_taux_horaire", store=True, readonly=False, precompute=True)
    cout_location = fields.Float("Coût de location", digits="Product Price", compute="_compute_couts", store=True)
    cout_carburant = fields.Float("Coût carburant", digits="Product Price", compute="_compute_couts", store=True)
    cout_total = fields.Float("Coût total", digits="Product Price", compute="_compute_couts", store=True)
    etat = fields.Selection([
        ("operationnel", "Opérationnel"),
        ("panne", "En panne"),
        ("attente", "En attente"),
        ("demobilise", "Démobilisé"),
    ], "État", default="operationnel", required=True)
    note = fields.Char("Observations")

    site_id = fields.Many2one("account.analytic.account", "Site", domain="[('plan_id.name', '=', 'Sites')]",
                              compute="_compute_affectation", store=True, readonly=False, precompute=True)
    activite_id = fields.Many2one("account.analytic.account", "Activité",
                                  domain="[('plan_id.name', '=', 'Activités')]",
                                  compute="_compute_affectation", store=True, readonly=False, precompute=True)
    sale_line_id = fields.Many2one("sale.order.line", "Ligne commande client", index=True,
                                   domain="[('state', '=', 'sale')]",
                                   compute="_compute_affectation", store=True, readonly=False, precompute=True)
    purchase_line_id = fields.Many2one("purchase.order.line", "Ligne commande fournisseur", index=True,
                                       domain="[('state', '=', 'purchase')]",
                                       compute="_compute_affectation", store=True, readonly=False, precompute=True)
    company_id = fields.Many2one("res.company", required=True, default=lambda self: self.env.company)

    @api.depends("equipment_id")
    def _compute_affectation(self):
        for releve in self:
            equipment = releve.equipment_id
            releve.site_id = releve.site_id or equipment.epasio_site_id
            releve.activite_id = releve.activite_id or equipment.epasio_activite_id
            releve.sale_line_id = releve.sale_line_id or equipment.epasio_sale_line_id
            releve.purchase_line_id = releve.purchase_line_id or equipment.epasio_purchase_line_id

    @api.depends("equipment_id", "activite_id")
    def _compute_taux_horaire(self):
        for releve in self:
            releve.taux_horaire = releve.equipment_id._epasio_taux(releve.activite_id) if releve.equipment_id else 0.0

    @api.depends("heures", "taux_horaire", "carburant", "company_id")
    def _compute_couts(self):
        for releve in self:
            releve.cout_location = releve.heures * releve.taux_horaire
            releve.cout_carburant = releve.carburant * (releve.company_id.epasio_prix_carburant or 0.0)
            releve.cout_total = releve.cout_location + releve.cout_carburant

    @api.depends("heures", "carburant")
    def _compute_conso_horaire(self):
        for releve in self:
            releve.conso_horaire = releve.carburant / releve.heures if releve.heures else 0.0

    @api.constrains("heures")
    def _check_heures(self):
        for releve in self:
            if releve.heures < 0 or releve.heures > 24:
                raise ValidationError("Les heures d'un relevé journalier doivent être comprises entre 0 et 24.")

    # --- Report des heures vers les commandes ---------------------------------------
    def _epasio_maj_quantites(self, sale_lines, purchase_lines):
        """Quantité livrée / reçue = total des heures relevées sur la ligne.

        Seulement pour les lignes en heures et pas encore facturées : une ligne déjà facturée
        (commande historique, période close) n'est jamais modifiée par les relevés.
        """
        heure = self.env.ref("uom.product_uom_hour")
        for line in sale_lines.exists().filtered(lambda l: l.product_uom_id == heure and not l.qty_invoiced):
            line.qty_delivered = sum(self.search([("sale_line_id", "=", line.id)]).mapped("heures"))
        for line in purchase_lines.exists().filtered(lambda l: l.product_uom_id == heure and not l.qty_invoiced):
            line.qty_received = sum(self.search([("purchase_line_id", "=", line.id)]).mapped("heures"))

    @api.model_create_multi
    def create(self, vals_list):
        releves = super().create(vals_list)
        self._epasio_maj_quantites(releves.sale_line_id, releves.purchase_line_id)
        return releves

    def write(self, vals):
        anciennes = (self.sale_line_id, self.purchase_line_id)
        res = super().write(vals)
        if {"heures", "sale_line_id", "purchase_line_id", "equipment_id"} & set(vals):
            self._epasio_maj_quantites(anciennes[0] | self.sale_line_id, anciennes[1] | self.purchase_line_id)
        return res

    def unlink(self):
        lignes = (self.sale_line_id, self.purchase_line_id)
        res = super().unlink()
        self.env["epasio.releve"]._epasio_maj_quantites(*lignes)
        return res
