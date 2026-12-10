# -*- coding: utf-8 -*-
"""Audit de la base de connaissances Amiin : inventaire, couverture, contradictions.

    python tools/auditer_base.py inventaire        # comptes par type, catégorie, source, thème
    python tools/auditer_base.py couverture        # 40 domaines de la vie publique sondés
    python tools/auditer_base.py contradictions    # paires voisines jugées par Claude
    python tools/auditer_base.py tout

Résultats : docs/audit_base_<date>/ (JSON bruts). Lecture seule sur Qdrant.

Contradictions, méthode
-----------------------
1. Candidates : pour chaque fiche hors annuaire, ses 6 plus proches voisines
   (vecteurs Voyage) ; on garde les paires de DEUX documents différents (URL ou
   préfixe d'original_id distincts) à distance cosinus < SEUIL_PAIRE, qui
   parlent donc du même sujet. Deux morceaux d'un même texte ne se contredisent
   pas, ils se suivent.
2. Juge : Claude Haiku 5.5 lit les deux fiches et dit s'il y a une
   contradiction de FAIT (montant, délai, pièce exigée, autorité compétente,
   personne en fonction, numéro d'article), en distinguant une évolution dans
   le temps (un texte plus récent remplace l'ancien) d'une vraie
   contradiction entre deux sources présentées comme actuelles.
3. Contre-expertise : chaque paire signalée est relue par Claude Sonnet 5.5,
   qui confirme ou infirme. Seules les confirmées vont au rapport.
"""

import argparse
import collections
import concurrent.futures as cf
import json
import os
import re
import sys
import time
import unicodedata

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
sys.path.insert(0, RACINE)
for flux in (sys.stdout, sys.stderr):
    if hasattr(flux, "reconfigure"):
        flux.reconfigure(encoding="utf-8", errors="replace")

import embeddings as E  # noqa: E402

SORTIE = os.path.join(RACINE, "docs", "audit_base_" + time.strftime("%Y-%m-%d"))
SEUIL_PAIRE = 0.20
MAX_PAIRES = 2000
JUGE = "claude-haiku-5-5"
CONTRE_EXPERT = "claude-sonnet-5-5"


def client():
    from qdrant_client import QdrantClient
    return QdrantClient(url=E.lire_cle("QDRANT_URL"), api_key=E.lire_cle("QDRANT_API_KEY"), timeout=180)


def ecrire(nom: str, donnees) -> str:
    os.makedirs(SORTIE, exist_ok=True)
    chemin = os.path.join(SORTIE, nom)
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(donnees, f, ensure_ascii=False, indent=1)
    return chemin


def normaliser(texte: str) -> str:
    return unicodedata.normalize("NFKD", (texte or "").lower()).encode("ascii", "ignore").decode()


def toutes_les_fiches(qc, vecteurs=False, filtre=None):
    suivant = None
    while True:
        points, suivant = qc.scroll(E.collection_active(), limit=500, offset=suivant, scroll_filter=filtre,
                                    with_payload=True, with_vectors=vecteurs)
        yield from points
        if suivant is None:
            return


# ── 1. Inventaire ─────────────────────────────────────────────────────────────

def inventaire(qc) -> dict:
    c = {k: collections.Counter() for k in ("type", "category", "source", "theme", "statut_juridique",
                                             "langue", "date_indexation", "theme_par_category")}
    caracteres = collections.Counter()
    total = 0
    for p in toutes_les_fiches(qc):
        x = p.payload
        total += 1
        for k in ("type", "category", "source", "theme", "statut_juridique", "langue"):
            c[k][x.get(k) or "(absent)"] += 1
        c["date_indexation"][(x.get("date_indexation") or "")[:7]] += 1
        c["theme_par_category"]["%s / %s" % (x.get("category"), (x.get("theme") or "-").split("_")[0])] += 1
        caracteres[x.get("type")] += len(x.get("document") or "")
    r = {"collection": E.collection_active(), "fiches": total,
         **{k: dict(v.most_common()) for k, v in c.items()},
         "caracteres_par_type": dict(caracteres)}
    print("inventaire : %d fiches -> %s" % (total, ecrire("inventaire.json", r)))
    return r


