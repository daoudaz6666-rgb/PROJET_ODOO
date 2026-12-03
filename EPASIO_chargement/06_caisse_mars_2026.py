# -*- coding: utf-8 -*-
"""
8 - Caisse de mars 2026 (tenue par Joëlle Sanou) : dépenses rattachées aux sites et donc aux projets.
Source : Caisse.xlsx (286 mouvements du 02/03/2026 au 31/03/2026).

Ce que fait le script, dans la société EPASIO :
  - journal de caisse « Caisse » (créé s'il n'existe pas) ;
  - un relevé de caisse « Caisse mars 2026 » avec une ligne par mouvement de l'Excel ;
  - chaque dépense passe dans un compte de charge SYSCOHADA selon son libellé
    et porte le compte analytique du site (Wona, Bagassi, Manga, Houndé, Bureau) ;
    les projets étant liés à ces comptes analytiques, les dépenses remontent dans chaque projet ;
  - les ravitaillements de caisse et le solde d'ouverture passent en 585 (virements de fonds),
    à rapprocher avec les retraits de la banque.

Solde final attendu : 2 368 575 FCFA (celui de l'Excel).

À lancer dans le SHELL Odoo.sh, depuis le dossier EPASIO_chargement :
    odoo-bin shell < 06_caisse_mars_2026.py
Pour effacer et recommencer : mettre MODE = "supprimer", relancer, puis remettre MODE = "creer".
"""
import re
import unicodedata
from collections import defaultdict

MODE = "creer"          # "creer" ou "supprimer"
NOM_RELEVE = "Caisse mars 2026 (J. Sanou)"
SOLDE_FINAL_EXCEL = 2368575

company = env["res.company"].search([("name", "=", "EPASIO")], limit=1) or env.company
env = env(context=dict(env.context, allowed_company_ids=company.ids, tracking_disable=True))
print("Société utilisée :", company.name)

Statement = env["account.bank.statement"]
releve = Statement.search([("name", "=", NOM_RELEVE), ("company_id", "=", company.id)], limit=1)

if MODE == "supprimer":
    if releve:
        moves = releve.line_ids.move_id
        moves.button_draft()
        moves.with_context(force_delete=True).unlink()
        releve.unlink()
        env.cr.commit()
        print("Relevé « %s » supprimé." % NOM_RELEVE)
    else:
        print("Rien à supprimer.")
    raise SystemExit

if releve:
    raise SystemExit("Le relevé « %s » existe déjà (%d lignes) : rien n'est recréé. "
                     "Mettez MODE = \"supprimer\" pour le refaire." % (NOM_RELEVE, len(releve.line_ids)))


def fcfa(x):
    return "{:,.0f}".format(x).replace(",", " ")


def norm(t):
    t = unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().lower()
    return " ".join(t.split())


# ---------------------------------------------------------------- comptes
Account = env["account.account"].with_company(company)


def compte(code):
    acc = Account.search([("code", "=", code)], limit=1)
    if not acc:
        acc = Account.search([("code", "=", "638800")], limit=1)
    return acc


# (motif dans le libellé, code du compte, rubrique). Le premier motif qui correspond l'emporte.
REGLES = [
    (r"salaire", "422000", "Salaires OM (versés, à rapprocher de la paie)"),
    (r"^dg( a .*)?$", "462100", "Retraits DG (compte courant, à justifier)"),
    (r"caisse bagassi", "585000", "Alimentation caisse Bagassi"),
    (r"ravitaillement|depot pour|solde d'ouverture", "585000", "Approvisionnement de la caisse"),
    (r"repas|restauration|ramadan|sucre|nescafe", "663800", "Repas et restauration du personnel"),
    (r"loyer|logement", "622200", "Loyers (logements, bureaux)"),
    (r"location", "622300", "Location de matériel (grue, groupe, poste à souder)"),
    (r"visite medicale|soins", "638800", "Frais médicaux du personnel"),
    (r"assurance", "625200", "Assurances"),
    (r"visite technique|tvm", "638800", "Visites techniques et vignettes"),
    (r"ticket|frais de route|transport (pour|de 2 op)", "614000", "Transport du personnel"),
    (r"porte ?char|peage|transport|envoi|envoie|deplacer", "618200", "Transport d'engins et de matériel"),
    (r"granite", "601100", "Achat de granite (revente)"),
    (r"plate-forme", "605800", "Travaux (plate-forme)"),
    (r"filtre|batterie|pompe|pneu|godet|demarreur|capteur|alternateur|membrane|boulon|roulement|ampoule"
     r"|fusible|relais|bielle|klaxon|colier|collier|raccord|mano|bouton|tube|taclametre|ben disque"
     r"|appareil|bague|crochet|meche|clef", "605800", "Pièces de rechange"),
    (r"huile", "604100", "Huiles et lubrifiants"),
    (r"carburant|gasoil|gazoil", "604200", "Carburant"),
    (r"soudure|repar|lavage|mecani|mecano|electricien|electricite sur|forgeron|tourneur|vulganisateur"
     r"|maintenance|intervention|travail|travaux|tavaux|instalation|plombien|supression|collage"
     r"|serrage|tracker|piedzometre", "624200", "Entretien et réparation"),
    (r"epi|gants|lunettes|drapeau", "605600", "EPI et petit équipement"),
    (r"pioche|pelle|torcon|torchon|bidon|ralonge|extincteur|regulateur|cracheur|teflon|colle|calendre"
     r"|baguette|omo|alcool", "605600", "Petit équipement et consommables"),
    (r"\beau\b|lafi", "605100", "Eau"),
    (r"sonabel|electricite", "605200", "Électricité (et eau ONEA)"),
    (r"unites|wifi", "628100", "Téléphone et internet"),
    (r"papier|ram |fournitures|copies", "604700", "Fournitures de bureau"),
    (r"gaz", "605300", "Gaz"),
    (r"journalier|operat", "661100", "Main-d'œuvre journalière"),
    (r"vigile|salubrite", "638800", "Gardiennage et salubrité"),
    (r"facture", "605800", "Factures fournisseurs payées en caisse (à vérifier)"),
]
REGLE_DEFAUT = ("638800", "Autres dépenses (à préciser)")


