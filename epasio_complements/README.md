# EPASIO – Compléments (Odoo 19)

Petit module qui complète les applications standard (Ventes, Achats, Maintenance, Facturation).
Il ne remplace rien : la facturation des mines, le contrôle des sous-traitants, les retenues et
la comptabilité restent dans le standard.

| Ajout | Où dans Odoo |
|---|---|
| Relevé journalier par engin : heures, carburant, état, opérateur, site, activité | Maintenance > Relevés > Relevés journaliers |
| Les heures s'ajoutent automatiquement à la **quantité livrée** de la ligne de commande client (facture de la mine) et à la **quantité reçue** de la ligne de commande fournisseur (sous-traitant), pour les lignes en heures **pas encore facturées** (une période close ou une commande historique n'est jamais modifiée) | Automatique |
| Synthèse heures et carburant par activité, engin et mois ; consommation L/h | Maintenance > Relevés > Synthèse des relevés |
| Compteur d'heures et demande de maintenance préventive tous les N heures | Fiche engin > onglet « Affectation et heures » (tâche planifiée quotidienne) |
| Documents à échéance (assurance, visite technique, permis, visite médicale) avec activité 30 jours avant | Maintenance > Relevés > Documents à échéance ; fiche engin |
| Division fiscale et régime d'imposition sur les contacts ; RCCM, IFU, division et régime imprimés sur la facture | Contact > onglet « Mentions fiscales » ; facture standard |

## Utilisation

1. Sur chaque engin (Maintenance > Équipements), onglet « Affectation et heures » : indiquer le site, l'activité,
   la ligne de la commande client de la mine et, pour un engin de sous-traitant, la ligne de la commande fournisseur.
2. Chaque jour, saisir les relevés : l'affectation de l'engin est proposée automatiquement.
3. En fin de période, facturer la commande client : la quantité livrée = total des heures relevées.

## Installation sur Odoo.sh

Copier le dossier `epasio_complements/` à la racine du dépôt (`src/user`), commiter, pousser
(`odoosh-push`), puis Applications > Mettre à jour la liste > installer « EPASIO - Compléments ».

## Lignes de location (version 1.1)

Sur les devis, commandes clients, factures et commandes fournisseurs, trois colonnes avant la quantité :
**Engin**, **Nb engins**, **Heures**. Choisir l'engin propose son article et son prix de l'heure
(fiche de l'engin, onglet « Affectation et heures »). Quantité = Nb engins × Heures, donc
Total = Nb engins × Heures × Prix de l'heure. Les colonnes Nb engins et Heures figurent aussi sur la facture imprimée.
