# -*- coding: utf-8 -*-
"""
15 - Importer le suivi journalier des équipements (fichier Excel de l'assistante du DG).

Prérequis : module « EPASIO - Compléments » en version 19.0.1.2.0 (coûts, huile, pneus, prix par activité).
Fichier : le plus récent « Suivi_Journalier*.xlsx » déposé dans ce dossier (ou FICHIER ci-dessous).
Feuilles lues : Synthèse (prix du carburant), Equipements, Heures, Carburant, Huile, Pneus.

Ce que fait le script :
  1. Prix du carburant de la Synthèse -> fiche de la société (coût carburant des relevés).
  2. Chaque équipement du fichier est retrouvé dans Odoo par son code (TT01 -> TT01, ADT 02 -> DT-02-EP,
     BULL1 -> BULL D8R CAT 01, WT03 -> CITERNE A EAU 03…) ; les engins absents sont créés.
     Le code du fichier est noté sur la fiche (« Code de suivi ») pour les prochains imports.
  3. Le taux de location du fichier devient le prix de l'heure de l'engin POUR SON ACTIVITÉ
     (Buttress -> Rock Buttress, TSF -> TSF, Mining -> Mining).
  4. Un relevé par jour, par engin et par activité (heures, carburant, huile, pneus), site Wona.
     Relancer le script met à jour les relevés existants (pas de doublon).

LIER_COMMANDES = False : les relevés importés ne modifient pas les quantités des commandes
(sinon ils s'ajouteraient aux relevés de test). Mettre True en production.

    odoo-bin shell < 15_import_suivi_journalier.py
"""
import datetime
import glob
import os
import re

import openpyxl

FICHIER = ""            # vide = le Suivi_Journalier*.xlsx le plus récent du dossier
LIER_COMMANDES = False
SITE = "Wona"
ACTIVITES = {"BUTTRESS": "Rock Buttress", "TSF": "TSF", "MINING": "Mining"}

company = env["res.company"].search([("name", "=", "EPASIO")], limit=1) or env.company
env = env(context=dict(env.context, allowed_company_ids=company.ids, tracking_disable=True))
print("Société utilisée :", company.name)
if "taux_horaire" not in env["epasio.releve"]._fields:
    raise SystemExit("Mettez d'abord à jour le module :  odoo-update epasio_complements")


def fcfa(x):
    return "{:,.0f}".format(x or 0).replace(",", " ")


# ---------------------------------------------------------------- fichier
dossier = os.getcwd()
if not FICHIER:
    trouves = sorted(glob.glob(os.path.join(dossier, "Suivi_Journalier*.xlsx")) +
                     glob.glob(os.path.expanduser("~/src/user/Suivi_Journalier*.xlsx")), key=os.path.getmtime)
    if not trouves:
        raise SystemExit("Aucun fichier Suivi_Journalier*.xlsx trouvé : déposez-le dans %s" % dossier)
    FICHIER = trouves[-1]
print("Fichier :", os.path.basename(FICHIER))
wb = openpyxl.load_workbook(FICHIER, data_only=True)

# ---------------------------------------------------------------- 1. prix du carburant
synthese = wb["Synthèse"] if "Synthèse" in wb.sheetnames else None
prix = None
if synthese:
    for row in synthese.iter_rows(min_row=1, max_row=15, values_only=True):
        if row[0] and "carburant" in str(row[0]).lower() and isinstance(row[1], (int, float)):
            prix = float(row[1])
if prix:
    company.epasio_prix_carburant = prix
print("1. Prix du carburant : %s FCFA/L" % fcfa(company.epasio_prix_carburant))

# ---------------------------------------------------------------- 2. équipements
Equip = env["maintenance.equipment"]
Analytic = env["account.analytic.account"]
site = Analytic.search([("name", "=", SITE), ("plan_id.name", "=", "Sites")], limit=1)
activites = {k: Analytic.search([("name", "=", v), ("plan_id.name", "=", "Activités")], limit=1)
             for k, v in ACTIVITES.items()}
for k, a in activites.items():
    if not a:
        raise SystemExit("Activité « %s » introuvable : lancez d'abord 01_societe_et_factures.py." % ACTIVITES[k])


