# EPASIO – Chargement des données dans Odoo 19 (Odoo.sh)

## En une commande

Dans le SHELL d'Odoo.sh :

```bash
cd ~/src/user/EPASIO_chargement
bash charger_developpement.sh     # base de développement : vraies données + données de test
bash charger_production.sh        # production : vraies données seulement
```

Chaque script affiche son résultat ; tout est aussi enregistré dans `chargement.log`.
Les scripts ne recréent jamais ce qui existe déjà : on peut relancer sans risque.

## Les fichiers, dans l'ordre

| Fichier | Contenu | Résultat attendu | Production |
|---|---|---|---|
| `00_installer_applications.py` | Ventes, Achats, Inventaire, Maintenance, Facturation, Projet, Employés, comptabilité Burkina Faso, EPASIO - Compléments, EPASIO - Magasin | « Applications installées. » | Oui |
| `01_societe_et_factures.py` | Société EPASIO (SYSCOHADA, XOF, TVA 18 %), sites et activités, SEMAFO, 41 fournisseurs et RIB, facture N°85, factures de septembre, factures de pièces, paiements et retenues | « TTC 449 927 274 FCFA » | Oui |
| `02_engins.py` | 70 engins (dont 11 de sous-traitants) | « 70, dont 11 de sous-traitants » | Oui |
| `03_projets.py` | Plan Métiers et 4 projets : Wona (SEMAFO), Bagassi, Manga, Houndé | « 4 projet(s) » | Oui |
| `04_contacts.py` | Contrôle des contacts (déjà créés par 01) | « Contacts enregistrés. » | Oui |
| `05_produits.py` | 18 produits de vente et prix par défaut | « Produits enregistrés. » | Oui |
| `06_caisse_mars_2026.py` | Caisse de mars 2026 (Caisse.xlsx) : 286 mouvements, chaque dépense sur son site | « solde final 2 368 575 FCFA … OK » | Oui |
| `07_magasin_catalogue.py` | Entrepôt, opération « Sortie magasin », 26 articles du magasin (sans stock) | « Magasin enregistré (catalogue) » | Oui |
| `08_heures_septembre.py` | Heures de septembre : factures SEMAFO 75 à 84 détaillées engin par engin (heures × prix), commandes d'achat des 7 sous-traitants avec les heures des camions TT19 à TT29 ; active la colonne « Unité » | « Heures enregistrées. » | Oui |
| `09_tarifs_engins.py` | Prix de l'heure de chaque engin (factures d'octobre, sinon septembre) et article de location ; relie les lignes déjà chargées à leur engin sans changer les prix | « Prix des engins enregistrés » | Oui |
| `10_modeles_devis.py` | 6 modèles de devis, sans engins pré-remplis (sections, conditions, validité) | « Modèles de devis enregistrés » | Oui |
| `11_corrections_tva_langue.py` | TVA forcée hors taxes, français (France) pour tous, nettoyage de la fiche société | « Corrections enregistrées » | Oui |
| `12_taches_projets.py` | 5 tâches récurrentes par projet (relevés, heures sous-traitants, facture mine, retenues, documents), étapes À faire / En cours / Fait | « Tâches des projets enregistrées » | Oui |
| `13_delai_45j_approbations.py` (lancé 2 fois) | DAF : échéance fournisseurs à 45 jours ; application Approbations et catégorie « Décaissement » validée par le DG | « Réglages de la DAF enregistrés » | Oui |
| `14_tableau_de_bord_direction.py` | Application « Direction » pour le DG : chiffre d'affaires, heures et carburant, consommations, revenus et coûts par site, encaissements, dettes, décaissements à valider, achats | « Application « Direction » enregistrée » | Oui |
| `15_import_suivi_journalier.py` | Importe le fichier Excel « Suivi_Journalier*.xlsx » de l'assistante : engins (par code), prix de l'heure par activité, relevés jour par jour (heures, carburant, huile, pneus), coûts ; prix du carburant | Synthèse identique à la feuille Synthèse du fichier | Si fichier fourni |
| `DEV_supprimer_donnees_demo.py` | Supprime les factures et archive les produits de démonstration d'Odoo | « Produits de démonstration archivés » | **Non** |
| `TEST_1_location_novembre.py` | Mois de location fictif (26/10 – 25/11/2026) : commande SEMAFO, sous-traitant RAMDE, 81 relevés, maintenance, documents, retenue | « Données de TEST créées » | **Non** |
| `TEST_2_magasin.py` | Magasin fictif : stock de départ, achat de pneus reçu, 20 sorties sur 9 engins, alertes de minimum | « Magasin de test enregistré » | **Non** |

Les fichiers `DEV_` et `TEST_` ne doivent **jamais** être lancés en production.
`TEST_1` peut être effacé (mettre `MODE = "supprimer"` et relancer) ; les mouvements de stock de `TEST_2` ne peuvent pas l'être.

## Prérequis

Les dossiers `epasio_complements` et `epasio_magasin` doivent être dans `src/user` (à côté de ce dossier).

## Rappels

- Dépôt GitHub en **privé** : les scripts contiennent des RIB et des montants.
- Ne pas mettre de fichiers .zip ou .xlsx dans le dépôt.
- Avant un push, réglage de la branche : **« Update previous build »**, sinon la base repart de zéro.
- Factures historiques : soit en écritures ouvertes (script 01), soit en soldes d'ouverture, jamais les deux.

## Points à confirmer avec EPASIO

Propriétaire de TT30 ; Komatsu 155A-05 ou BULL D8R 05 ; modèles des dumpers ; marque des chargeuses ;
prix du sable, des gravillons et du transport à la tonne ; clients de Bagassi, Manga et Houndé ; 4e projet ;
Don kino ; TVA de Nerwaya ; tarif journalier ou horaire ; nombre de citernes à gasoil ;
classement des dépenses de caisse par le comptable ; stock de départ réel du magasin (fichier du logisticien).

## Fichiers Excel

Ne jamais enregistrer les fichiers .xlsx sur GitHub : `echo "*.xlsx" >> ~/src/user/.gitignore`.