# ── 2. Couverture ─────────────────────────────────────────────────────────────
# Domaine : (mots du titre ou du texte, question type d'un usager).
DOMAINES = {
    "Etat civil (naissance, mariage, décès)": (r"etat civil|acte de naissance|acte de mariage|deces", "Comment déclarer une naissance à Djibouti ?"),
    "Carte d'identité, passeport": (r"carte d.identite|passeport", "Comment renouveler mon passeport ?"),
    "Nationalité": (r"nationalite", "Comment obtenir la nationalité djiboutienne ?"),
    "Étrangers : visa, séjour, travail": (r"visa|titre de sejour|carte de sejour|residence|etranger", "Quel visa pour travailler à Djibouti ?"),
    "Impôts et fiscalité des particuliers": (r"impot|its\b|fiscal|patente|tva", "Comment est calculé l'impôt sur les salaires ?"),
    "Douane et importation": (r"douane|dedouan|importation", "Comment dédouaner une voiture importée ?"),
    "Création d'entreprise": (r"creation d.entreprise|registre du commerce|odpic|guichet unique|immatriculation", "Comment créer une SARL à Djibouti ?"),
    "Foncier, terrain, permis de construire": (r"foncier|terrain|titre foncier|permis de construire|cadastre", "Comment obtenir un titre foncier ?"),
    "Logement, loyers": (r"logement|loyer|bail|habitat", "Quelles règles pour un bail d'habitation ?"),
    "Santé : soins et hôpitaux": (r"hopital|centre de sante|soins|medecin", "Où se faire soigner en urgence à Djibouti ?"),
    "Assurance maladie (AMU, PASS)": (r"assurance maladie|amu|pass\b|mutuelle", "Comment bénéficier de l'assurance maladie universelle ?"),
    "Médicaments, pharmacies": (r"pharmac|medicament", "Où trouver une pharmacie de garde ?"),
    "Éducation : inscription scolaire": (r"inscription|scolar|ecole|lycee", "Comment inscrire mon enfant à l'école ?"),
    "Examens et diplômes (CEPE, BEF, bac)": (r"baccalaureat|\bbac\b|bef\b|cepe|examen|diplome", "Quand ont lieu les examens du bac ?"),
    "Université et bourses": (r"universit|bourse", "Comment obtenir une bourse d'études ?"),
    "Formation professionnelle": (r"formation professionnelle|apprentissage|lycee professionnel", "Où suivre une formation professionnelle ?"),
    "Emploi et recherche d'emploi": (r"emploi|anefip|chomage|recrutement", "Comment s'inscrire comme demandeur d'emploi ?"),
    "Droit du travail": (r"code du travail|contrat de travail|licenciement|conge|salaire", "Combien de jours de congés payés par an ?"),
    "Sécurité sociale, retraite (CNSS)": (r"cnss|retraite|pension|cotisation", "À quel âge peut-on partir à la retraite ?"),
    "Aide sociale, handicap, solidarité": (r"aide sociale|handicap|solidarite|vulnerable|programme national", "Quelles aides pour les personnes handicapées ?"),
    "Famille : mariage, divorce, garde": (r"divorce|garde|pension alimentaire|code de la famille|tutelle", "Comment demander le divorce ?"),
    "Justice : tribunaux et procédures": (r"tribunal|justice|proces|avocat|plainte", "Comment porter plainte ?"),
    "Droit pénal": (r"penal|infraction|peine", "Quelle peine pour un vol ?"),
    "Police, sécurité, urgences": (r"police|gendarmerie|urgence|pompier|protection civile", "Quel numéro appeler en cas d'urgence ?"),
    "Permis de conduire et code de la route": (r"permis de conduire|code de la route|auto-ecole", "Comment passer le permis de conduire ?"),
    "Véhicules : immatriculation, carte grise, assurance": (r"immatriculation|carte grise|vignette|assurance automobile", "Comment immatriculer ma voiture ?"),
    "Transports publics, port, aéroport": (r"bus|minibus|taxi|aeroport|port\b|train|ferroviaire", "Comment aller en train à Addis-Abeba ?"),
    "Électricité (EDD)": (r"electricite|edd\b|compteur", "Comment ouvrir un compteur d'électricité ?"),
    "Eau (ONEAD)": (r"onead|eau potable|abonnement eau", "Comment s'abonner à l'eau ?"),
    "Télécoms, internet, mobile money": (r"telecom|internet|d-money|waafi|mobile", "Comment ouvrir un compte D-Money ?"),
    "Banque, monnaie, change": (r"banque|franc djibouti|change|credit", "Comment ouvrir un compte bancaire ?"),
    "Prix, consommation": (r"prix|consommateur|tarif", "Quel est le prix du pain fixé par l'État ?"),
    "Agriculture, élevage, pêche": (r"agricult|elevage|betail|peche", "Quelles aides pour les éleveurs ?"),
    "Environnement, déchets": (r"environnement|dechet|pollution|ovd", "Comment fonctionne le ramassage des ordures ?"),
    "Tourisme et culture": (r"tourisme|lac assal|culture|patrimoine", "Que visiter à Djibouti ?"),
    "Religion, Hajj, affaires musulmanes": (r"hajj|pelerinage|mosquee|affaires musulmanes|waqf|zakat", "Comment s'inscrire au Hajj ?"),
    "Élections et vie politique": (r"election|electoral|assemblee nationale|depute", "Comment s'inscrire sur les listes électorales ?"),
    "Gouvernement et institutions": (r"ministre|gouvernement|ministere|president", "Qui est le ministre de la Santé ?"),
    "Collectivités locales, régions": (r"region|commune|prefecture|conseil regional|arrondissement", "Quelles sont les régions de Djibouti ?"),
    "Diaspora, consulats, ambassades": (r"ambassade|consulat|diaspora", "Où se trouve l'ambassade de Djibouti à Paris ?"),
    "Marchés publics": (r"marches publics|appel d.offres", "Comment répondre à un appel d'offres public ?"),
    "Météo, climat, catastrophes": (r"meteo|climat|secheresse|inondation|chaleur", "Que faire en cas de forte chaleur ?"),
    "Statistiques et économie nationale": (r"instad|statistique|pib|population|recensement", "Combien d'habitants compte Djibouti ?"),
    "Jeunesse et sport": (r"jeunesse|sport|stade|federation", "Comment s'inscrire dans un club de sport ?"),
    "Femmes et droits des femmes": (r"femme|genre|mutilation|violence conjugale", "Que faire en cas de violences conjugales ?"),
}


