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
            })
        return ptype


class StockPicking(models.Model):
    _inherit = "stock.picking"

    epasio_engin_requis = fields.Boolean(related="picking_type_id.epasio_engin_requis")
    epasio_equipment_id = fields.Many2one(
        "maintenance.equipment", "Engin", index=True, tracking=True,
        help="Engin qui reçoit les articles sortis du magasin.")
    epasio_site_id = fields.Many2one(
        related="epasio_equipment_id.epasio_site_id", store=True, string="Site")

    def button_validate(self):
        manquants = self.filtered(lambda p: p.epasio_engin_requis and not p.epasio_equipment_id)
        if manquants:
            raise UserError(_("Indiquez l'engin sur le bon de sortie : %s", ", ".join(manquants.mapped("name"))))
        return super().button_validate()


class StockMove(models.Model):
    _inherit = "stock.move"

    epasio_equipment_id = fields.Many2one(
        related="picking_id.epasio_equipment_id", store=True, index=True, string="Engin")
    epasio_site_id = fields.Many2one(related="picking_id.epasio_site_id", store=True, string="Site")
    epasio_categ_id = fields.Many2one(related="product_id.categ_id", store=True, string="Catégorie d'article")