def classer(libelle):
    n = norm(libelle)
    for motif, code, rubrique in REGLES:
        if re.search(motif, n):
            return code, rubrique
    return REGLE_DEFAUT


# ---------------------------------------------------------------- analytique
Analytic = env["account.analytic.account"]
plan_sites = env["account.analytic.plan"].search([("name", "=", "Sites")], limit=1)
SITES = {}
for nom in ["Wona", "Bagassi", "Manga", "Houndé", "Bureau"]:
    acc = Analytic.search([("name", "=", nom), ("plan_id", "=", plan_sites.id),
                           ("company_id", "in", [company.id, False])], limit=1)
    if not acc:
        raise SystemExit("Compte analytique « %s » introuvable : lancez d'abord les scripts 01 et 03." % nom)
    SITES[nom] = acc

# ---------------------------------------------------------------- journal de caisse
Journal = env["account.journal"]
journal = (Journal.search([("type", "=", "cash"), ("name", "ilike", "caisse"), ("company_id", "=", company.id)], limit=1)
           or Journal.search([("type", "=", "cash"), ("company_id", "=", company.id)], limit=1))
if not journal:
    code = "CAI"
    while Journal.search_count([("code", "=", code), ("company_id", "=", company.id)]):
        code = code + "1"
    journal = Journal.create({"name": "Caisse", "type": "cash", "code": code, "company_id": company.id})
    print("Journal créé : %s (%s)" % (journal.name, journal.code))
else:
    print("Journal utilisé : %s (%s)" % (journal.name, journal.code))