def couverture(qc) -> dict:
    motifs = {d: re.compile(m) for d, (m, _) in DOMAINES.items()}
    fiches = collections.Counter()
    sources = {d: collections.Counter() for d in DOMAINES}
    hors_jo = collections.Counter()
    for p in toutes_les_fiches(qc):
        x = p.payload
        t = normaliser((x.get("title") or "") + " " + (x.get("document") or "")[:400])
        for d, m in motifs.items():
            if m.search(t):
                fiches[d] += 1
                sources[d][x.get("source")] += 1
                if x.get("theme") != "jo_fonds":
                    hors_jo[d] += 1
    questions = [q for _, q in DOMAINES.values()]
    vecteurs, _ = E.vectoriser(questions, "query")
    r = {}
    for (d, (_, q)), v in zip(DOMAINES.items(), vecteurs):
        hits = qc.search(E.collection_active(), query_vector=v, limit=5, with_payload=["title", "source", "type", "theme"])
        r[d] = {"fiches_mot_cle": fiches[d], "dont_hors_jo": hors_jo[d],
                "sources": dict(sources[d].most_common(6)), "question": q,
                "meilleures": [{"titre": (h.payload.get("title") or "")[:100], "source": h.payload.get("source"),
                                "type": h.payload.get("type"), "distance": round(1 - h.score, 3)} for h in hits]}
    print("couverture -> %s" % ecrire("couverture.json", r))
    return r


