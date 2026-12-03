#!/bin/bash
# Charge TOUT sur une base de développement neuve : vraies données + données de test.
#     bash charger_developpement.sh
# Le détail est enregistré dans chargement.log.
cd "$(dirname "$0")"
for f in 00_installer_applications.py 01_societe_et_factures.py 02_engins.py 03_projets.py \
         04_contacts.py 05_produits.py DEV_supprimer_donnees_demo.py 06_caisse_mars_2026.py \
         07_magasin_catalogue.py TEST_1_location_novembre.py TEST_2_magasin.py; do
    echo ""
    echo "================ $f"
    odoo-bin shell < "$f" 2>&1 | grep -v " INFO " | tee -a chargement.log
done
echo ""
echo "================ Terminé. Relisez les résultats ci-dessus (ou chargement.log)."
