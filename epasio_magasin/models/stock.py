# -*- coding: utf-8 -*-
from odoo import _, api, fields, models
from odoo.exceptions import UserError


class StockPickingType(models.Model):
    _inherit = "stock.picking.type"

    epasio_engin_requis = fields.Boolean(
        "Engin obligatoire",
        help="Chaque bon de ce type doit indiquer l'engin qui reçoit les articles (sorties de magasin).")

    @api.model
    def _epasio_sortie_magasin(self, warehouse):
        """Opération « Sortie magasin » de l'entrepôt, créée si elle n'existe pas."""
        company = warehouse.company_id
        Location = self.env["stock.location"]
        conso = Location.search([("name", "=", "Consommation engins"), ("company_id", "=", company.id)], limit=1)
        if not conso:
            conso = Location.create({
                "name": "Consommation engins",
                "usage": "inventory",
                "company_id": company.id,
            })
        ptype = self.search([("warehouse_id", "=", warehouse.id), ("epasio_engin_requis", "=", True)], limit=1)
        if not ptype:
            ptype = self.create({
                "name": "Sortie magasin",
                "code": "outgoing",
                "sequence_code": "SM",
                "warehouse_id": warehouse.id,
                "company_id": company.id,
                "default_location_src_id": warehouse.lot_stock_id.id,
                "default_location_dest_id": conso.id,
                "epasio_engin_requis": True,
                "analytic_costs": True,
            })
        elif not ptype.analytic_costs:
            ptype.analytic_costs = True      # coûts imputés au projet du bon de sortie
        return ptype


class StockPicking(models.Model):
    _inherit = "stock.picking"

    epasio_engin_requis = fields.Boolean(related="picking_type_id.epasio_engin_requis")
    epasio_equipment_id = fields.Many2one(
        "maintenance.equipment", "Engin", index=True, tracking=True,
        help="Engin qui reçoit les articles sortis du magasin.")
    epasio_site_id = fields.Many2one(
        related="epasio_equipment_id.epasio_site_id", store=True, string="Site")

    def _epasio_projet_de_l_engin(self, engin):
        """Projet dont le compte analytique est le site actuel de l'engin."""
        site = engin.epasio_site_id
        if not site:
            return self.env["project.project"]
        return self.env["project.project"].search([("account_id", "=", site.id)], limit=1)

    @api.onchange("epasio_equipment_id")
    def _onchange_epasio_equipment_projet(self):
        for picking in self:
            projet = picking._epasio_projet_de_l_engin(picking.epasio_equipment_id)
            if projet:
                picking.project_id = projet

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("epasio_equipment_id") and not vals.get("project_id"):
                engin = self.env["maintenance.equipment"].browse(vals["epasio_equipment_id"])
                projet = self._epasio_projet_de_l_engin(engin)
                if projet:
                    vals["project_id"] = projet.id
        return super().create(vals_list)

    def write(self, vals):
        if vals.get("epasio_equipment_id") and "project_id" not in vals:
            engin = self.env["maintenance.equipment"].browse(vals["epasio_equipment_id"])
            projet = self._epasio_projet_de_l_engin(engin)
            if projet:
                vals = dict(vals, project_id=projet.id)
        return super().write(vals)

    def button_validate(self):
        manquants = self.filtered(lambda p: p.epasio_engin_requis and not p.epasio_equipment_id)
        if manquants:
            raise UserError(_("Indiquez l'engin sur le bon de sortie : %s", ", ".join(manquants.mapped("name"))))
        for picking in self.filtered(lambda p: p.epasio_engin_requis and not p.project_id):
            projet = picking._epasio_projet_de_l_engin(picking.epasio_equipment_id)
            if not projet:
                raise UserError(_(
                    "L'engin %(engin)s n'est affecté à aucun site lié à un projet. Indiquez son site "
                    "(fiche de l'engin, onglet « Affectation et heures ») ou choisissez le projet sur le bon.",
                    engin=picking.epasio_equipment_id.name))
            picking.project_id = projet
        return super().button_validate()


class StockMove(models.Model):
    _inherit = "stock.move"

    epasio_equipment_id = fields.Many2one(
        related="picking_id.epasio_equipment_id", store=True, index=True, string="Engin")
    epasio_site_id = fields.Many2one(related="picking_id.epasio_site_id", store=True, string="Site")
    epasio_project_id = fields.Many2one(related="picking_id.project_id", store=True, string="Projet")
    epasio_categ_id = fields.Many2one(related="product_id.categ_id", store=True, string="Catégorie d'article")