LIGNES = [
    (14, '2026-03-02', "Solde d'ouverture", 4285285, None, ''),
    (15, '2026-03-03', 'Paiement de 12 Journaliers autres depenses a completer', -200000, 'Bureau', ''),
    (16, '2026-03-03', "Achat d'huile pour complement", -45000, 'Manga', ''),
    (17, '2026-03-03', 'Unités pour le personnel', -470000, 'Bureau', ''),
    (18, '2026-03-03', 'Reglement de facture pour achat de ram de papier', -68000, 'Bagassi', ''),
    (19, '2026-03-03', 'Reglement de la facture de monsieur yé', -750000, 'Bagassi', 'Loyer janvier fevrier mars'),
    (20, '2026-03-03', 'Repas du 03/03/2026', -4000, 'Bureau', ''),
    (21, '2026-03-03', 'Reglement de facture de restauration a Manga', -851000, 'Manga', "Factures 2 et 3 reglée jusqu'au 17 janvier"),
    (22, '2026-03-03', 'Rembourssement de la reparation de BJ Mr Kambou', -185000, 'Bagassi', ''),
    (23, '2026-03-03', 'Mr Kambou Elisé', -50000, 'Bagassi', ''),
    (24, '2026-03-03', 'Mr Kambou Arthur', -200000, 'Bureau', ''),
    (25, '2026-03-03', 'Hien Oscar', -50000, 'Bagassi', ''),
    (26, '2026-03-03', 'Achat de Tete de drapeau et lunettes noirs', -155000, 'Wona', ''),
    (27, '2026-03-03', "Travail de l'electricien sur la benne 17", -23000, 'Bagassi', ''),
    (28, '2026-03-03', 'Dernier paiement au tourneur pour travail sur benne 17', -100000, 'Bagassi', ''),
    (29, '2026-03-03', 'Confection de deux bagues pour les axes arrieres de la benne', -60000, 'Bagassi', ''),
    (30, '2026-03-03', 'Paiement pour reparation de la vitre de la chargeuse', -225000, 'Wona', ''),
    (31, '2026-03-03', 'Paiement facture sonabel et Onea', -293001, 'Bureau', 'Sonabel payé pour janvier et fevrier Onea payé pour janvier'),
    (32, '2026-03-03', 'Achat de deux klaxon rondes pour hounde', -15000, 'Houndé', ''),
    (33, '2026-03-04', "Soudure a gaz d'embou de flexible du grader 140H", -5000, 'Wona', ''),
    (34, '2026-03-04', 'Lavage de grader 140H', -20000, 'Wona', ''),
    (35, '2026-03-04', 'Lavage de chargeuse 980G', -28000, 'Wona', ''),
    (36, '2026-03-04', 'Lavage de LV1,3 et 4', -6000, 'Wona', ''),
    (37, '2026-03-04', "Achat d'alcool medical", -1000, 'Wona', ''),
    (38, '2026-03-04', 'Achat de pioche', -3000, 'Wona', ''),
    (39, '2026-03-04', 'Achat de pelle', -7000, 'Wona', ''),
    (40, '2026-03-04', 'Lavage de la benne 17', -15000, None, ''),
    (41, '2026-03-04', 'Achat de calendre a coller', -10000, None, ''),
    (42, '2026-03-04', 'DG', -275000, None, ''),
    (43, '2026-03-04', 'Ravitaillement pour salaire OM', 6000000, None, ''),
    (44, '2026-03-04', 'Salaire OM Payés', -3020459, None, ''),
    (45, '2026-03-04', 'Achat de 200 tonnes de granite', -2100000, 'Bagassi', ''),
    (46, '2026-03-04', 'Paiement pour tracker la BJ de wahlid en panne a Boromo', -30000, 'Bagassi', ''),
    (47, '2026-03-04', 'Paiement de carburant pour BJ de ouaga a Houndé puis a wona', -35000, 'Houndé', ''),
    (48, '2026-03-04', 'Repas du 04/03/2026', -5000, 'Bureau', ''),
    (49, '2026-03-04', '2em paiement pour porte char ferdycat', -350000, 'Bagassi', ''),
    (50, '2026-03-04', 'Repas du 02 et 04/03/2026', -20000, 'Bureau', ''),
    (51, '2026-03-05', 'Loyer de 2 maisons pour les stagiaires', -50000, 'Bagassi', ''),
    (52, '2026-03-05', 'Transport pour operateur qui va a manga', -5000, 'Manga', ''),
    (53, '2026-03-05', "Achat d'EPI pour 1 Operateur", -20000, 'Manga', ''),
    (54, '2026-03-05', 'Paiement pour instalation de conteneur a manga', -35350, 'Manga', ''),
    (55, '2026-03-05', 'Visite medicale Sawadogo daniel', -60000, 'Manga', ''),
    (56, '2026-03-05', 'Agent de salubrité', -3000, 'Bureau', ''),
    (57, '2026-03-05', 'Reparation de la pick up des mecaniciens', -10000, 'Manga', ''),
    (58, '2026-03-05', 'Paiement du Peage pour les 8 camions parti charge du granite', -96000, 'Bagassi', ''),
    (59, '2026-03-05', 'Caisse bagassi', -200000, 'Bagassi', ''),
    (60, '2026-03-05', 'Paiement au plombien pour achat de blonds et reparation du robinet', -5000, 'Bureau', ''),
    (61, '2026-03-05', 'Paiement assurance de la benne 17', -89500, 'Bagassi', ''),
    (62, '2026-03-05', "Frais de route et intervention pour pick up qui n'a pas de visite technique", -10000, 'Wona', ''),
    (63, '2026-03-05', 'Achat de raccord de gasoil pour citern a eau', -2000, 'Wona', ''),
    (64, '2026-03-05', 'Ravitaillement caisse', 3000000, None, "3 millions de l'agrement"),
    (65, '2026-03-06', 'Soudure sur la portière du bus', -6255, 'Manga', ''),
    (66, '2026-03-06', "Achat d'eau", -15000, 'Manga', ''),
    (67, '2026-03-06', 'Repas du 05 et 06/03/2026', -24000, 'Bureau', ''),
    (68, '2026-03-06', 'Frais de route de wona a ouaga', -10000, 'Wona', ''),
    (69, '2026-03-06', 'Paiement pour repartion de la pick up des mecaniciens', -10000, 'Wona', ''),
    (70, '2026-03-06', 'Paiement au vulganisateur pour echange des pneus sur la 980', -25000, 'Houndé', ''),
    (71, '2026-03-06', 'Loyer mois de fevrier', -50000, 'Houndé', '1 maison a Hounde'),
    (72, '2026-03-06', 'Collage de Ferado ben 16 bon 21', -35000, None, ''),
    (73, '2026-03-06', 'DG a Amza', -200000, None, ''),
    (74, '2026-03-07', 'Ravitaillement de caisse', 5000000, None, ''),
    (75, '2026-03-07', 'Paiement restant des salaires OM', -5792038, None, ''),
    (76, '2026-03-07', 'Paiement a un operatuer pour travail sur engin EPASIO', -20000, 'Wona', ''),
    (77, '2026-03-07', 'Lavage complet de la pelle 349 EPASIO', -20000, 'Wona', ''),
    (78, '2026-03-07', "Soudure a gaz de l'embout du flexible de la chargeuse", -1500, 'Wona', ''),
    (79, '2026-03-07', 'lavage du radiateur du bull EPASIO', -5000, 'Wona', ''),
    (80, '2026-03-07', "Soudure a gaz du toyaux d'echapement pour bull 02", -5515, 'Wona', ''),
    (81, '2026-03-07', 'Carburant a Abdou pour conduire le travailleur de BKE a Wona', -40000, 'Wona', ''),
    (82, '2026-03-07', 'Reparation de groupe electrogène et pompe a eau', -342000, 'Bagassi', ''),
    (83, '2026-03-08', 'Reparation de la Toyota Hilux de hassan', -500000, 'Bagassi', ''),
    (84, '2026-03-08', "Achat d'eau pour l'equipe de Hounde", -7200, 'Houndé', ''),
    (85, '2026-03-08', 'loyer pour les Ghaneens et equipe Epasio', -100000, 'Houndé', ''),
    (86, '2026-03-08', 'Repas de la semaine equipe a Hounde', -201000, 'Houndé', ''),
    (87, '2026-03-08', 'Paiement a abdou pour panne survenue en route', -20000, 'Wona', ''),
    (88, '2026-03-08', 'Achat de baguette et carburant + poudre a soudure', -12048, 'Manga', ''),
    (89, '2026-03-08', 'Paiement au mecanicien pour monter le cloison de la 980 G', -20000, 'Houndé', ''),
    (90, '2026-03-09', "Achat d'un paquet d'ampoule H4", -30120, 'Bagassi', ''),
    (91, '2026-03-09', 'Paiement a BKE pour reparation de pelle 349', -300000, 'Wona', ''),
    (92, '2026-03-09', 'Location de benne grue', -50000, 'Bagassi', ''),
    (93, '2026-03-09', 'Carburant aller de porte char sur wona', -150600, 'Wona', ''),
    (94, '2026-03-09', 'Visite medicale compaoré Adam', -60000, 'Manga', ''),
    (95, '2026-03-10', "Achat d'eau", -25000, 'Wona', ''),
    (96, '2026-03-10', 'Achat de torcons', -15000, 'Wona', ''),
    (97, '2026-03-10', 'Achat de meche a coller pour pneumaticien', -5000, 'Wona', ''),
    (98, '2026-03-10', 'Achat de collier pour chargeuse 980G', -5000, 'Wona', ''),
    (99, '2026-03-10', 'Lavage de la culasse de bull D8R Epasio', -5530, 'Wona', ''),
    (100, '2026-03-10', 'Achat de Capteur pour pelle 4', -65000, 'Bagassi', 'A Backcharger'),
    (101, '2026-03-10', 'Caisse Bagassi', -100000, 'Bagassi', ''),
    (102, '2026-03-10', 'Ravitaillement de la caisse', 4500000, None, ''),
    (103, '2026-03-11', 'Electricien', -10000, 'Bureau', ''),
    (104, '2026-03-11', 'Repas du 09 et 10 Mars 2026', -16000, 'Bureau', ''),
    (105, '2026-03-11', "Achat d'eau LAFI", -5000, 'Bureau', ''),
    (106, '2026-03-11', 'Visite medicale Bouda Lassane', -60000, None, ''),
    (107, '2026-03-11', "Reglement de facture d'EPI", -210000, 'Wona', 'Achat de gants americain'),
    (108, '2026-03-11', "Achat d'eau", -15000, 'Manga', ''),
    (109, '2026-03-11', 'Visite medicale Baga Jean Paul', -60000, None, ''),
    (110, '2026-03-11', 'Visite medicale Ouedraogo Nagomsiba', -60000, None, ''),
    (111, '2026-03-11', 'Visite technique des camions', -10000, 'Wona', ''),
    (112, '2026-03-11', 'Repas DG', -5000, 'Bureau', ''),
    (113, '2026-03-11', 'Rembourssement de ticket Pingdewende Salif', -14000, 'Manga', ''),
    (114, '2026-03-11', 'Rembourssement de ticket Ouedraogo Aly', -28000, 'Manga', ''),
    (115, '2026-03-11', 'Rembourssement de ticket Ouedraogo Boureima', -14000, 'Manga', ''),
    (116, '2026-03-11', 'Rembourssement de ticket Ouedraogo Sekou', -10500, 'Manga', ''),
    (117, '2026-03-11', 'Rembourssement de ticket Bamogo Issa', -5000, 'Manga', ''),
    (118, '2026-03-11', 'Repas du 11/03/2026', -11000, 'Bureau', ''),
    (119, '2026-03-12', 'Paiement de wifi', -25000, 'Bureau', ''),
    (120, '2026-03-12', 'Soudure de la citerne a eau', -75000, 'Manga', ''),
    (121, '2026-03-12', 'Achat de pompe de bull D8R', -800000, 'Wona', ''),
    (122, '2026-03-12', "Paiement d'assurance", -320740, None, ''),
    (123, '2026-03-13', 'Chargement de gaz', -11000, 'Bureau', ''),
    (124, '2026-03-13', 'Visite medicale de Nikiema Nadine', -60000, 'Manga', ''),
    (125, '2026-03-13', 'Visite medicale Ouedraogo sidiki', -60000, 'Manga', ''),
    (126, '2026-03-13', 'Caisse bagassi', -200000, 'Bagassi', ''),
    (127, '2026-03-13', 'Achat pou boulons pour la 980', -6000, 'Houndé', ''),
    (128, '2026-03-13', 'Visite medicale Sawadogo Kabirou', -60000, 'Bureau', ''),
    (129, '2026-03-13', 'Argent de carburant a mm Zoundie pour deplacer sa citerne', -70000, 'Manga', ''),
    (130, '2026-03-13', 'Repas du 12/03/2026', -16000, 'Bureau', ''),
    (131, '2026-03-13', 'Rembourssement ticket de Nadine', -5000, 'Manga', ''),
    (132, '2026-03-13', 'Rembourssement ticket de Ouedraogo Sidiki', -12000, 'Manga', ''),
    (133, '2026-03-13', 'Rembourssement Carburant Kambiré Enock', -30000, 'Bagassi', ''),
    (134, '2026-03-13', 'Achat de 4 baguettes', -90000, 'Bagassi', ''),
    (135, '2026-03-13', 'Soudure sur motopompe', -60000, 'Bagassi', ''),
    (136, '2026-03-13', 'Location de benne grue pour soulever moto pompe', -50000, 'Bagassi', ''),
    (137, '2026-03-13', 'Repas du 13/03/2026', -9000, 'Bureau', ''),
    (138, '2026-03-14', "Achat d'huile pour complement", -45000, 'Manga', ''),
    (139, '2026-03-14', "Restauration des ghanneens et de l'equipe EPASIO pour la semaine", -180000, 'Houndé', ''),
    (140, '2026-03-14', "Achat d'eau", -13200, 'Houndé', ''),
    (141, '2026-03-14', 'Achat d"electricité', -16800, 'Houndé', ''),
    (142, '2026-03-14', 'Carburant de la semaine', -30000, 'Houndé', ''),
    (143, '2026-03-14', 'Achat de 2 batteries pour benne 11 et 2 pour la benne 16', -300000, 'Wona', ''),
    (144, '2026-03-14', 'Visite technique et carburant pour benne 11', -76760, 'Bagassi', ''),
    (145, '2026-03-14', 'Carburant a Derra pour aller voir le dumper a bagassi', -50000, 'Bagassi', ''),
    (146, '2026-03-15', "Achat d'ampoule et main d'œuvre pour travail sur la benne qui est allée en visite", -12000, 'Bagassi', ''),
    (147, '2026-03-15', 'Paiement pour Location de benne grue pour transport de motopompe', -350000, 'Bagassi', ''),
    (148, '2026-03-15', 'Paiement a operateur Mambone Prosper pour travail sur compacteur de EPASIO', -20000, 'Wona', ''),
    (149, '2026-03-15', 'Soudure et serrage du verin de la pelle 345 EPASIO', -15000, 'Wona', ''),
    (150, '2026-03-15', 'Achat de colle melange aradite pour pelle 345', -3000, 'Wona', ''),
    (151, '2026-03-15', 'Achat de roulement de la lv des superviseurs', -10000, 'Wona', ''),
    (152, '2026-03-15', 'Lavage de la chargeuse 980', -25000, 'Wona', ''),
    (153, '2026-03-15', 'Lavage de la pelle 345', -20000, 'Wona', ''),
    (154, '2026-03-15', 'Soudure de la benne remplacant TT11', -15000, 'Wona', ''),
    (155, '2026-03-15', "Achat d'eau", -25000, 'Wona', ''),
    (156, '2026-03-15', 'Achat de sucre et nescafe Wona', -132000, 'Wona', ''),
    (157, '2026-03-15', "Achat d'omo", -7000, 'Wona', ''),
    (158, '2026-03-15', "Soudure de tuyau d'echappement de la pelle 345", -16550, 'Wona', ''),
    (159, '2026-03-15', 'Achat de bielle et filtre pour groupe electrogène', -32500, 'Bagassi', ''),
    (160, '2026-03-16', 'Ravitaillement de la caisse', 6000000, None, ''),
    (161, '2026-03-16', "Frais de carburant pour envoyer les dents et d'autres pièces a Hounde", -35000, 'Houndé', ''),
    (162, '2026-03-16', 'Transport de 2 trour a lumière pour ouaga', -50000, 'Bagassi', ''),
    (163, '2026-03-16', 'Appareil de commande de citerne a eau', -55000, 'Manga', ''),
    (164, '2026-03-16', 'Achat de filtre a gazoil et filtre a huile pour Bj', -14000, 'Manga', ''),
    (165, '2026-03-16', 'Repas du 16/03/2026', -16000, 'Bureau', ''),
    (166, '2026-03-17', 'Achat de membrane pour dumper', -150000, 'Wona', ''),
    (167, '2026-03-17', 'Soudure de support de compresseur', -5000, 'Wona', ''),
    (168, '2026-03-17', 'Lavage de bull EPASIO', -20000, 'Wona', ''),
    (169, '2026-03-17', 'Loyer de fevrier 10 maison wona', -424190, 'Wona', '4 maisons pour HSE,Superviseurs, Ingenieurs, et magasinières 5 maisons pour chauffeurs, operateurs et une maison pour les mecaniciens'),
    (170, '2026-03-17', 'Frais de route ouedraogo Tasséré pour venir prendre des pneus', -10000, 'Bagassi', ''),
    (171, '2026-03-17', 'Avance pour realisation de plate-forme', -451800, 'Manga', ''),
    (172, '2026-03-17', "Achat d'eau", -25000, 'Wona', ''),
    (173, '2026-03-17', 'Rembourssement Ticket Sawadogo Drissa', -10000, 'Houndé', ''),
    (174, '2026-03-17', 'Porte char pour deplacer le bull de bagassi a Houndé', -630000, 'Houndé', ''),
    (175, '2026-03-17', "Paiement d'un bidon d'huile pour complement", -45000, 'Manga', ''),
    (176, '2026-03-17', 'Achat de demarreur pelle 4', -150000, 'Bagassi', 'A back charger Soludar'),
    (177, '2026-03-17', "Transport de barique d'huile a manga", -22000, 'Manga', ''),
    (178, '2026-03-17', 'Location de benne grue pour envoyer les huiles a wona', -350000, 'Wona', ''),
    (179, '2026-03-17', 'Paiement de pompe pour pelle', -300000, 'Bagassi', 'A back charger Soludar'),
    (180, '2026-03-17', 'Frais de route et intervention pour citerne a gasoil qui rentre a ouaga', -30000, 'Bagassi', ''),
    (181, '2026-03-17', 'Repas du 17/03/2026', -22000, 'Bureau', ''),
    (182, '2026-03-18', 'DG', -200000, None, ''),
    (183, '2026-03-18', 'Paiement a valian pour intervention policière', -12000, 'Houndé', ''),
    (184, '2026-03-18', "Achat d'eau", -15000, 'Manga', ''),
    (185, '2026-03-18', 'Achat de fournitures pour bureau', -19500, 'Bureau', 'Post it,surligneur bics marqueur'),
    (186, '2026-03-18', 'Rembourssement ticket de Ouedraogo Nourou', -21000, 'Bagassi', ''),
    (187, '2026-03-18', 'Rembourssement ticket de Ouedraogo Rasmane', -10500, 'Bagassi', ''),
    (188, '2026-03-18', 'Rembourssement ticket de Sawadogo Alaye', -8500, 'Bagassi', ''),
    (189, '2026-03-18', 'Repas du 18/03/2026', -20000, 'Bureau', ''),
    (190, '2026-03-19', 'Repas du 19/03/2026', -18000, 'Manga', ''),
    (191, '2026-03-19', "Achat d'alternateur pour Pick up", -65000, 'Manga', ''),
    (192, '2026-03-19', 'Achat de deux filtres pour vidange', -14000, 'Manga', ''),
    (193, '2026-03-19', '2em paiement pour realisation de plate-forme', -50200, 'Manga', ''),
    (194, '2026-03-19', 'DG', -90000, None, ''),
    (195, '2026-03-19', 'Loyer de maisons a manga', -241000, 'Manga', '3 maisons pour fevrier et Mars'),
    (196, '2026-03-19', 'Ravitaillement de la caisse', 3000000, None, ''),
    (197, '2026-03-19', 'Soudure a houndé', -75000, 'Houndé', 'A couper chez Soludar'),
    (198, '2026-03-19', 'Argent pour les repas de Ramadan Manga', -100000, 'Manga', ''),
    (199, '2026-03-19', 'Argent pour les repas de Ramadan Bagassi', -750000, 'Bagassi', ''),
    (200, '2026-03-20', 'Argent pour les repas de Ramadan wona', -500000, 'Wona', ''),
    (201, '2026-03-20', 'Restauration des ghanneens', -66000, 'Houndé', ''),
    (202, '2026-03-20', 'Achat de carburant pour pick up a Houndé', -75000, 'Houndé', ''),
    (203, '2026-03-20', 'Paiement de loyer des ghaneens a ouaga', -30000, 'Houndé', ''),
    (204, '2026-03-20', 'Transport de 2 operateurs de Houndé a ouaga', -10000, 'Houndé', ''),
    (205, '2026-03-20', "Paiement pour travail d'electricité sur gradeur et citerne", -65000, 'Manga', ''),
    (206, '2026-03-20', "Achat d'huile 98 pour dumper volvo", -118500, 'Bagassi', ''),
    (207, '2026-03-21', 'Paiement du portechar pour transporter bull de wona a ouaga', -325000, 'Wona', ''),
    (208, '2026-03-21', 'Argent pour les repas de Ramadan a Houndé', -100000, 'Houndé', ''),
    (209, '2026-03-21', 'Frais de reparation du piedzometre endommagé', -25000, 'Wona', ''),
    (210, '2026-03-21', 'Achat de tube acier pour protection de la cage a pneu', -4540, 'Wona', ''),
    (211, '2026-03-21', 'Paiement a operateur Mambone Prosper pour travail le 20', -10000, 'Wona', ''),
    (212, '2026-03-21', 'Supression de tuyauterie du refroidisseur de la pelle 349', -5000, 'Wona', ''),
    (213, '2026-03-22', "Tavaux d'electricité sur les LV 01 et 04", -2170, 'Wona', ''),
    (214, '2026-03-22', 'Transport de pneus pour manga', -15000, 'Manga', ''),
    (215, '2026-03-22', 'Paiement a mecano pour travail sur bull a houndé', -30000, 'Houndé', ''),
    (216, '2026-03-23', 'Achat de 3 paquets de papier Ram pour copie de prestar', -9036, 'Manga', ''),
    (217, '2026-03-23', 'Travaux de soudure sur bull', -90000, 'Houndé', ''),
    (218, '2026-03-23', "Achat d'extincteur pour bureau", -110000, 'Bureau', ''),
    (219, '2026-03-23', 'Paiement pour reparattion de Bull', -600000, 'Bagassi', 'Avance pour reparation de bull, sera deduit sur la premiere facture'),
    (220, '2026-03-23', 'Repas du 23/03/2026', -15000, 'Bureau', ''),
    (221, '2026-03-23', 'Rembourssement ticket de Onadja', -2500, 'Manga', ''),
    (222, '2026-03-23', 'Rembourssements frais de soins Mr Ismael Ouandaogo', -715800, 'Bagassi', ''),
    (223, '2026-03-23', 'Paiement pour logement des Ghaneens', -30000, 'Houndé', ''),
    (224, '2026-03-24', "Achat d'eau", -15000, 'Manga', ''),
    (225, '2026-03-24', 'Visite medicale OUELDO Souleymane', -60000, 'Manga', ''),
    (226, '2026-03-24', 'Ravitaillement de la caisse', 4000000, None, ''),
    (227, '2026-03-24', 'Reglement Factures Vigile', -212400, 'Bureau', ''),
    (228, '2026-03-24', 'Reglement de la facture de location de groupe et pompte a Bagassi', -997500, 'Bagassi', ''),
    (229, '2026-03-24', 'Achat de Torchons', -15000, 'Wona', ''),
    (230, '2026-03-24', 'Achat de 4 boulons de roue et soudure sur la roue de LV1', -13000, 'Wona', ''),
    (231, '2026-03-24', 'Lavage des Vehicules LV 1 et LV03', -4320, 'Wona', ''),
    (232, '2026-03-24', 'Achat de Teflons', -17000, 'Wona', ''),
    (233, '2026-03-24', 'Rembourssement ticket Souleymane Ouelgo', -10000, 'Manga', ''),
    (234, '2026-03-24', 'Rembourssement ticket Daniel', -5000, 'Manga', ''),
    (235, '2026-03-24', 'Soudure sur citerne a eau', -35000, 'Manga', ''),
    (236, '2026-03-24', 'Repas du 24/03/26', -17000, 'Bureau', ''),
    (237, '2026-03-24', 'Paiement pour travail de maintenance informatique', -25000, 'Bagassi', ''),
    (238, '2026-03-24', "Achat de fusible et d'appareil de demarrage pour citerne", -36000, 'Manga', ''),
    (239, '2026-03-25', 'Achat de regulateur de tension pour bureau de DG', -18000, 'Bureau', ''),
    (240, '2026-03-25', 'Avance au forgeron pour travail sur le bull a wona', -400000, 'Wona', ''),
    (241, '2026-03-25', 'Reglement facture de janvier pour Majed', -194513, 'Bagassi', ''),
    (242, '2026-03-25', 'Reglement de facture Etablissement Neri', -655500, 'Bagassi', ''),
    (243, '2026-03-25', "Achat d'eau lafi", -10000, 'Bureau', ''),
    (244, '2026-03-25', 'Rembourssement ticket de maiga Rachid', -14000, 'Bagassi', ''),
    (245, '2026-03-25', 'Rembourssement ticket Gomgninbou', -16000, 'Bagassi', ''),
    (246, '2026-03-25', 'Rembourssement ticket de Ouedraogo Sekou', -10500, 'Bagassi', ''),
    (247, '2026-03-25', 'Rembourssement ticket Ouedraogo Aly', -14000, 'Bagassi', ''),
    (248, '2026-03-25', 'Rembourssement ticket Ouedraogo Salif', -7000, 'Bagassi', ''),
    (249, '2026-03-25', 'Reglement facture de janvier pour Donkino', -401625, 'Bagassi', ''),
    (250, '2026-03-25', 'Paiement a electricien pour intervention sur bull 7', -50000, 'Houndé', ''),
    (251, '2026-03-25', "Reparation d'ordinateur", -124000, 'Bagassi', ''),
    (252, '2026-03-25', 'Repas du 25/03/2026', -17000, 'Bureau', ''),
    (253, '2026-03-25', "Frais d'envoie de documents a boromo", -1000, 'Bagassi', ''),
    (254, '2026-03-25', 'Achat de carburant pour bagassi', -25000, 'Bagassi', ''),
    (255, '2026-03-25', 'Achat de pneus pour citerne', -82000, 'Manga', ''),
    (256, '2026-03-26', 'Frais denvoie de pneus de gradeur a manga', -10000, 'Manga', ''),
    (257, '2026-03-26', 'Achat de nouveau godet', -500000, 'Wona', ''),
    (258, '2026-03-26', "Achat d'eau", -25000, 'Wona', ''),
    (259, '2026-03-26', 'Copies de take five', -10000, 'Wona', ''),
    (260, '2026-03-26', 'Achat de Ralonge', -5000, 'Wona', ''),
    (261, '2026-03-26', 'Instalation de climatisation dans le bureau des superviseurs et reparation de la clim du magasin', -70000, 'Wona', ''),
    (262, '2026-03-26', "Reparation d'une pièce de moto pompe chez tourneur a hounde", -450000, 'Bagassi', ''),
    (263, '2026-03-26', 'Soudure sur gradeur et achat de colle melange', -18000, 'Manga', ''),
    (264, '2026-03-27', 'Ravitaillement de la caisse', 5500000, None, ''),
    (265, '2026-03-27', 'Caisse bagassi', -200000, 'Bagassi', ''),
    (266, '2026-03-27', 'Repas du 26/03/2026 et 27/03/2026', -36000, 'Bureau', ''),
    (267, '2026-03-27', 'Caisse bagassi', -200000, 'Bagassi', ''),
    (268, '2026-03-29', 'Achat de clef mecanique', -4040, None, ''),
    (269, '2026-03-29', 'Deuxieme paiement au forgeron pour travail sur chenille a wona', -350000, 'Wona', ''),
    (270, '2026-03-29', 'Achat de godet pour wona', -2300000, 'Wona', ''),
    (271, '2026-03-29', "Achat d'eau", -15000, 'Manga', ''),
    (272, '2026-03-29', 'Reparation de la citerne a gasoil', -275000, 'Manga', ''),
    (273, '2026-03-29', 'Location de benne grue pour transporter le godet', -350000, 'Wona', ''),
    (274, '2026-03-30', 'Paiement de TVM pour benne 16', -30250, 'Bagassi', ''),
    (275, '2026-03-30', 'Visite technique et carburant pour benne 16', -60000, 'Bagassi', ''),
    (276, '2026-03-30', 'Paiement pour salubrité', -3030, 'Bureau', ''),
    (277, '2026-03-30', "Achat d'omo pour lavage de rideau", -1000, 'Bureau', ''),
    (278, '2026-03-30', 'Rembourssement frais achat eau manga', -5000, 'Manga', ''),
    (279, '2026-03-30', 'Soudure de pompe a eau ,remplissage de guide de la pompe, achat de jet et filtre', -142500, 'Bagassi', ''),
    (280, '2026-03-30', 'Depot pour salaires OM', 8649627, None, ''),
    (281, '2026-03-30', 'Salaires OM', -8549627, None, ''),
    (282, '2026-03-30', 'Achat de taclametre pour wona', -120480, 'Wona', ''),
    (283, '2026-03-30', "Achat d'huile 90 pour complement de pont de la citerne a eau", -40000, 'Manga', ''),
    (284, '2026-03-30', 'Mano de stop', -15000, 'Manga', ''),
    (285, '2026-03-30', 'Ampoule de veilleuse', -500, 'Manga', ''),
    (286, '2026-03-30', 'Bouton de vitre', -4000, 'Manga', ''),
    (287, '2026-03-30', 'Relais pour essuie-glace et vitre', -15000, 'Manga', ''),
    (288, '2026-03-30', 'Carburant de la benne 16', -15000, 'Bagassi', ''),
    (289, '2026-03-31', 'Location de poste a souder', -25000, 'Wona', ''),
    (290, '2026-03-31', 'Achat de bidon vide pour les mecaniciens', -3750, 'Wona', ''),
    (291, '2026-03-31', 'Achat de colier pour durite de pelle 345', -3000, 'Wona', ''),
    (292, '2026-03-31', 'Achat de crochet pour la portiere de la chargeuse', -1000, 'Wona', ''),
    (293, '2026-03-31', 'Repas du 30/03/2026 et 31/03/2026', -34000, 'Bureau', ''),
    (294, '2026-03-31', 'Loyer maison des chauffeurs', -90900, 'Bagassi', 'Fevrier et mars Avril'),
    (295, '2026-03-31', 'Paiement pour fixer les plaques sur bennes', -2500, 'Bagassi', ''),
    (296, '2026-03-31', "Achat d'eau pour bureau", -5000, 'Bureau', ''),
    (297, '2026-03-31', "Achat de ben disque et main d'œuvre d'electricien de sila", -50000, 'Manga', ''),
    (298, '2026-03-31', 'Ampoule H4 12V', -20000, 'Manga', ''),
    (299, '2026-03-31', "Achat d'un cracheur pour lavage des engins", -110000, 'Manga', ''),
]


