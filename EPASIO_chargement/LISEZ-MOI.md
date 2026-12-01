# EPASIO – Scripts de chargement dans Odoo 19

Testés dans cet ordre sur une base Odoo 19 neuve, sans démonstration (comme la production).

## Avant de commencer

1. Dans Odoo > Applications, installer : **Ventes, Achats, Maintenance, Facturation, Projet**, puis
   (sans le filtre « Applications officielles ») **Burkina Faso - Accounting** et **EPASIO - Compléments**.
2. Avec EDITOR, déposer ce dossier dans `src/user`, puis dans le SHELL :

```bash
mv ~/src/user/EPASIO_chargement ~/
cd ~/EPASIO_chargement
```

## Ordre de lancement

| N° | Commande | Ce qu'il fait | Résultat attendu |
|---|---|---|---|
| 1 | `odoo-bin shell < 1_charger_donnees_epasio.py` | Société EPASIO + plan SYSCOHADA, analytique, client, 41 fournisseurs, 60 engins, commande et factures | Facture d'octobre 449 927 274 TTC ; « Données enregistrées. » |
| 2 | `odoo-bin shell < 2_importer_engins_epasio.py` | 10 engins manquants (compacteurs, citernes, Komatsu) | « Total des engins : 70, dont 11 de sous-traitants » |
| 3 | `odoo-bin shell < 3_importer_projets_epasio.py` | Plan « Métiers » et 4 projets (Wona, Bagassi, Manga, Houndé) | 4 projets |
| 4 | `odoo-bin shell < 4_importer_contacts_epasio.py` | Vérifie le client et les fournisseurs (rien à créer après le n°1) | 0 créé : normal |
| 5 | `odoo-bin shell < 5_importer_produits_epasio.py` | Catégories, produits du catalogue, prix par défaut | 17 produits de vente avec prix |
| 6 | `odoo-bin shell < 6_donnees_test_epasio.py` | **TEST seulement** : un mois simulé (26/10 → 25/11/2026) | Facture de test 66 187 970 TTC |
| 7 | `odoo-bin shell < 7_archiver_produits_demo.py` | **Base de développement seulement** : archive les produits de démonstration | — |

Tous les scripts peuvent être relancés sans créer de doublons. Pour effacer les données du n°6 :
mettre `MODE = "supprimer"` dans le fichier et le relancer.

**En production : lancer 1 à 5, pas le 6, pas le 7.**

## Sous-traitants propriétaires de camions (7)

| Sous-traitant | Camions |
|---|---|
| RAMDE | TT19 |
| Sourougou Salifou | TT20, TT21 |
| Lalalé et Frère | TT22 |
| Hassan Nitiema | TT23 |
| Dailiz Transport | TT24, TT25, TT26 |
| Boulangerie Matene Yedan | TT27, TT28 |
| Sahel Innova Plus | TT29 |

Autres fournisseurs chargés (34) : prestataires (BZ Cleaning, Nerwaya Transport Logistics, Don Maike, EOKF,
DONKINO BTP SARL, GTPB, Wendtoin, Entreprise Sombe, EJF, Soludar, Athena Space, GGK Group, LTL, Central des
Affaires, Fluiconecto, Loro Tongo), restauration (Gout d'Afrique), transport du personnel (Wokevoin Bus) et
fournisseurs de pièces (Construction Métallique Wend-Toumdé, Osher Group, Maintenance Solution, Palais des Jantes,
Tans OTF, Auto Master, All Service Africa, Kon Tass Business, ICMG, Ouanga Ablassé, 2S Caterpillar, SFAE,
Yatenga Informatique, Arouneson Global Service, Afrix Pro, G.Z Services).

## Équipements (70 engins, Maintenance > Équipements)

| Catégorie | Engins |
|---|---|
| Dumper articulé (ADT) – 6 | DT-02-EP à DT-07-EP |
| Excavatrice – 4 | EX-01-EP, EX-03-RB-EP, EX-05-EP, EX-06-EP |
| Chargeuse – 6 | WL-02-EP à WL-06-EP, CHARGEUSE 966 CAT |
| Niveleuse – 2 | GR-04-EP, NIVELEUSE 140 H |
| Bulldozer – 9 | BULL D8R CAT 01 à 07, DZ-07-EP, BULL KOMATSU 155A-05 |
| Pelle hydraulique – 2 | PELLE PC 345, PELLE PC 349 |
| Compacteur – 5 | COMPACTEUR SMOOTH 01 à 03, COMPACTEUR SHEEP FOOT 01 et 02 |
| Citerne – 4 | CITERNE A EAU 01 à 03, CITERNE A GASOIL 01 |
| Tour d'éclairage – 2 | LP-01, LP-02 |
| Camion benne – 30 | TT01 à TT30 (TT19 à TT29 : sous-traitants) |

## Produits pour les devis (Ventes > Produits)

| Produit | Unité | Prix par défaut (FCFA HT) |
|---|---|---|
| Location Dumper articulé (ADT) | heure | 126 000 |
| Location Excavatrice | heure | 115 000 |
| Location Chargeuse sur pneus | heure | 99 500 |
| Location Niveleuse (grader) | heure | 69 850 |
| Location Bulldozer | heure | 110 000 |
| Location Pelle hydraulique | heure | 100 000 |
| Location Compacteur | heure | 52 500 |
| Location Citerne à gasoil | heure | 40 500 |
| Location Citerne à eau | heure | 23 750 |
| Location Camion benne | heure | 33 000 |
| Location Tour d'éclairage | jour | 200 000 |
| Flagman / Spotter | jour | 175 000 |
| Mobilisation d'engin | forfait | 1 500 000 |
| Transport de minerais (camion benne) | heure | 33 000 |
| Transport de minerais (à la tonne) | tonne | à fixer |
| Sable (fourniture et livraison) | m³ | à fixer |
| Gravillons (fourniture et livraison) | m³ | à fixer |

Le prix par défaut est le tarif le plus courant des fichiers. Le tarif réel dépend de l'engin et de
l'activité : il se corrige sur chaque ligne de devis, selon le PO de la mine.

## À confirmer avec EPASIO

Propriétaire de TT30 · Komatsu 155A-05 = BULL D8R 05 ? · modèles des dumpers et marque des chargeuses WL ·
prix du sable, des gravillons et du transport à la tonne · clients de Bagassi, Manga et Houndé ·
« Don kino » = « DONKINO BTP SARL » ? · TVA de Nerwaya Transport.
