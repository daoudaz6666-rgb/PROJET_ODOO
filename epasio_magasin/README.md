# EPASIO - Magasin (Odoo 19)

Complète l'application Inventaire standard pour le logisticien :

- opération « Sortie magasin » dans chaque entrepôt, avec un champ **Engin** obligatoire ;
- le site de l'engin est repris automatiquement sur le bon ;
- rapport **Inventaire > Rapports > Consommations par engin** (tableau croisé engin × mois, liste, graphique),
  regroupable par engin, site, article, catégorie, mois et année ;
- bouton **Consommations** sur la fiche de chaque engin (Maintenance > Équipements).

Tout le reste est standard : réceptions d'achats, stock restant, règles de stock minimum, inventaires physiques.
Dépend de : stock, stock_account, purchase_stock, maintenance, epasio_complements.

## Version 1.1 : imputation automatique au projet

Quand l'engin est choisi sur un bon « Sortie magasin », le **projet** est rempli automatiquement :
c'est le projet dont le compte analytique est le site actuel de l'engin (ex. engin à Wona → Projet Wona).
À la validation, la valeur des articles sortis est imputée au projet (écriture analytique) et apparaît
dans **Projet > Rentabilité > Autres coûts**. Un engin sans site bloque la validation avec un message.