# ---------------------------------------------------------------- création
StLine = env["account.bank.statement.line"]
par_site = defaultdict(float)
par_rubrique = defaultdict(float)
sans_site = []
a_verifier = []
vals_list, infos = [], []
for ligne_xls, date, libelle, montant, site, commentaire in LIGNES:
    code, rubrique = classer(libelle + " " + commentaire)
    acc = compte(code)
    vals_list.append({
        "journal_id": journal.id,
        "date": date,
        "payment_ref": libelle + (" – " + commentaire if commentaire else ""),
        "amount": montant,
        "counterpart_account_id": acc.id,
        "narration": "Caisse.xlsx ligne %d | %s" % (ligne_xls, rubrique),
    })
    analytique = False
    if montant < 0:
        par_rubrique[rubrique] += -montant
        est_charge = acc.account_type.startswith("expense")
        analytique = SITES.get(site) if est_charge else False
        if not analytique and est_charge:
            analytique = SITES["Bureau"]          # frais généraux sans site dans l'Excel
            sans_site.append("%s (%s FCFA)" % (libelle, fcfa(-montant)))
        if analytique:
            par_site[analytique.name] += -montant
        if "back" in norm(commentaire) or "avance" in norm(libelle + " " + commentaire):
            a_verifier.append("%s : %s FCFA (%s)" % (libelle, fcfa(-montant), commentaire or "avance"))
    infos.append((acc, analytique))