# ── 3. Contradictions ─────────────────────────────────────────────────────────

def famille(payload: dict) -> str:
    """Identifie le document d'origine : deux morceaux d'un même texte ne se comparent pas."""
    oid = payload.get("original_id") or ""
    return payload.get("url") or oid.rsplit(":", 1)[0]


def paires_candidates(qc) -> list:
    from qdrant_client.models import FieldCondition, Filter, MatchAny, SearchRequest
    exclure = Filter(must_not=[FieldCondition(key="type", match=MatchAny(any=["annuaire", "etablissement", "encyclopedie"]))])
    fiches = list(toutes_les_fiches(qc, vecteurs=True, filtre=exclure))
    par_id = {str(p.id): p.payload for p in fiches}
    print("contradictions : %d fiches sondées" % len(fiches))
    vues, paires = set(), []
    for i in range(0, len(fiches), 64):
        lot = fiches[i:i + 64]
        requetes = [SearchRequest(vector=p.vector, limit=7, filter=exclure, with_payload=False) for p in lot]
        # Qdrant Cloud coupe parfois la connexion (10/12/2026, après 40 min de
        # sondage) : on réessaie au lieu de tout perdre.
        for essai in range(6):
            try:
                reponses = qc.search_batch(E.collection_active(), requetes)
                break
            except Exception as erreur:
                if essai == 5:
                    raise
                print("  ! search_batch (%s), nouvel essai" % str(erreur)[:80], flush=True)
                time.sleep(10 * (essai + 1))
        for p, hits in zip(lot, reponses):
            a = str(p.id)
            for h in hits:
                b = str(h.id)
                d = 1 - h.score
                if b == a or d >= SEUIL_PAIRE or b not in par_id:
                    continue
                cle = tuple(sorted((a, b)))
                if cle in vues or famille(par_id[a]) == famille(par_id[b]):
                    continue
                # Deux textes du Journal officiel l'un avec l'autre : c'est
                # l'histoire du droit (un texte en remplace un autre), traitée
                # par tools/detecter_textes_perimes.py, pas une contradiction.
                if par_id[a].get("theme") == "jo_fonds" and par_id[b].get("theme") == "jo_fonds":
                    continue
                vues.add(cle)
                paires.append((round(d, 4), a, b))
        if i % 3200 == 0:
            print("  %d/%d sondées, %d paires" % (i, len(fiches), len(paires)), flush=True)
    paires.sort()
    return [(d, par_id[a], par_id[b]) for d, a, b in paires[:MAX_PAIRES]]


CONSIGNE = """Tu audites la base de connaissances d'un assistant public djiboutien.
On te donne deux fiches de la base, voisines par le sujet. Dis si elles se CONTREDISENT sur un fait vérifiable :
montant, tarif, taux, délai, âge, durée, pièce exigée, autorité ou service compétent, personne en fonction,
numéro ou contenu d'un article de loi, adresse ou horaire.

Ne sont PAS des contradictions : une fiche plus détaillée que l'autre ; deux sujets voisins mais distincts
(deux démarches différentes, deux catégories de personnes) ; un vocabulaire différent pour la même chose.

Si les deux fiches donnent des valeurs différentes ET que l'une est un texte daté plus ancien remplacé par
l'autre, réponds type "evolution" : utile à savoir, mais ce n'est pas une erreur de la base si les dates
sont visibles.

Réponds UNIQUEMENT par un objet JSON :
{"contradiction": true|false, "type": "montant|delai|pieces|autorite|personne|article|adresse|autre|evolution|aucune",
 "gravite": 0|1|2|3, "fait_A": "...", "fait_B": "...", "resume": "une phrase"}
gravite : 3 = un usager suivant la mauvaise fiche paie, se trompe de démarche ou de droit ; 2 = gêne réelle ;
1 = détail ; 0 = aucune."""