def nom_odoo(code):
    """Nom de l'engin dans Odoo à partir du code du suivi journalier."""
    c = re.sub(r"\s+", " ", str(code).strip().upper())
    m = re.fullmatch(r"TT ?(\d+)", c)
    if m:
        return "TT%02d" % int(m.group(1))
    m = re.fullmatch(r"ADT ?(\d+)", c)
    if m:
        return "DT-%02d-EP" % int(m.group(1))
    m = re.fullmatch(r"BULL ?(\d+)", c)
    if m:
        return "BULL D8R CAT %02d" % int(m.group(1))
    if c == "EX 03 RB":
        return "EX-03-RB-EP"
    for prefixe, modele in [("EX", "EX-%02d-EP"), ("WL", "WL-%02d-EP"), ("GR", "GR-%02d-EP"),
                            ("WT", "CITERNE A EAU %02d"), ("FT", "CITERNE A GASOIL %02d"),
                            ("PM", "COMPACTEUR SHEEP FOOT %02d"), ("RL", "COMPACTEUR SMOOTH %02d")]:
        m = re.fullmatch(prefixe + r" ?(\d+)", c)
        if m:
            return modele % int(m.group(1))
    m = re.fullmatch(r"140H(?: (\d+))?", c)
    if m:
        return "NIVELEUSE 140 H" + (" %02d" % int(m.group(1)) if m.group(1) and int(m.group(1)) > 1 else "")
    return c


CATEGORIES = [("CAMION", "Camion benne"), ("SINOTRUK", "Camion benne"), ("CITERNE", "Citerne"),
              ("WATER", "Citerne"), ("BULL", "Bulldozer"), ("CHARGEUSE", "Chargeuse"), ("PELLE", "Pelle hydraulique"),
              ("NIVELEUSE", "Niveleuse"), ("NEVELEUSE", "Niveleuse"), ("COMPACTEUR", "Compacteur"),
              ("DUMPER", "Dumper articulé (ADT)"), ("DT", "Dumper articulé (ADT)"), ("TRACTOPELLE", "Tractopelle")]


def categorie(designation):
    d = str(designation or "").upper()
    for motif, nom in CATEGORIES:
        if motif in d:
            cat = env["maintenance.equipment.category"].search([("name", "=", nom)], limit=1)
            return cat or env["maintenance.equipment.category"].create({"name": nom})
    return env["maintenance.equipment.category"]


ws = wb["Equipements"]
lignes = []        # (id_fichier, activite_key, code, designation, propriete, taux, engin)
crees, ecarts = [], []
cache = {}
for row in ws.iter_rows(min_row=1, values_only=True):
    if not row[0] or not row[2] or str(row[0]).upper() in ("ID",) or not re.match(r"^[A-Z]{2,}-\d+", str(row[0])):
        continue
    ident, projet, code, designation, propriete, taux = row[:6]
    cle = str(projet or "").strip().upper()
    if cle not in activites:
        print("  ! projet « %s » inconnu pour %s : ligne ignorée" % (projet, ident))
        continue
    code = re.sub(r"\s+", " ", str(code).strip())
    if code not in cache:
        engin = Equip.search([("epasio_code", "=", code)], limit=1) \
            or Equip.search([("name", "=", nom_odoo(code))], limit=1)
        loue = str(propriete or "").strip().lower().startswith("loc")
        if not engin:
            engin = Equip.create({
                "name": nom_odoo(code), "category_id": categorie(designation).id or False,
                "epasio_propriete": "location" if loue else "epasio",
                "note": "<p>Créé depuis le suivi journalier : %s – %s (%s)</p>" % (code, designation, propriete),
                "company_id": company.id,
            })
            crees.append("%s (%s, %s)" % (engin.name, designation, propriete))
        elif (engin.epasio_propriete == "location") != loue:
            ecarts.append("%s : %s dans le fichier, %s dans Odoo"
                          % (engin.name, propriete, dict(engin._fields["epasio_propriete"].selection).get(engin.epasio_propriete)))
        if engin.epasio_code != code:
            engin.epasio_code = code
        if not engin.epasio_site_id and site:
            engin.epasio_site_id = site
        cache[code] = engin
    engin = cache[code]
    taux = float(taux) if isinstance(taux, (int, float)) else 0.0
    activite = activites[cle]
    if taux:
        tarif = engin.epasio_tarif_ids.filtered(lambda t: t.activite_id == activite)[:1]
        if tarif:
            tarif.taux = taux
        else:
            env["epasio.tarif"].create({"equipment_id": engin.id, "activite_id": activite.id, "taux": taux})
    lignes.append((ident, cle, code, designation, propriete, taux, engin))
print("2. Équipements : %d lignes, %d engins, %d créé(s)" % (len(lignes), len(cache), len(crees)))
for c in crees:
    print("   + " + c)
if ecarts:
    print("   Propriété différente entre le fichier et Odoo (à vérifier) :")
    for e in ecarts:
        print("     - " + e)

