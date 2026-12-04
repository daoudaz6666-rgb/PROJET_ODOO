#!/bin/bash
# Charge les VRAIES données seulement (aucune donnée de test) : pour la production.
#     bash charger_production.sh
cd "$(dirname "$0")"
for f in 00_installer_applications.py 01_societe_et_factures.py 02_engins.py 03_projets.py \
         04_contacts.py 05_produits.py 06_caisse_mars_2026.py 07_magasin_catalogue.py 08_heures_septembre.py 09_tarifs_engins.py 10_modeles_devis.py 11_corrections_tva_langue.py 12_taches_projets.py 13_delai_45j_approbations.py 13_delai_45j_approbations.py 14_tableau_de_bord_direction.py; do
    echo ""
    echo "================ $f"
    odoo-bin shell < "$f" 2>&1 | grep -v " INFO " | tee -a chargement.log
done
echo ""
echo "================ Terminé. Relisez les résultats ci-dessus (ou chargement.log)."
