# -*- coding: utf-8 -*-
"""Numérotation des factures clients au format EPASIO : N°/MM/AAAA (ex. 86/11/2026).

Active seulement si une séquence de code « epasio.facture.client » existe pour la société
(créée par le script 20_numerotation_factures.py). Sans elle, Odoo garde sa numérotation standard.
Le numéro suit sans remise à zéro ; le mois et l'année sont ceux de la date de facture.
Les avoirs gardent la numérotation d'Odoo.
"""
import re

from odoo import api, models

FORMAT_EPASIO = re.compile(r"^\d+/\d{2}/\d{4}$")
CODE_SEQUENCE = "epasio.facture.client"


class AccountMove(models.Model):
    _inherit = "account.move"

    def _epasio_sequence(self):
        self.ensure_one()
        if self.move_type != "out_invoice":
            return self.env["ir.sequence"]
        return self.env["ir.sequence"].sudo().search(
            [("code", "=", CODE_SEQUENCE), ("company_id", "=", self.company_id.id)], limit=1)

    def _sequence_matches_date(self):
        self.ensure_one()
        if self.move_type == "out_invoice" and FORMAT_EPASIO.match(self.name or ""):
            return True
        return super()._sequence_matches_date()

    def _set_next_sequence(self):
        self.ensure_one()
        sequence = self._epasio_sequence()
        if not sequence:
            return super()._set_next_sequence()
        date = self.invoice_date or self.date
        self.with_context(clear_sequence_mixin_cache=False).name = \
            sequence.with_context(ir_sequence_date=date).next_by_id()
        self._compute_split_sequence()

    @api.depends("date", "journal_id", "move_type", "name", "posted_before", "sequence_number",
                 "sequence_prefix", "state")
    def _compute_name_placeholder(self):
        super()._compute_name_placeholder()
        for move in self:
            if move.name_placeholder and move.move_type == "out_invoice" and move._epasio_sequence():
                move.name_placeholder = False
