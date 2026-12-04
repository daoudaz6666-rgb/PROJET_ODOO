# -*- coding: utf-8 -*-
"""Lignes de location : Engin, Nb engins, Heures, Prix de l'heure, Total = Nb engins × Heures × Prix.

La quantité standard d'Odoo (Quantité) reste le total d'heures facturées (Nb engins × Heures) :
le calcul des montants, des taxes et la facturation sur quantités livrées restent ceux d'Odoo.
"""
from odoo import api, fields, models

CHAMP_QTE = {
    "sale.order.line": "product_uom_qty",
    "purchase.order.line": "product_qty",
    "account.move.line": "quantity",
}


class EpasioLocationMixin(models.AbstractModel):
    _name = "epasio.location.mixin"
    _description = "Ligne de location d'engins (EPASIO)"

    epasio_equipment_id = fields.Many2one(
        "maintenance.equipment", "Engin", index="btree_not_null",
        help="Engin loué : propose l'article et le prix de l'heure de l'engin.")
    epasio_nb_engins = fields.Integer("Nb engins", default=1)
    epasio_heures = fields.Float(
        "Heures", digits="Product Unit", compute="_compute_epasio_heures", store=True, readonly=False,
        help="Heures (ou jours) travaillées par engin. Quantité = Nb engins × Heures.")
    epasio_location = fields.Boolean(compute="_compute_epasio_location")

    def _epasio_qte(self):
        return CHAMP_QTE[self._name]

    @api.depends("product_id")
    def _compute_epasio_location(self):
        heure = self.env.ref("uom.product_uom_hour", raise_if_not_found=False)
        jour = self.env.ref("uom.product_uom_day", raise_if_not_found=False)
        unites = (heure | jour) if heure and jour else self.env["uom.uom"]
        for line in self:
            line.epasio_location = bool(line.product_id) and line.product_id.uom_id in unites

    def _epasio_calcul_heures(self):
        champ = self._epasio_qte()
        for line in self:
            nb = line.epasio_nb_engins or 1
            line.epasio_heures = (line[champ] or 0.0) / nb

    @api.onchange("epasio_nb_engins", "epasio_heures")
    def _onchange_epasio_heures(self):
        champ = self._epasio_qte()
        for line in self:
            if line.epasio_location:
                line[champ] = (line.epasio_nb_engins or 1) * (line.epasio_heures or 0.0)

    @api.onchange("epasio_equipment_id")
    def _onchange_epasio_equipment_id(self):
        for line in self:
            engin = line.epasio_equipment_id
            if engin:
                line.epasio_nb_engins = 1
                if engin.epasio_product_id and line.product_id != engin.epasio_product_id:
                    line.product_id = engin.epasio_product_id   # le prix suit via le calcul du prix
                else:
                    line._epasio_poser_tarif()

    def _epasio_tarif(self):
        """Prix de l'heure de l'engin selon le document (vente ou achat sous-traitant)."""
        self.ensure_one()
        return self.epasio_equipment_id.epasio_tarif_vente

    def _epasio_poser_tarif(self):
        for line in self:
            tarif = line._epasio_tarif()
            if tarif:
                line.price_unit = tarif
                if "technical_price_unit" in line._fields:
                    line.technical_price_unit = tarif

    @api.model
    def _epasio_vals_quantite(self, vals, record=None):
        """Quantité = Nb engins × Heures quand Heures ou Nb engins est saisi sans quantité."""
        champ = CHAMP_QTE[self._name]
        if champ in vals or not ({"epasio_heures", "epasio_nb_engins"} & set(vals)):
            return vals
        heures = vals.get("epasio_heures", record.epasio_heures if record else None)
        if heures is None:
            return vals
        nb = vals.get("epasio_nb_engins", record.epasio_nb_engins if record else 1) or 1
        return dict(vals, **{champ: nb * heures})

    @api.model_create_multi
    def create(self, vals_list):
        return super().create([self._epasio_vals_quantite(v) for v in vals_list])

    def write(self, vals):
        champ = self._epasio_qte()
        if champ not in vals and {"epasio_heures", "epasio_nb_engins"} & set(vals):
            for line in self:
                super(EpasioLocationMixin, line).write(self._epasio_vals_quantite(vals, line))
            return True
        return super().write(vals)


class SaleOrderLine(models.Model):
    _name = "sale.order.line"
    _inherit = ["sale.order.line", "epasio.location.mixin"]

    @api.depends("product_uom_qty")
    def _compute_epasio_heures(self):
        self._epasio_calcul_heures()

    @api.depends("epasio_equipment_id")
    def _compute_price_unit(self):
        super()._compute_price_unit()
        for line in self:
            tarif = line.epasio_equipment_id.epasio_tarif_vente
            if tarif and not line.qty_invoiced and line.technical_price_unit == line.price_unit:
                line.price_unit = line.technical_price_unit = tarif

    def _prepare_invoice_line(self, **optional_values):
        vals = super()._prepare_invoice_line(**optional_values)
        vals.update({"epasio_equipment_id": self.epasio_equipment_id.id,
                     "epasio_nb_engins": self.epasio_nb_engins or 1})
        return vals


class PurchaseOrderLine(models.Model):
    _name = "purchase.order.line"
    _inherit = ["purchase.order.line", "epasio.location.mixin"]

    @api.depends("product_qty")
    def _compute_epasio_heures(self):
        self._epasio_calcul_heures()

    def _epasio_tarif(self):
        self.ensure_one()
        return self.epasio_equipment_id.epasio_tarif_achat

    @api.depends("epasio_equipment_id")
    def _compute_price_unit_and_date_planned_and_name(self):
        super()._compute_price_unit_and_date_planned_and_name()
        for line in self:
            tarif = line.epasio_equipment_id.epasio_tarif_achat
            if tarif and not line.invoice_lines and line.technical_price_unit == line.price_unit:
                line.price_unit = line.technical_price_unit = tarif

    def _prepare_account_move_line(self, move=False):
        vals = super()._prepare_account_move_line(move)
        vals.update({"epasio_equipment_id": self.epasio_equipment_id.id,
                     "epasio_nb_engins": self.epasio_nb_engins or 1})
        return vals


class AccountMoveLine(models.Model):
    _name = "account.move.line"
    _inherit = ["account.move.line", "epasio.location.mixin"]

    @api.depends("quantity")
    def _compute_epasio_heures(self):
        self._epasio_calcul_heures()

    def _epasio_tarif(self):
        self.ensure_one()
        engin = self.epasio_equipment_id
        if self.move_id.is_sale_document(include_receipts=True):
            return engin.epasio_tarif_vente
        if self.move_id.is_purchase_document(include_receipts=True):
            return engin.epasio_tarif_achat
        return 0.0

    # Pas de dépendance sur l'engin : relier un engin à une ligne existante ne change jamais son prix.
    def _compute_price_unit(self):
        super()._compute_price_unit()
        for line in self:
            if line.epasio_equipment_id and not line.is_imported and line.product_id:
                tarif = line._epasio_tarif()
                if tarif:
                    line.price_unit = tarif
