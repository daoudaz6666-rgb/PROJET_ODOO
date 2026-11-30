# -*- coding: utf-8 -*-
from datetime import date, timedelta

from odoo import Command, fields
from odoo.exceptions import ValidationError
from odoo.tests import tagged

from odoo.addons.account.tests.common import AccountTestInvoicingCommon


@tagged("post_install", "-at_install")
class TestEpasioComplements(AccountTestInvoicingCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        env.user.sudo().write({"group_ids": [Command.link(env.ref(x).id) for x in (
            "maintenance.group_equipment_manager", "sales_team.group_sale_manager",
            "purchase.group_purchase_manager")]})
        heure = env.ref("uom.product_uom_hour")
        cls.service = env["product.product"].create({
            "name": "Location Dumper articulé (ADT)", "type": "service", "uom_id": heure.id,
            "invoice_policy": "delivery", "purchase_method": "receive"})
        sites = env["account.analytic.plan"].create({"name": "Sites"})
        acts = env["account.analytic.plan"].create({"name": "Activités"})
        cls.wona = env["account.analytic.account"].create({"name": "Wona", "plan_id": sites.id})
        cls.ug = env["account.analytic.account"].create({"name": "UG DANGOUNA", "plan_id": acts.id})
        so = env["sale.order"].create({"partner_id": cls.partner_a.id, "order_line": [Command.create({
            "product_id": cls.service.id, "name": "UG DANGOUNA – DT-02-EP", "product_uom_qty": 200,
            "price_unit": 126000})]})
        so.action_confirm()
        cls.sale_line = so.order_line
        po = env["purchase.order"].create({"partner_id": cls.partner_b.id, "order_line": [Command.create({
            "product_id": cls.service.id, "name": "TT19 – octobre", "product_qty": 200, "price_unit": 20000})]})
        po.button_confirm()
        cls.purchase_line = po.order_line
        cls.engin = env["maintenance.equipment"].create({
            "name": "DT-02-EP", "partner_id": cls.partner_b.id,
            "epasio_site_id": cls.wona.id, "epasio_activite_id": cls.ug.id,
            "epasio_sale_line_id": cls.sale_line.id, "epasio_purchase_line_id": cls.purchase_line.id,
            "epasio_intervalle_revision": 20.0})
        cls.d1 = date(2026, 10, 1)
        cls.releves = env["epasio.releve"].create([
            {"date": cls.d1 + timedelta(days=i), "equipment_id": cls.engin.id, "heures": 8.0, "carburant": 96.0}
            for i in range(3)])

    def test_affectation_reprise_de_l_engin(self):
        r = self.releves[0]
        self.assertEqual((r.site_id, r.activite_id, r.sale_line_id, r.purchase_line_id),
                         (self.wona, self.ug, self.sale_line, self.purchase_line))
        self.assertEqual(r.conso_horaire, 12.0)
        self.assertEqual(self.engin.epasio_compteur_heures, 24.0)
        self.assertEqual(self.engin.epasio_conso_horaire, 12.0)

    def test_heures_reportees_sur_les_commandes(self):
        self.assertEqual(self.sale_line.qty_delivered, 24.0)
        self.assertEqual(self.purchase_line.qty_received, 24.0)
        self.releves[0].heures = 10.0
        self.assertEqual(self.sale_line.qty_delivered, 26.0)
        self.releves[1].unlink()
        self.assertEqual(self.sale_line.qty_delivered, 18.0)
        self.assertEqual(self.purchase_line.qty_received, 18.0)
        facture = self.sale_line.order_id._create_invoices()
        self.assertEqual(facture.invoice_line_ids.quantity, 18.0)
        # Ligne facturée : les relevés ne la modifient plus
        self.releves[0].heures = 4.0
        self.assertEqual(self.sale_line.qty_delivered, 18.0)

    def test_heures_limitees(self):
        with self.assertRaises(ValidationError):
            self.env["epasio.releve"].create({"equipment_id": self.engin.id, "heures": 30})

    def test_maintenance_preventive_selon_heures(self):
        self.env["maintenance.equipment"]._cron_epasio_maintenance_preventive()
        demande = self.env["maintenance.request"].search([("equipment_id", "=", self.engin.id)])
        self.assertEqual(len(demande), 1)
        self.assertEqual(demande.maintenance_type, "preventive")
        self.env["maintenance.equipment"]._cron_epasio_maintenance_preventive()   # pas de doublon
        self.assertEqual(self.env["maintenance.request"].search_count([("equipment_id", "=", self.engin.id)]), 1)

    def test_alerte_expiration(self):
        doc = self.env["epasio.document"].create({
            "name": "Assurance 2026", "type": "assurance", "equipment_id": self.engin.id,
            "date_expiration": fields.Date.today() + timedelta(days=10)})
        self.assertEqual(doc.statut, "bientot")
        self.env["epasio.document"]._cron_alerte_expiration()
        self.assertTrue(doc.alerte_envoyee)
        self.assertEqual(len(doc.activity_ids), 1)

    def test_mentions_fiscales_sur_la_facture(self):
        self.partner_a.write({"is_company": True, "company_registry": "BF OUA 2020M11403",
                              "epasio_division_fiscale": "DGE", "epasio_regime_imposition": "RN-DF"})
        facture = self.init_invoice("out_invoice", partner=self.partner_a, amounts=[1000], post=True)
        html = self.env["ir.actions.report"]._render_qweb_html("account.report_invoice", facture.ids)[0].decode()
        for texte in ("BF OUA 2020M11403", "Division fiscale", "DGE", "RN-DF"):
            self.assertIn(texte, html)