print("Enregistrement des %d mouvements de caisse (1 à 2 minutes)..." % len(vals_list))
lignes_crees = StLine.create(vals_list)
print("Mouvements enregistrés, affectation aux sites...")
par_analytique = defaultdict(lambda: env["account.move.line"])
for st, (acc, analytique) in zip(lignes_crees, infos):
    if analytique:
        par_analytique[analytique] |= st.move_id.line_ids.filtered(lambda l, a=acc: l.account_id == a)
for analytique, mlines in par_analytique.items():
    mlines.analytic_distribution = {str(analytique.id): 100}

releve = Statement.create({
    "name": NOM_RELEVE,
    "journal_id": journal.id,
    "line_ids": [(6, 0, lignes_crees.ids)],
    "balance_start": 0.0,
    "balance_end_real": SOLDE_FINAL_EXCEL,
})

# ---------------------------------------------------------------- contrôle et résumé
solde = sum(lignes_crees.mapped("amount"))
print("\nRelevé « %s » : %d lignes, solde final %s FCFA (Excel : %s) %s"
      % (NOM_RELEVE, len(lignes_crees), fcfa(solde), fcfa(SOLDE_FINAL_EXCEL),
         "OK" if round(solde) == SOLDE_FINAL_EXCEL else "ÉCART !"))

print("\nDépenses par site (= par projet) :")
for nom in ["Wona", "Bagassi", "Manga", "Houndé", "Bureau"]:
    print("  %-8s %15s FCFA" % (nom, fcfa(par_site.get(nom, 0))))
print("\nDépenses par rubrique :")
for rub, tot in sorted(par_rubrique.items(), key=lambda x: -x[1]):
    print("  %-55s %15s FCFA" % (rub, fcfa(tot)))
if sans_site:
    print("\nSans site dans l'Excel, mis sur Bureau (%d) :" % len(sans_site))
    for s in sans_site:
        print("  -", s)
if a_verifier:
    print("\nÀ refacturer ou avances à suivre (%d) :" % len(a_verifier))
    for s in a_verifier:
        print("  -", s)

env.cr.commit()
print("\nCaisse enregistrée.")
