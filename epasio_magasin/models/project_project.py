# -*- coding: utf-8 -*-
from odoo import models


class ProjectProject(models.Model):
    _inherit = "project.project"

    def _get_domain_aal_with_no_move_line(self):
        """Les projets d'EPASIO ont pour compte analytique un site (plan « Sites »).
        Odoo cherche les coûts dans la colonne du plan Projets : on cherche dans celle du plan du compte,
        pour que les sorties de magasin apparaissent dans la rentabilité du projet."""
        domaine = super()._get_domain_aal_with_no_move_line()
        plan = self.account_id.plan_id
        if not plan:
            return domaine
        colonne = plan._column_name()
        if colonne == "account_id":
            return domaine
        return [(colonne, t[1], t[2]) if isinstance(t, (list, tuple)) and t[0] == "account_id" else t
                for t in domaine]
