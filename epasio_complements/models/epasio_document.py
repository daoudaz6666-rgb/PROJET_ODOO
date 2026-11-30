# -*- coding: utf-8 -*-
from datetime import timedelta

from odoo import api, fields, models

JOURS_ALERTE = 30


class EpasioDocument(models.Model):
    """Assurances, visites techniques, permis, visites médicales : tout ce qui expire."""
    _name = "epasio.document"
    _description = "Document à échéance (engin ou employé)"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "date_expiration"

    name = fields.Char("Référence", required=True)
    type = fields.Selection([
        ("assurance", "Assurance"),
        ("visite_technique", "Visite technique"),
        ("permis", "Permis de conduire / d'opérateur"),
        ("visite_medicale", "Visite médicale"),
        ("autre", "Autre"),
    ], required=True, default="assurance")
    equipment_id = fields.Many2one("maintenance.equipment", "Engin")
    employee_id = fields.Many2one("hr.employee", "Employé")
    date_expiration = fields.Date("Date d'expiration", required=True, tracking=True)
    responsable_id = fields.Many2one("res.users", "Responsable du suivi", default=lambda self: self.env.user)
    statut = fields.Selection([("valide", "Valide"), ("bientot", "Expire bientôt"), ("expire", "Expiré")],
                              compute="_compute_statut")
    alerte_envoyee = fields.Boolean(copy=False)
    company_id = fields.Many2one("res.company", required=True, default=lambda self: self.env.company)

    @api.depends("date_expiration")
    def _compute_statut(self):
        today = fields.Date.context_today(self)
        for doc in self:
            if not doc.date_expiration or doc.date_expiration > today + timedelta(days=JOURS_ALERTE):
                doc.statut = "valide"
            elif doc.date_expiration >= today:
                doc.statut = "bientot"
            else:
                doc.statut = "expire"

    def write(self, vals):
        if "date_expiration" in vals:
            vals["alerte_envoyee"] = False
        return super().write(vals)

    @api.model
    def _cron_alerte_expiration(self):
        limite = fields.Date.context_today(self) + timedelta(days=JOURS_ALERTE)
        docs = self.search([("date_expiration", "<=", limite), ("alerte_envoyee", "=", False)])
        types = dict(self._fields["type"].selection)
        for doc in docs:
            doc.activity_schedule(
                "mail.mail_activity_data_todo",
                date_deadline=doc.date_expiration,
                summary="Renouveler : %s %s" % (types[doc.type], doc.equipment_id.name or doc.employee_id.name or ""),
                user_id=(doc.responsable_id or self.env.user).id,
            )
        docs.write({"alerte_envoyee": True})