def _fiche_texte(nom: str, x: dict) -> str:
    return ("FICHE %s\nTitre : %s\nSource : %s | type : %s | thème : %s | indexée le %s\nURL : %s\n%s"
            % (nom, x.get("title"), x.get("source"), x.get("type"), x.get("theme"),
               x.get("date_indexation"), x.get("url", "-"), (x.get("document") or "")[:3500]))


def juger(claude, modele: str, a: dict, b: dict, consigne_extra: str = "") -> dict:
    for essai in range(4):
        try:
            r = claude.messages.create(
                # Pas de `temperature` : refusé par les modèles 5.5 (« deprecated »).
                # Mesuré le 10/12/2026 : 1 643 jugements perdus en erreur 400.
                model=modele, max_tokens=1500,
                system=CONSIGNE + consigne_extra,
                messages=[{"role": "user", "content": _fiche_texte("A", a) + "\n\n" + _fiche_texte("B", b)}])
            # Haiku 5.5 peut répondre par un bloc de réflexion avant le texte.
            texte = "".join(getattr(bloc, "text", "") for bloc in r.content)
            m = re.search(r"\{.*\}", texte, re.S)
            v = json.loads(m.group(0)) if m else {"contradiction": False, "type": "illisible"}
            v["_jetons"] = (r.usage.input_tokens, r.usage.output_tokens)
            return v
        except Exception as erreur:
            time.sleep(5 * (essai + 1))
            derniere = erreur
    return {"contradiction": False, "type": "erreur", "resume": str(derniere)[:200]}