# ---------------------------------------------------------------- 3. relevés
par_id = {l[0]: l for l in lignes}


def grille(nom):
    """{(id_fichier, date): valeur} d'une feuille Heures / Carburant / Huile / Pneus."""
    if nom not in wb.sheetnames:
        return {}
    f = wb[nom]
    entete, dates = None, {}
    for r in range(1, 8):
        valeurs = [f.cell(r, c).value for c in range(1, f.max_column + 1)]
        if valeurs and str(valeurs[0]).strip().upper() == "ID":
            entete = r
            dates = {c + 1: v.date() for c, v in enumerate(valeurs) if isinstance(v, datetime.datetime)}
            break
    res = {}
    if not entete:
        return res
    for r in range(entete + 1, f.max_row + 1):
        ident = f.cell(r, 1).value
        if ident not in par_id:
            continue
        for col, d in dates.items():
            v = f.cell(r, col).value
            if isinstance(v, (int, float)):
                res[(ident, d)] = float(v)
    return res


heures, carburant, huile, pneus = grille("Heures"), grille("Carburant"), grille("Huile"), grille("Pneus")
# Un même engin peut figurer sur deux lignes de la même activité : on additionne
cumul = {}
for ident, d in set(heures) | set(carburant) | set(huile) | set(pneus):
    _, cle, code, designation, propriete, taux, engin = par_id[ident]
    c = cumul.setdefault((engin.id, cle, d), {"heures": 0.0, "carburant": 0.0, "huile": 0.0, "pneus": 0.0, "taux": taux})
    c["heures"] += heures.get((ident, d), 0.0)
    c["carburant"] += carburant.get((ident, d), 0.0)
    c["huile"] += huile.get((ident, d), 0.0)
    c["pneus"] += pneus.get((ident, d), 0.0)
    c["taux"] = c["taux"] or taux
Releve = env["epasio.releve"]
importes = Releve
nb_crees = nb_maj = 0
for (engin_id, cle, d), c in sorted(cumul.items(), key=lambda x: (x[0][2], x[0][0])):
    if not (c["heures"] or c["carburant"] or c["huile"] or c["pneus"]):
        continue
    vals = {"date": d, "equipment_id": engin_id, "activite_id": activites[cle].id, "site_id": site.id,
            "heures": c["heures"], "carburant": c["carburant"], "huile": c["huile"], "pneus": int(c["pneus"]),
            "taux_horaire": c["taux"], "company_id": company.id}
    if not LIER_COMMANDES:
        vals.update({"sale_line_id": False, "purchase_line_id": False})
    existant = Releve.search([("date", "=", d), ("equipment_id", "=", engin_id),
                              ("activite_id", "=", activites[cle].id)], limit=1)
    if existant:
        existant.write(vals)
        importes |= existant
        nb_maj += 1
    else:
        importes |= Releve.create(vals)
        nb_crees += 1
print("3. Relevés : %d créé(s), %d mis à jour" % (nb_crees, nb_maj))
cles = {d for (_, _, d) in cumul}

# ---------------------------------------------------------------- 4. synthèse (à comparer avec la feuille Synthèse)
dates = sorted(cles)
if importes:
    print("\n4. Synthèse des relevés importés (%s au %s), à comparer avec la feuille Synthèse"
          % (dates[0].strftime("%d/%m/%Y"), dates[-1].strftime("%d/%m/%Y")))
    print("   %-15s %9s %15s %10s %15s %15s" % ("Activité", "Heures", "Location", "Carbu. (L)", "Carburant", "Total"))
    tot = [0, 0, 0, 0, 0]
    for cle, a in activites.items():
        rs = importes.filtered(lambda r: r.activite_id == a)
        v = [sum(rs.mapped("heures")), sum(rs.mapped("cout_location")), sum(rs.mapped("carburant")),
             sum(rs.mapped("cout_carburant")), sum(rs.mapped("cout_total"))]
        tot = [x + y for x, y in zip(tot, v)]
        print("   %-15s %9s %15s %10s %15s %15s" % (a.name, ("%.1f" % v[0]).replace(".", ","), fcfa(v[1]), fcfa(v[2]), fcfa(v[3]), fcfa(v[4])))
    print("   %-15s %9s %15s %10s %15s %15s" % ("TOTAL", ("%.1f" % tot[0]).replace(".", ","), fcfa(tot[1]), fcfa(tot[2]), fcfa(tot[3]), fcfa(tot[4])))

env.cr.commit()
print("\nSuivi journalier importé.")