def contradictions(qc) -> dict:
    from anthropic import Anthropic
    claude = Anthropic(api_key=E.lire_cle("ANTHROPIC_API_KEY"))
    # Les paires sont gardées sur disque : leur calcul prend 40 min, une
    # relance ne doit pas le refaire. Effacer paires.json pour les recalculer.
    cache_paires = os.path.join(SORTIE, "paires.json")
    if os.path.exists(cache_paires):
        paires = [tuple(x) for x in json.load(open(cache_paires, encoding="utf-8"))]
    else:
        paires = paires_candidates(qc)
        os.makedirs(SORTIE, exist_ok=True)
        with open(cache_paires, "w", encoding="utf-8") as f:
            json.dump(paires, f, ensure_ascii=False)
    print("  %d paires candidates (distance < %.2f)" % (len(paires), SEUIL_PAIRE))
    # Reprise : chaque jugement est écrit au fil de l'eau, une interruption ne
    # perd que les paires en cours (la session du 10/12 s'était arrêtée à 250).
    os.makedirs(SORTIE, exist_ok=True)
    cache = os.path.join(SORTIE, "jugements_haiku.jsonl")
    deja = {}
    if os.path.exists(cache):
        for ligne in open(cache, encoding="utf-8"):
            j = json.loads(ligne)
            deja[(j["A"]["original_id"], j["B"]["original_id"])] = j["juge"]
    jugees, a_faire = [], []
    for d, a, b in paires:
        v = deja.get((a.get("original_id"), b.get("original_id")))
        if v is not None and v.get("type") == "erreur":
            v = None  # un échec d'appel n'est pas un jugement : à refaire
        if v is not None:
            jugees.append({"distance": d, "A": _resume(a), "B": _resume(b), "juge": v, "_a": a, "_b": b})
        else:
            a_faire.append((d, a, b))
    print("  %d déjà jugées, %d à juger" % (len(jugees), len(a_faire)), flush=True)
    erreurs = 0
    with cf.ThreadPoolExecutor(8) as ex, open(cache, "a", encoding="utf-8") as sortie:
        futurs = {ex.submit(juger, claude, JUGE, a, b): (d, a, b) for d, a, b in a_faire}
        for n, f in enumerate(cf.as_completed(futurs), 1):
            d, a, b = futurs[f]
            j = {"distance": d, "A": _resume(a), "B": _resume(b), "juge": f.result()}
            if j["juge"].get("type") == "erreur":
                erreurs += 1
                # Garde-fou : des appels en échec en série sont un défaut de
                # configuration, pas des fiches sans contradiction.
                if erreurs >= 20 and erreurs > n // 2:
                    raise SystemExit("Arrêt : %d appels à Claude en échec sur %d (%s)"
                                     % (erreurs, n, j["juge"].get("resume")))
            sortie.write(json.dumps(j, ensure_ascii=False) + chr(10))
            sortie.flush()
            jugees.append(dict(j, _a=a, _b=b))
            if n % 100 == 0:
                print("  %d/%d jugées" % (n, len(a_faire)), flush=True)
    signalees = [j for j in jugees if j["juge"].get("contradiction") and j["juge"].get("type") != "evolution"
                 and (j["juge"].get("gravite") or 0) >= 2]
    print("  %d signalées par %s ; contre-expertise %s" % (len(signalees), JUGE, CONTRE_EXPERT))
    extra = ("\n\nUn premier relecteur a signalé une contradiction sur cette paire. Vérifie-la "
             "toi-même avec rigueur : il se trompe souvent quand les fiches traitent de cas différents.")
    with cf.ThreadPoolExecutor(4) as ex:
        futurs = {ex.submit(juger, claude, CONTRE_EXPERT, j["_a"], j["_b"], extra): j for j in signalees}
        for f in cf.as_completed(futurs):
            futurs[f]["contre_expertise"] = f.result()
    echecs = [j for j in signalees if j.get("contre_expertise", {}).get("type") == "erreur"]
    if signalees and len(echecs) > len(signalees) // 2:
        raise SystemExit("Arrêt : contre-expertise en échec sur %d paires sur %d (%s)"
                         % (len(echecs), len(signalees), echecs[0]["contre_expertise"].get("resume")))
    confirmees = [j for j in signalees if j.get("contre_expertise", {}).get("contradiction")
                  and j["contre_expertise"].get("type") != "evolution"]
    evolutions = [j for j in jugees if j["juge"].get("type") == "evolution"]
    for j in jugees:
        j.pop("_a", None)
        j.pop("_b", None)
    jetons = collections.Counter()
    for j in jugees:
        e = j["juge"].get("_jetons") or (0, 0)
        jetons["haiku_in"] += e[0]
        jetons["haiku_out"] += e[1]
        e = (j.get("contre_expertise") or {}).get("_jetons") or (0, 0)
        jetons["sonnet_in"] += e[0]
        jetons["sonnet_out"] += e[1]
    r = {"paires_candidates": len(paires), "signalees_haiku": len(signalees), "confirmees": len(confirmees),
         "evolutions": len(evolutions), "jetons": dict(jetons),
         "confirmees_detail": sorted(confirmees, key=lambda j: -(j["contre_expertise"].get("gravite") or 0)),
         "evolutions_detail": evolutions[:200], "toutes": jugees}
    print("contradictions : %d confirmées -> %s" % (len(confirmees), ecrire("contradictions.json", r)))
    return r


def _resume(x: dict) -> dict:
    return {k: x.get(k) for k in ("title", "source", "type", "theme", "url", "original_id", "date_indexation")}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("etape", choices=["inventaire", "couverture", "contradictions", "tout"])
    a = ap.parse_args(argv)
    qc = client()
    if a.etape in ("inventaire", "tout"):
        inventaire(qc)
    if a.etape in ("couverture", "tout"):
        couverture(qc)
    if a.etape in ("contradictions", "tout"):
        contradictions(qc)
    return 0


if __name__ == "__main__":
    sys.exit(main())
