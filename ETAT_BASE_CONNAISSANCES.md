# État de la base de connaissances Amiin

> Document de suivi vivant — à mettre à jour à chaque enrichissement de la base.
> Objectif : éviter de relire toute la base à chaque session pour savoir ce qui est fait.

**Base de production : Qdrant Cloud** — collection `djibouti_knowledge`, embeddings Jina AI (`jina-embeddings-v3`, 1024 dims, cosine).
Config dans `.env` : `QDRANT_URL`, `QDRANT_API_KEY`, `JINA_API_KEY`.

- **Schéma des fiches** : [`kb_schema.py`](kb_schema.py) — tout script qui écrit dans la base doit passer par `normalize_payload()`.
- **Sauvegarde / restauration** : `python tools/qdrant_backup.py backup` (→ `_backups_qdrant/`, ignoré par git). **À lancer avant toute écriture.**
- **Vérification** : `python tools/normaliser_base.py --dry-run` signale toute fiche hors schéma.

> ⚠️ La base ChromaDB locale (`./amiin_db`) est obsolète (état d'avril 2026). **Ne jamais relancer `migrate_to_qdrant.py`** : il reconstruit Qdrant depuis cette copie ancienne (voir l'incident ci-dessous).

---

## ⚠️ Incident du 25/11/2026 — enrichissements du 29/08 perdus

Le 29/08 la base comptait **5 212 points / 49 sources**. Le 30/11 elle n'en comptait plus que **3 548 / 27**.

- La collection Qdrant a été **reconstruite le 25/11 depuis ChromaDB** (`amiin_db`, modifiée le 25/11 à 15:45) : ChromaDB contient exactement les 3 098 fiches non-annuaire retrouvées dans Qdrant (mêmes 26 sources, mêmes nombres). `migrate_to_qdrant.py` ne recrée la collection que si elle n'existe pas : elle avait donc disparu (cause non établie — suppression du cluster gratuit pour inactivité ou suppression manuelle).
- Le même jour, `indexer_annuaire_qdrant.py` lancé sans argument a indexé l'**ancien annuaire à 450 entrées** et **écrasé `annuaire_enrichi.json`** (v2.0, 899 entrées). Calcul de contrôle : 3 997 (état du 29/08 matin) − 899 + 450 = 3 548.
- Perdu : tout ce qui avait été écrit directement dans Qdrant le 29/08 (réglementation métiers, CNSS refait, Guichet Unique, gouvernement 2026, index `source`/`url`). Les scripts et les PDF sont toujours en local : tout est réintégrable (voir l'inventaire).
- Corrigé le 30/11 : annuaire v2.0 restauré (fichier + base) ; l'indexeur ne réécrit plus le fichier de l'app sans `--export-flutter`.

---

## Snapshot au 2026-12-02, fin de journée (après les lots egouv, sécurité, social, éducation et transport)

**Total : 9 051 points** — 100 % conformes au schéma. Le 02/12 : catalogue egouv.dj 432, sécurité 622, social 329, éducation 196, transport 174 (7 298 → 9 051, aucune suppression).

Avant, le matin du 02/12 : **7 298 points**. Le tableau ci-dessous date d'avant le lot CNSS (4 592 points). Depuis : CNSS 351 fiches (remplace 242 pages cnss.dj), réglementation métiers 1 264 fiches, gouvernement 635 fiches, Guichet unique 624 fiches, EDD 462 fiches, ONEAD 162 fiches, OVD 118 fiches (dont le Code de l'environnement, qui remplace 37 anciens morceaux mal étiquetés) (voir le journal).

| Type | Fiches | Contenu |
|---|---:|---|
| `loi_article` | 2 404 | 17 codes (2 053) + textes d'organisation de 22 ministères, journalofficiel.dj (351) |
| `annuaire` | 899 | Annuaire Amiin v2.0 |
| `page_web` | 777 | cnss.dj 242 · justice.gouv.dj 151 · egouv.dj 94 · guide.visitdjibouti.dj 46 · diplomatie.gouv.dj 34 · banque-centrale.dj 33 · presidence.dj 32 (dont 13 Constitution) · interieur.gouv.dj 29 · communication.gouv.dj 28 · journalofficiel.dj 26 (membres et composition) · mern.dj 21 · primature.gouv.dj 17 · investissement.gouv.dj 12 · sante.gouv.dj 10 · adi.dj 1 · maem.dj 1 |
| `etablissement` | 217 | Ancien annuaire « Vie pratique » |
| `encyclopedie` | 199 | Wikipédia FR |
| `fiche_pratique` | 64 | Vie pratique 14 · synthèses gouvernement 49 · Président 1 |
| `reglementation` | 32 | Attributions des ministères (décret 2026-105/PRE) |

Le détail ci-dessous date du matin du 30/11 (avant le lot gouvernement).

### Snapshot au 2026-11-30, matin (après restauration de l'annuaire v2.0 et normalisation)

**Total : 3 997 points / 27 sources** — 100 % conformes au schéma.

| Type | Fiches | Contenu |
|---|---:|---|
| `loi_article` | 2 053 | 17 codes nationaux (article par article) |
| `annuaire` | 899 | Annuaire Amiin v2.0, 18 catégories (origine dans `theme` : google_places 583, connaissance_generale 188, registre_infoclipper 105, nearplace_annuaire 21, annuaire_web 2) |
| `page_web` | 615 | cnss.dj 242 (ancienne version, pages seules), justice.gouv.dj 151, egouv.dj 94, guide.visitdjibouti.dj 46, presidence.dj 34 (**composition et attributions obsolètes**, décret 2021), banque-centrale.dj 33, sante.gouv.dj 15 |
| `etablissement` | 217 | Ancien annuaire « Vie pratique » (urgences, pharmacies, ambassades…), complémentaire de l'annuaire (11 noms en commun seulement) |
| `encyclopedie` | 199 | Wikipédia FR (géographie, culture) |
| `fiche_pratique` | 14 | Guides sectoriels « Vie pratique » |

| Code | Chunks | Code | Chunks |
|---|---:|---|---:|
| Code Civil 2018 | 465 | Code de l'Environnement | 37 |
| Code de Commerce | 437 | Code des Marchés Publics | 28 |
| Code de Procédure Civile | 341 | Code Minier | 25 |
| Code Général des Impôts | 204 | Code Pétrolier | 18 |
| Code de la Route | 117 | Code des Investissements | 11 |
| Code Pénal | 112 | Code des Zones Franches | 11 |
| Code des Douanes | 97 | Code des Pêches | 11 |
| Code du Travail | 80 | Code de l'Arbitrage International | 11 |
| Code de la Famille | 48 | | |

Catégories : `lois` 2053 · `vie_pratique` 1130 · `travail` 167 · `juridique` 117 · `geographie` 86 · `gouvernement` 75 · `sante` 75 · `culture` 66 · `tourisme` 51 · `economie` 35 · `actualites` 30 · `transport` 23 · `institution` 20 · `etat_civil` 20 · `general` 14 · `education` 12 · `administration` 9 · `urbanisme` 5 · `energie` 4 · `numerique` 3 · `securite` 2

Index Qdrant (keyword) : `type`, `category`, `source`, `url`, `original_id`, `categorie`, `sous_categorie`, `quartier`, `ville_region`.

> Actualités (30 fiches justice.gouv.dj) : à déplacer dans une **collection séparée** (décision du 30/11/2026), à faire.

---

## Schéma des fiches (depuis le 30/11/2026)

Détail et règles dans [`kb_schema.py`](kb_schema.py). En résumé :

- **Communs** : `document`, `title`, `source`, `type`, `category`, `original_id`, `langue`, `date_indexation` ; `url` seulement si c'est une vraie adresse web ; `chunk_index` (entier) ; `theme` (sous-thème libre, ex. CNSS : retraite, cotisations).
- **`type`** : `loi_article`, `reglementation`, `page_web`, `document_pdf`, `encyclopedie`, `fiche_pratique`, `annuaire`, `etablissement`.
- **`category`** : liste fermée en minuscules sans accents (`CATEGORIES`) ; les anciennes valeurs sont converties (`ministères` → `gouvernement`, `economie_commerce` → `economie`, `reglementation_metiers` → `reglementation`, `securite_sociale` → `protection_sociale`…).
- **Lois** : `loi`, `livre`, `titre`, `chapitre`, `section`, `paragraphe`, `contexte`, `article_debut`, `article_fin` (remplacent `article_num`/`article_ref`/`article_fin`/`article_num_fin`/`article_ref_fin`/`ctx_court`).
- **Établissements** : `nom`, `categorie`, `sous_categorie`, `quartier`, `ville_region`, `adresse`, `telephone`, `email`, `site_web`, `horaires`, `statut`, `latitude`/`longitude` (nombres). Noms lus par l'API et l'app : ne pas renommer.
- Supprimés : `selector` (résidu de scraping), `url` factices des lois (contenaient le nom du code), valeurs « nan ».

### Statut juridique des textes (depuis le 09/12/2026)

Deux champs, posés par [`tools/detecter_textes_perimes.py`](tools/detecter_textes_perimes.py) et
transmis à Claude par `build_context()` d'`amiin_api.py` :

- `statut_juridique` : jeu fermé de trois valeurs. `abroge` (plus aucune valeur, le citer est une
  faute), `modifie` (toujours en vigueur pour ce que la modification n'a pas touché), et
  `remplace_tacitement` (aucun texte ne déclare l'abrogation, mais un texte postérieur fixe les
  mêmes montants — constat déduit de la chronologie, pas une abrogation écrite).
- `perime_par` : la **référence complète** du ou des textes qui le périment, jamais un numéro nu.
  Un numéro nu ne désigne pas un texte : 877 numéros du fonds du Journal officiel (4,7 %) sont
  portés par des textes différents, et `2020-084` désigne à la fois un décret sur un projet solaire
  et un arrêté sur les bourses d'excellence.

Aucun statut n'écarte une fiche de la recherche : le constat est posé dans le payload et c'est
Claude qui en est informé. Décider à sa place qu'un texte ne mérite pas d'être lu, sur la foi d'une
expression régulière, serait un pouvoir mal placé — et un texte modifié reste en vigueur pour le
reste, donc l'écarter serait une faute plus grave que le silence.

**Rien n'est encore écrit en base.** Le relevé du 09/12/2026 propose 12 textes / 66 fiches
(0,73 % de la base) et met 1 texte de côté pour relecture humaine (décret 2008-0103, 8 fiches,
signalé abrogé trois fois sans qu'aucun texte identifié ne l'abroge).

### Moisson du Journal officiel (09/12/2026)

`data_jo/textes.jsonl` — **58 226 textes, 110 Mo, hors git**, moissonnés par
[`tools/moissonner_journal_officiel.py`](tools/moissonner_journal_officiel.py) depuis l'API
WordPress du site (reprise automatique, tri par identifiant croissant pour qu'une publication en
cours de moisson ne décale pas la pagination).

Cette moisson est **sur le disque uniquement**. Elle n'est pas indexée dans la base et ne doit pas
être confondue avec elle. Elle sert à voir les relations d'abrogation dont le texte abrogeant n'est
pas en base — sans elle, le détecteur ne trouvait que 7 textes périmés au lieu de 12.

Ce que le fonds contient, mesuré :

| | |
|---|---|
| Antérieurs à l'indépendance (27/06/1977) | 79,6 % (46 338 textes) |
| Arrêtés / décisions / décrets / lois | 38,9 % / 39,5 % / 9,9 % / 5,9 % |
| Titres n'énonçant aucun objet | 31,5 % |
| Corps quasi vide (< 200 caractères) | 7,6 % |
| Relations d'abrogation ou de modification numérotées | 205 (0,18 % avant 1977, 1,70 % sur 2000-2014) |
| Objets tarifés par plusieurs textes sans lien d'abrogation | 27 (dont 2 touchent la base) |

**L'indexer n'est pas possible aujourd'hui** : 24 M de jetons Jina, alors qu'il reste 1,81 M sur la
clé — ré-embarquer les seules 9 051 fiches actuelles en demanderait déjà 3,81 M. Et ce ne serait pas
souhaitable sans mesure : quatre textes coloniaux pour un texte djiboutien, un tiers de titres sans
objet, et une base multipliée par huit où le droit écraserait les fiches pratiques.

### Index de payload (12 depuis le 09/12/2026)

- 10 index `keyword` : `theme`, `type`, `category`, `source`, `url`, `original_id`, `categorie`,
  `sous_categorie`, `quartier`, `ville_region`. Ils servent aux filtres d'écriture (remplacement
  d'un lot entier par `theme`, suppression par `url`) ; la recherche ne s'en sert pas encore.
- 2 index plein texte (`text`, tokenizer `WORD`, `min_token_len=1`, `lowercase`) sur `document` et
  `title`, créés par [`tools/creer_index_texte.py`](tools/creer_index_texte.py). Ils permettent la
  recherche par mots exacts d'`amiin_api.py` (`RECHERCHE_HYBRIDE`), qui filtre la recherche
  vectorielle sur les fiches citant une référence administrative (PROC-29, 212/AN/07, article 148).
  `min_token_len=1` est nécessaire : sans lui, le jeton `29` de « PROC-29 » serait écarté.

---

## Inventaire local vs base (audit du 30/11/2026)

| Lot local | Fichiers | En base aujourd'hui | Script | À faire |
|---|---:|---|---|---|
| 17 codes (PDF à la racine) | 17 PDF | ✅ 2 053 chunks | `indexer_code_*.py` | — |
| Annuaire v2.0 (`annuaire_enrichi.json`, `annuaire_amiin_v2.csv`) | 899 entrées | ✅ 899 | `indexer_annuaire_qdrant.py` | — |
| Wikipédia, visitdjibouti, egouv, justice, sante, banque-centrale (scraping d'avril) | — | ✅ | `scraper_enrichissement.py`, `scrapper_universel.py`, `scraper_banque_centrale.py` | — |
| `Reglementation_metiers/` | 17 PDF | ✅ 1 264 fiches (01/12) | `indexer_reglementation_metiers.py` | Fait (16 PDF, Obock exclu) — themes `metiers_*` |
| `cnss/` + site cnss.dj + JO | 44 documents | ✅ 348 fiches (30/11) | `scraper_cnss.py` | Brochures n° 1 et n° 2 à télécharger (127 Mo et 23 Mo, trop lent le 30/11) puis transcrire |
| `guichet-unique/` + sites GU, ODPIC, FDED + JO | 32 PDF + docx/statuts/formulaires | ✅ 624 fiches (01/12) | `scraper_guichet_unique.py` | Fait — themes `gu_*`. Montants FDED incohérents entre FAQ et page de dépôt ; DG ANPI à reconfirmer |
| Gouvernement 2026 (26 organes) | `data_gouvernement/` | ✅ 631 fiches (30/11) | `scraper_gouvernement.py` | Retirer la correction Défense quand le décret sera au JO ; retenter les sites hors service. `maj_gouvernement.py` / `fix_composition.py` remplacés |
| `edd/` + site edd.dj (archives web) + JO | 39 PDF | ✅ 462 fiches (01/12) | `scraper_edd.py` | Fait — themes `edd_*`. Site edd.dj hors service (TLS coupé) : pages reprises de web.archive.org ; reprendre le site quand il répondra |
| `onead/` + site onead.dj (nouveau et archivé) + JO | 5 PDF + 2 archivés | ✅ 162 fiches (01/12) | `scraper_onead.py` | Fait — themes `onead_*`. Nouveau site (2026) avec données de démonstration : seules les pages institutionnelles sont indexées ; démarches reprises de l'ancien site (web.archive.org). Règlements de service eau/assainissement absents du JO en ligne |
| `ovd/` + JO + pages ADDS/presse | 1 PDF (non retenu) | ✅ 118 fiches (02/12) | `scraper_ovd.py` | Fait — themes `ovd_*` + `environnement_code`. Pas de site OVD (ovd.dj vide) : fiches rédigées depuis le JO, interieur.gouv.dj, ADDS, AFD, UE, presse. Tarifs de 2007 = derniers publiés au JO |
| Catalogue egouv.dj (433 démarches PROC) | `data_egouv/raw/services.json` | ✅ 432 fiches (02/12) | `scraper_egouv.py` | Fait — themes `egouv_*`. PROC-432 (services entre administrations) exclu ; les 94 fiches de l'ancien portail sont conservées |
| Sécurité, police, plainte, justice, recours | `data_securite/` (CPP, recueil justice, JO) | ✅ 622 fiches (02/12) | `scraper_securite.py` | Fait — themes `securite_*`. justice.gouv.dj injoignable (archives) ; CPP antérieur à 2012 (art. 18 et 24 modifiés, signalé) |
| Affaires sociales, ADDS, aides | `data_social/` (adds.dj, JO, SNPS 2023-27 en OCR) | ✅ 329 fiches (02/12) | `scraper_social.py` | Fait — themes `social_*`. mass.gouv.dj injoignable ; pages adds.dj anciennes |
| Éducation, examens, université | `data_education/` (JO, univ.edu.dj) | ✅ 196 fiches (02/12) | `scraper_education.py` | Fait — themes `education_*`. education.gov.dj = actualités seules ; menfop.dj refuse l'accès (403) |
| Transport routier | `data_transport/` (JO) | ✅ 174 fiches (02/12) | `scraper_transport.py` | Fait — themes `transport_*`. Ancien `scraper_transport_routier.py` (jamais exécuté) archivé dans `data_transport/` |
| `pdfs_banque_centrale/` | 167 PDF | ⏸️ ignoré | — | Décision du 29/08 : non nécessaire |
| `pdfs_douanes/` | 83 PDF | ⏸️ ignoré | — | Décision du 29/08 : non nécessaire |
| education.gov.dj (scraping d'avril, 236 pages) | — | ⏸️ supprimé volontairement | `nettoyer_base.py` | Pages vides (gabarit de 84 mots) |
| PDF scannés sans texte (19 Guichet Unique, 3 CNSS) | 22 PDF | ✅ GU traités (01/12) | `tools/ocr_windows.ps1` | GU : lois remplacées par le JO, 10 scans indexés par OCR (avertissement en tête de fiche). CNSS : reste à faire |
| `annuaire_djibouti_complet_v2.json` (450 entrées) | 1 | ❌ retiré | — | Obsolète (fiches peu fiables), copie dans `_backups_qdrant/` |

Avant de relancer un ancien script : le faire passer par `kb_schema.normalize_payload()` (les scripts du 29/08 et du 17/09 écrivent encore l'ancien format, avec des catégories hors liste).

### Couverture du plan de collecte (`Amiin_Knowledge_Base_Sites_Djibouti.xlsx`, sites ⭐⭐⭐⭐⭐)

| Site | Statut |
|---|---|
| egouv.dj | ✅ 94 chunks |
| justice.gouv.dj | ✅ 151 chunks (dont 30 actualités) |
| cnss.dj | ✅ complet (30/11), avec les textes du JO et l'hôpital Al-Shifa |
| presidence.dj | ✅ à jour (30/11) |
| sante.gouv.dj | ✅ 10 pages recollectées le 30/11 |
| primature.gouv.dj, journalofficiel.dj (textes d'organisation) | ✅ 30/11 |
| onead.dj, edd.dj | ✅ 01/12 (edd.dj via web.archive.org ; onead.dj nouveau site + archives) |
| ovd.dj | ⏸️ domaine sans contenu (répertoire vide, 02/12) ; OVD couvert par le JO et les fiches |
| economie.gouv.dj (hors service le 30/11), ant.dj | ❌ jamais collectés |
| education.gov.dj | ⏸️ site sans contenu exploitable |

---

## Journal des enrichissements

### 2026-12-02 (suite) — Cinq lots : egouv, sécurité, social, éducation, transport (1 753 fiches)

Module commun `lot_commun.py` (fiche, fiches rédigées, textes JO, ingestion avec sauvegarde). Rien n'a été supprimé : chaque lot ajoute des thèmes nouveaux ; les anciennes fiches (egouv ancien portail, Code pénal, Code de la route partie législative, etc.) restent en base.
- **egouv.dj** (432) : catalogue complet des démarches (pièces, frais, délai, guichet, base juridique). Démarches routières → `egouv_transport`, plainte et perte de documents → `egouv_securite`. PROC-29 (PV d'assimilation, naturalisation), d'abord classé transport par erreur, reclassé en `egouv_etat_civil_identite` (payload seul, même texte).
- **Sécurité** (622) : Code de procédure pénale, recueil des textes de la justice (organisation judiciaire, avocats, huissiers, pénitentiaire), 25 textes JO (police, gendarmerie, Médiateur, CNDH, aide judiciaire 2015…), 6 fiches (porter plainte, garde à vue, aide judiciaire, recours Médiateur/CNDH, victimes de violences, forces de l'ordre). Données personnelles du PDF de l'aide judiciaire (téléphone et e-mail d'un magistrat) non indexées. Texte parasite « situs slot » retiré de 4 pages interieur.gouv.dj.
- **Social** (329) : pages adds.dj, 25 textes JO (ADDS, ANPH, PNSF, AMU/PASS, personnes âgées, enfants, VIH…), Stratégie nationale de protection sociale 2023-2027 (OCR), 4 fiches (où s'adresser, handicap, personnes âgées/enfants/familles, registre social).
- **Éducation** (196) : 24 textes JO (loi d'orientation, bac, BEF 2024, bac pro, BTS, privé, université, bourses, équivalences), pages univ.edu.dj, 3 fiches (système scolaire, université/bourses, formation professionnelle).
- **Transport** (174) : décret 2010-0230 (partie réglementaire du Code de la route, 229 articles R, absent jusque-là) et sa modification 2023-292 (plaques), 20 textes JO (Direction des Mines rattachée à la Préfecture depuis 2016, âge limite 8 ans des véhicules d'occasion importés, interdiction des minibus, contrôle technique et tarifs, indemnisation des victimes, bonus-malus, carte jaune COMESA, gendarmerie routière, E-Traffic…), 7 fiches (acheter/vendre, carte grise et plaques, accident et vol, voyager avec son véhicule, permis, visite technique, Direction des Mines). Décrets 1980-85 abrogés et loi 80/AN/10 (déjà en base) écartés, voir `data_transport/rapport.md`.
- Base : 7 298 → **9 051 points**. Sauvegardes `_backups_qdrant/djibouti_knowledge_2026-12-02_*` avant chaque écriture.
- Tests : environ 60 questions (fichiers `q_securite`, `q_social`, `q_edu`, `q_transport`) → fiche ou texte pertinent en tête dans la grande majorité. Limite connue : « Direction des Mines » seul renvoie d'abord aux mines du ministère de l'Énergie (homonymie) ; la fiche transport sort dès qu'on précise « permis » ou « sécurité routière ».

### 2026-12-02 — Lot OVD, voirie, ordures et propreté (118 fiches) + Code de l'environnement

Script `scraper_ovd.py` réécrit (ancien archivé dans `data_ovd/scraper_ovd_ancien.py`) ; étapes collect, build, ingest. Thèmes `ovd_services`, `ovd_tarifs`, `ovd_institution`, `ovd_projets`, `ovd_reglementation`, `ovd_adressage` (catégorie `urbanisme`) et `environnement_code` (catégorie `reglementation`).
- Avant : 4 fiches seulement (page OVD de interieur.gouv.dj en 2 morceaux, lot gouvernement ; « Autorisation des travaux de voirie » egouv ; entrée annuaire). Toutes conservées ; la page interieur.gouv.dj n'est pas réindexée.
- L'OVD n'a pas de site : ovd.dj ne publie qu'un répertoire vide, aucune capture sur web.archive.org ; le blog WordPress de 2017 n'est pas officiel.
- Journal officiel : 20 textes — loi de création 169/AN/07, statuts 2007-0076 et modificatif 2022-262, **tarifs 2007-0138** (redevance mensuelle par quartier, commerces, m³, décharge ; derniers publiés), comité de pilotage déchets 2015-184, parcelles (Balbala 2016, Chebelley 2022, Nagad 2023 réattribuée à DMC, Damerjog 2026 pour une fourrière), arrêté 86-0744 sur les déchets et la décharge (amendes 10 000 à 100 000 FD), règlement d'hygiène et de voirie de 1950 et 3 modificatifs (note « état de vigueur incertain »), sacs plastiques 2016-284, dénomination des rues 1990, 1997, 2002, comité de sécurité routière 2024, **Code de l'environnement (loi 51/AN/09)**. 21 textes écartés avec motif dans `data_ovd/rapport.md` (statut de la Ville de Djibouti et décentralisation → futur lot collectivités ; Code de la route → lot transport).
- Code de l'environnement : la base contenait 37 morceaux d'un scraping d'avril (source « Code de l Environnement Djiboutien ») portant le texte de 2009 sous l'étiquette de la loi-cadre 106/AN/00, qu'il abroge (art. 148), sans le titre I, les art. 148-149 ni une partie des sanctions maritimes. Comparaison mot à mot : rien de l'ancien n'est absent du nouveau → supprimés et remplacés (copie dans `data_ovd/raw/base_code_env_ancien.json`).
- Fiches rédigées (`data_ovd/fiches/`, 6) : présentation et chiffres clés, contact, directeur général, tarifs expliqués, règles sur les déchets (que faire, amendes, gravats, épaves, fourrière, déchets toxiques, sacs plastiques, décharges), projets (PGDS AFD 6 M€, CET de Douda fermé en 2019, CET de Chebelley 16,5 M€ lancé en février 2025, 28 camions en 2025, PDUI 2, briques de plastique recyclé).
- Actualités (26 articles ADDS, La Nation, ADI, AFD, UE, blog) et le PDF arabe de `ovd/` (actualité ADDS sur l'étude d'impact du PDUI2, scan sans texte) mis à part dans `data_ovd/actualites.jsonl`.
- Base : 7 217 → **7 298 points** (+118 −37). Environ 125 000 tokens Jina. Sauvegardes `_backups_qdrant/djibouti_knowledge_2026-12-02_0838`, `_0844`, `_0847`.
- Tests : 15 questions (redevance, restaurant, téléphone, qui ramasse les poubelles, directeur, amende dépôt d'ordures, gravats, décharge, Chebelley, sacs plastiques, fourrière Damerjog, ancien nom de rue, déchets dangereux, étude d'impact, Balbala) → fiche ou texte pertinent en tête, sauf « Code de l'environnement déchets dangereux » (art. 80-88 en 4ᵉ position, derrière deux textes portuaires et transport du lot métiers, eux aussi pertinents) et « étude d'impact » (Code 2ᵉ derrière un décret EDD).
- À signaler : DG nommé « Charmarkeh Houssein » dans un article ADDS de 2015, « Charmarké Youssouf Moussa » partout ailleurs ; flotte « 28 camions neufs » en octobre 2025 mais camion de juin 2026 qui « porte à 28 » la flotte ; statuts de 2007 (tutelle Ville de Djibouti, EPIC) contre décrets d'attributions (tutelle Intérieur) et décret 2019-022 (classé EPA sous la Mairie) ; annuaire : OVD au « Centre-ville » alors que le ministère indique le Quartier 6.

### 2026-12-01 — Lot ONEAD, eau et assainissement (162 fiches)
- Script réécrit : [`scraper_onead.py`](scraper_onead.py) (collect / build / ingest ; ancien script archivé dans `data_onead/`). Rapport : `data_onead/rapport.md`.
- Nouveau site onead.dj (Next.js, 2026) : il contient encore des données de démonstration (factures, réclamations, coupures fictives de juin 2026, documents « bientôt disponibles ») et une note interne publiée par erreur dans les éco-gestes (« NE PAS NOUS CONTACTER… ») ; seules 4 pages institutionnelles sont indexées (à propos, gouvernance, projets, marchés), la note interne est retirée. Les 6 actualités sont mises à part dans `data_onead/actualites.jsonl` (non indexées).
- Ancien site WordPress : 70 captures web.archive.org (2019-2026) ; 42 pages retenues (démarches, FAQ, contacts et téléphones des agences, chiffres clés, stations, 20 pages projets, 2 avis), la version la plus récente quand une page existe en double.
- Journal officiel : 15 textes (loi de création 145/AN/06, statuts, organisation, conseil d'administration 2024, cahier des charges 2008, Code de l'eau 93/AN/95 et 2 décrets d'application, Fonds national de l'eau, protection de la nappe, 4 lois de financement). L'arrêté tarifaire 2014-738 (dernier publié) est indexé depuis une transcription vérifiée sur le scan publié par l'ONEAD (`data_onead/textes/jo61928.txt`, OCR Windows + contrôle visuel), les tableaux du JO en ligne étant illisibles. Budgets et comptes annuels (≈ 50 textes) non retenus.
- 5 fiches pratiques : tarifs (grille complète, exemple de facture, frais et pénalités), branchement / abonnement / résiliation / facture, contacts et agences, camions-citernes et vidange, présentation et chiffres clés.
- Lot métiers : les arrêtés tarifaires de l'eau 79-0021 et 2001-0021 sont signalés abrogés par l'article 5 de l'arrêté 2014-738 (4 fiches mises à jour, sauvegarde `data_metiers/chunks_avant_tarifs_eau.jsonl`).
- Incohérences des sources (signalées dans les fiches) : pose de compteur de 100 mm à 33 130 FD (site) contre 38 130 FD (arrêté) ; défaut d'abonnement 20 000 / 40 000 FD (egouv) puis 22 000 / 44 000 FD (site 2026) ; fusion avec la « direction de l'Assainissement » (loi) ou l'« ONAS » (site) ; réseau de 1 140 km (2022) ou « 600 km et plus » (2026).
- Base : 7 055 → **7 217 points**. 79 635 tokens Jina. Sauvegardes automatiques avant chaque écriture.
- Tests : 15 questions (prix du m³, tranche domestique, branchement, abonnement locataire, résiliation, urgence fuite, agence Balbala, frais de coupure, minimum facturé, directeur général, dessalement, camion-citerne, vidange, Code de l'eau, paiement mobile) → fiche ou texte ONEAD pertinent en tête, sauf « téléphone agence ONEAD Balbala » (page contacts 3ᵉ derrière des fiches Google Places) et « résilier mon contrat d'eau » (fiche EDD 1ʳᵉ, fiches ONEAD 2ᵉ et 3ᵉ).
- À corriger dans l'annuaire : l'entrée « Société Djiboutienne d'Eau (SDE) » (catégorie Eau & Électricité) n'existe pas — l'opérateur est l'ONEAD — et son conseil « eau du robinet non potable » n'est pas sourcé.

### 2026-12-01 — Lot Électricité de Djibouti (462 fiches)
- Script réécrit : [`scraper_edd.py`](scraper_edd.py) (collect / build / ingest ; ancien script archivé dans `data_edd/`). Rapport : `data_edd/rapport.md`.
- Le site edd.dj coupe la connexion TLS dès qu'une page complète est demandée : 17 pages reprises de leurs dernières captures web.archive.org (2024-2026), avec la date de capture dans l'en-tête de chaque fiche. Pages vides, doublons particuliers/professionnels et formulaires écartés.
- PDF : documents clients et communiqués en entier ; pour les 14 rapports de projets (EIES, PAR, cadre de réinstallation, PGB, P3P, VBG…), seuls le résumé exécutif en français et le mécanisme de gestion des plaintes sont indexés (≈ 700 000 mots au total, surtout des annexes techniques) ; 12 avis de marchés et de recrutement, signalés « procédure probablement close ». Versions anglaises et annexes de 2012 non indexées. `developpeurs.pdf` (archive 2019 : liste nominative de candidats avec téléphones et numéros d'identité) supprimé sans indexation.
- Journal officiel : le site du JO publie aussi les arrêtés (absents de `jo_index_titres.json`). 37 textes : chaîne tarifaire (arrêtés 2016-199, 2016-455, 2019-178, 2020-071), statuts et cahier des charges d'EDD, décret d'application IPP 2019-013, lois efficacité énergétique 90/AN/15 et électrification rurale 187/AN/25 (2026), ADME, ODDEG, Commission nationale de l'énergie, décrets Grand Bara Solar, éolien, financement Damerjog et PED.
- 5 fiches pratiques : tarifs 2020 (grille transcrite et vérifiée sur les arrêtés, frais annexes), branchement neuf (5 étapes et délais de l'infographie EDD 2019, pièces du formulaire unique), abonnement / résiliation / compteur, facture / paiement / contacts / indemnisation, présentation d'EDD et projets.
- Doublons retirés : les arrêtés 2016-199 et 2016-455 lus par OCR dans le lot Guichet unique (10 fiches) sont remplacés par leur texte JO (`DOCS` du GU : mode `jo:`). Lot métiers : les 4 anciens arrêtés tarifaires (83-0208, 2000-0002, 2001-0475, 2003-0038) sont signalés abrogés par l'article 33 de l'arrêté 2016-199 (21 fiches mises à jour).
- Base : 6 603 → **7 055 points**. 245 079 tokens Jina. Sauvegardes automatiques avant chaque écriture.
- Tests : 12 questions (branchement, prix du kWh social 6 kVA, avance sur consommation, dépannage, résiliation, paiement par banque, surtension, Grand Bara Solar, plainte ligne Galafi–Nagad, boulangerie, frais de coupure, électrification rurale) → fiche ou texte EDD pertinent en tête ; pour « frais de coupure », les anciens arrêtés du lot métiers arrivent devant, désormais marqués abrogés.

### 2026-12-01 — Lot Guichet unique / création d'entreprise (634 fiches)
- Script réécrit : [`scraper_guichet_unique.py`](scraper_guichet_unique.py) (étapes collect / build / ingest ; ancien script archivé dans `data_guichet/`). Rapport : `data_guichet/rapport.md`.
- Sources : guichet-unique-djib.com (pages WordPress + pages legacy `/docs/`, `/proced/`), guides et statuts types 2026 (SARL, SASU, SAS, EURL), formulaires uniques, odpic.dj (21 pages + 14 formulaires), fded.dj (12 pages), 32 textes du Journal officiel (Startup Act 179/AN/25, Code des investissements consolidé, décret 2018-146 formalités de création, propriété industrielle, crédit-bail, foncier, procédure civile…), 5 fiches pratiques rédigées (créer une entreprise, ANPI et contacts, FDED, Startup Act, Code des investissements).
- Scans : les lois scannées sont remplacées par leur texte JO ; 10 scans sans équivalent (arrêtés EDD 2016-199 et 2016-455, note EDD 165/2018, circulaire DPFZA, instructions BCD 2018-01/02, loi 005/AN/18, notes ANPI 004 et 005-2020) indexés par OCR Windows, avec avertissement en tête de fiche.
- Répartition : ODPIC 191, financement 89, droit des affaires 84, investissement 74, foncier/construction 46, création 41, guichet unique 40, raccordements 37, fiscalité 24, étrangers 8.
- Comparaison avec l'ancien lot (73 fiches régénérées) : `data_guichet/comparaison.md` — 67 reprises, 5 partielles, 1 « à examiner » ; phrases absentes = texte anglais du gabarit et listes de liens. Aucune information perdue.
- Base : 5 969 → **6 603 points** (624 fiches GU après retrait le jour même de 10 fiches OCR en double avec le lot EDD). 308 280 tokens Jina. Sauvegarde automatique avant écriture dans `_backups_qdrant/`.
- Tests : 12 questions (SARL, coûts, délai, titre de séjour, FDED, Startup Act, marque ODPIC, raccordement EDD, régimes A/B, terrain, statuts SASU, contacts) → fiche pertinente en tête sauf « adresse et téléphone du guichet unique » (fiche contacts 7ᵉ, l'annuaire Google Places répond).

### 2026-12-01 — Lot réglementation des métiers (1 264 fiches) + correctif de découpage
- Script réécrit : [`indexer_reglementation_metiers.py`](indexer_reglementation_metiers.py) (étapes collect / build / compare / ingest, ancien script archivé dans `data_metiers/`). Source : 16 recueils sectoriels de la « Base de données juridique » de la Chambre de commerce de Djibouti (ccd.dj, `/wp-content/uploads/2022/06/`, textes du JO vers 2012).
- Un texte = une entrée du sommaire (269 textes distincts). 122 lois, décrets et ordonnances retrouvés au Journal officiel : texte, date et lien officiels (journalofficiel.dj). Arrêtés et textes absents du JO en ligne : texte du recueil, lien ccd.dj, avec mention « texte reproduit tel qu'en 2012 ».
- 12 textes signalés « modifié / abrogé » dans leur fiche (index JO + titres des recueils ; ex. tarifs EDD 1983 abrogés par l'arrêté 2000-0002, loi assurances 40/AN/99 complétée par 161/AN/12).
- Écartés (texte non indexé mais cité dans la synthèse du secteur) : 68 agréments au Code des investissements accordés à une société, 3 nominations, et le Code de commerce (déjà en base, 437 fiches).
- 1 fiche de synthèse par secteur (23 fiches, type fiche_pratique) : liste des textes applicables avec statut et lien.
- Comparaison avec l'ancien lot (1 033 fiches régénérées hors ligne) : `data_metiers/comparaison.md` — 818 reprises, 158 écartées (agréments), 56 partielles dues à la mise en forme des tableaux et en-têtes de page, 1 « à examiner » (préambule VU absent du JO). Aucun contenu réglementaire perdu.
- **Correctif** : `split_articles` (scraper_gouvernement.py) perdait le texte placé sous un intitulé de section sans « Article » (annexes, listes d'attributions). Option `garder_hors=True` ajoutée et activée dans les lots gouvernement et CNSS, réingérés : gouvernement 631 → 635 (loi 54/AN/14 Habitat : 32 lignes récupérées), CNSS 348 → 351. Vérifié : 0 ligne de texte JO absente.
- Base : 4 698 → **5 969 points**. Environ 1,1 M tokens Jina. Sauvegardes `_backups_qdrant/djibouti_knowledge_2026-12-01_*`.
- Tests : 12 questions (débits de boissons, gardiennage, agences d'emploi, assurances, kérosène, hôtels, pêche, eaux embouteillées, artisanat, pharmacies, tarifs électricité, enseignement privé) → textes pertinents en tête.

### 2026-11-30 (soir) — Lot CNSS / sécurité sociale (348 fiches)
- Nouveau `scraper_cnss.py` (`collect` → `build` → `compare` → `ingest [--dry-run]`). L'ancien script est archivé dans `data_cnss/scraper_cnss_ancien.py`. Données dans `data_cnss/` (`rapport.md`, `comparaison.md`). Les fiches portent `theme` ∈ `cnss_*` ou `protection_sociale_non_contributive` : le lot est remplacé en bloc à chaque `ingest`.
- Contenu :
  - 38 pages du site (prestations familiales, maternité, mariage, retraites, AMU/AMO/PASS/étudiants, accident du travail, affiliation, cotisations, centres de soins) ;
  - 20 formulaires ; 19 morceaux de documents (charte, bordereau, catalogue Dji-Pharma 2026, MyAfia…) ;
  - 5 scans transcrits à la main (`data_cnss/transcriptions/` : taux applicables, dépliant AMU, MyAfia, arrêté 2015-605 sur le plafond de 400 000 FDJ) ;
  - 200 morceaux de 41 textes du Journal officiel (lois 212/AN/07, 154/AN/02, 3/AN/92, 73/AN/89, 24/AN/14, 199/AN/13, 65/AN/14, 111/AN/15, décret 2020-208 sur les taux, décrets PNSF et Registre social, etc.) ;
  - 11 fiches rédigées et sourcées (`data_cnss/fiches/`) ;
  - 22 actualités encore utiles, datées ; une chronologie des actualités ;
  - le site de l'hôpital Al-Shifa.
- **Mises à jour par rapport au site (dont l'essentiel date de 2022)** :
  - pensions payées chaque mois, le 5, depuis 2025 (lois 163/AN/25 et 164/AN/24) ;
  - régime zone franche aligné sur le régime général (21,7 %) depuis le décret 2020-208 ;
  - Caisse militaire de prévoyance médicale rattachée à la CNSS (décret 2026-016) ;
  - hôpital Al-Shifa, financé par la CNSS, inauguré le 28/10/2025 ;
  - Deka Ahmed Robleh toujours directrice générale en 2026.
- **Comparaison avec l'ancienne base** (`data_cnss/comparaison.md`) : sur les 242 anciennes fiches, 131 sont entièrement reprises, 109 sont des actualités 2016-2023, conservées dans `data_cnss/actualites.jsonl` pour la future base actualités. Seules 2 fiches ont été abandonnées volontairement : la politique de confidentialité, en anglais, de l'application cnss&moi.
- Écartés : Code du travail (déjà en base), guide et formulaires Covid 2020, doublons. Les brochures n° 1 et n° 2 sont reportées : le serveur est trop lent (127 Mo et 23 Mo).
- Outils : `tools/ocr_windows.ps1` (OCR intégré de Windows, en français, sans Tesseract). Il convient au texte, pas aux tableaux.
- Vérifié : 12 recherches test pertinentes (taux de cotisation, paiement des pensions, maternité, Al-Shifa, PASS, indépendants, militaires, réversion…) ; 0 fiche hors schéma.
- Base : 4 592 → **4 698 points**. Environ 323 000 tokens Jina (2 ingestions).

### 2026-11-30 (suite) — Lot « organes du gouvernement » (26 organes)
- Nouveau script `scraper_gouvernement.py` (`collect` → `build` → `ingest [--dry-run]`), données dans `data_gouvernement/` (`rapport.md` = tableau par organe). Toutes les fiches portent `theme=organes_gouvernement` : le lot est remplacé en bloc à chaque `ingest`, qui sauvegarde la base avant d'écrire.
- Sources : Journal officiel (API WordPress journalofficiel.dj). Décret 2026-091/PRE (Premier ministre, 14/05/2026), décret 2026-092/PRE (composition, 17/05/2026), décret 2026-105/PRE (attributions, articles 1 à 26), dernière loi ou dernier décret d'organisation de chaque ministère (22 organes sur 26). Également presidence.dj (contacts et pages institutionnelles) et les sites des ministères encore accessibles.
- **Correction après mai** : le ministre de la Défense Hassan Omar Mohamed Bourhan est décédé en juillet 2026 (intérim assuré par le ministre de l'Intérieur). **Aden Ali Mahamade** a été nommé le 5/11/2026 et installé le 8/11/2026 (ADI, articles 139070 et 139076). Le décret n'est pas encore en ligne au JO. La correction est codée dans `CORRECTIONS` du script : à retirer quand le décret sera publié. Aucun autre changement trouvé depuis mai.
- Contenu par organe : fiche du titulaire, attributions, texte d'organisation découpé, pages du site, fiche de synthèse, liste des structures (directions, services). S'y ajoutent la composition complète, le Président et 10 pages institutionnelles de presidence.dj. Au total, **631 fiches**.
- Retirés : 21 anciennes pages presidence.dj (composition et attributions du décret 2021, pages d'accueil) et les 15 pages sante.gouv.dj d'avril, remplacées par la collecte du jour. Les 13 fiches Constitution de presidence.dj sont conservées.
- Sites inaccessibles (à retenter) : justice, économie, femme-famille, logement et décentralisation (certificat expiré, erreur 503), budget (erreur 500), éducation et enseignement supérieur (injoignables), travail, numérique et affaires sociales (application JavaScript sans texte lisible). Sans site : défense, agriculture (une seule page), sports. Sans texte d'organisation au JO : défense, intérieur, agriculture, sports.
- Écartés volontairement : pages d'accueil (actualités), « mot du Premier ministre » et page de l'ancienne secrétaire d'État aux investissements (titulaires antérieurs).
- Vérifié : recherches test (ministre de la Défense, ministre de la Santé, Premier ministre, attributions de l'Intérieur, directions de la Justice, ministre du Budget) qui renvoient les bonnes fiches en tête ; 0 fiche hors schéma.
- Index JO conservé localement : `data_gouvernement/jo_index_titres.json` (8 596 intitulés de lois, décrets et ordonnances), utile pour les prochains lots.
- Base : 3 997 → **4 592 points** (37 sources). 581 474 tokens Jina au total, car le lot a été ingéré deux fois : la seconde pour nettoyer les listes de structures.

### 2026-11-30 — Audit, restauration de l'annuaire v2.0, schéma unique
- Audit : base à 3 548 points / 27 sources au lieu de 5 212 / 49 → incident du 25/11 identifié (voir en tête).
- Sauvegarde complète avant intervention : `_backups_qdrant/djibouti_knowledge_2026-11-30_0832.jsonl.gz` (3 548 points, vecteurs compris). Nouvel outil `tools/qdrant_backup.py` (sauvegarde + restauration).
- `annuaire_enrichi.json` remis en v2.0 (899 entrées) depuis git ; la version à 450 entrées est conservée dans `_backups_qdrant/`. L'asset Flutter était déjà en v2.0.
- Nouveau schéma `kb_schema.py` + `tools/normaliser_base.py` : 2 881 fiches remises au schéma (payload seul, vecteurs conservés), 217 fiches « établissement » nettoyées des « nan » et ré-embeddées (38 799 tokens Jina), 8 index créés.
- `indexer_annuaire_qdrant.py` : lit la v2.0 par défaut, payload au schéma, plus d'écrasement du fichier de l'app sans `--export-flutter`. Réindexation : 450 fiches supprimées, 899 indexées (44 183 tokens Jina).
- Vérifié : 3 997 points, 0 fiche hors schéma, filtres annuaire de l'API OK (899, dont 64 en Santé), recherches test pertinentes (police, pharmacie à Balbala, ambassade de France, préavis du Code du travail).
- Base : 3 548 → **3 997 points** (27 sources).

### 2026-08-29 (nuit, très tard) — Fiabilisation de la recherche sur la Composition du gouvernement
- Test de vérification demandé par l'utilisateur : "Amiin va-t-il trouver la réponse à 'qui est le ministre de la santé' ou 'comment m'inscrire à la CNSS' ?" → vérifié par une recherche réelle dans Qdrant avec les mêmes embeddings que la prod (Jina, `retrieval.query`), pas une supposition.
- **Problème découvert** : le chunk "Composition du gouvernement" (1 seul bloc listant les 26 membres) ne remontait **même pas dans le top 30** pour "qui est le ministre de la santé ?" — l'embedding, dilué sur 26 ministres et beaucoup de métadonnées (téléphones, emails), ne matchait pas bien une question ciblée sur 1 ministère. Avec `TOP_K_FINAL=8` en prod ([amiin_api.py](amiin_api.py)), ce chunk n'aurait jamais été envoyé à Claude → Amiin aurait probablement répondu qu'il ne sait pas, ou pire, aurait pu répondre avec une ancienne composition mémorisée dans ses connaissances générales.
- **Correctif** : script [`fix_composition.py`](fix_composition.py) (copié en local, voir aussi `maj_gouvernement.py`) — re-découpe la composition en **1 chunk par membre du gouvernement** (26 ministres/secrétaires d'État + 1 chunk récapitulatif global), avec une phrase en langage naturel en tête de chaque chunk : *"Le Ministre de la Santé de Djibouti est Madame Mouna Osman Aden."* — ce phrasing correspond directement au pattern de question et fait remonter le score.
- Bug de parsing corrigé en cours de route : le regex ne détectait que les préfixes "M."/"Mme", ratant 2 ministres préfixés "Dr." (Enseignement Supérieur, Énergie) qui se retrouvaient fusionnés dans le mauvais chunk — corrigé (26/26 membres détectés).
- **Résultat vérifié** : "qui est le ministre de la santé ?" → chunk du bon ministre maintenant classé **2e/8** (au lieu d'absent du top 30) ; "qui est le ministre de l'intérieur ?" → **3e/8** ; "qui est le premier ministre ?" → **1er/8**.
- Question CNSS ("comment m'inscrire à la CNSS ?") vérifiée aussi : les chunks "Immatriculation Salarié" et "Premier emploi/Adhésion AMU" ressortent bien dans le top 8 — cette partie n'a pas eu besoin de correction.
- Base : 5186 → **5212 points** (27 chunks composition remplacent les 25 précédents, décompte final identique à 49 sources).
- **Leçon générale pour les prochains enrichissements** : toujours vérifier qu'un chunk contenant une info factuelle précise (nom, date, chiffre) est formulé de façon à matcher sémantiquement la question naturelle qu'un utilisateur poserait — un chunk-annuaire dense (beaucoup d'entités listées) se noie facilement dans le classement face à des chunks plus verbeux mais moins précis.

### 2026-08-29 (nuit, tard) — Correction Composition du gouvernement (obsolète)
- Constat : les chunks `presidence.dj/composition` en base reflétaient un **ancien remaniement** (ex. Ministre de la Santé = Dr Ahmed Robleh Abdilleh, Ministre de l'Intérieur = Said Nouh Hassan) alors que le site affiche désormais une composition différente (ex. Santé = Mme Mouna Osman Aden, Intérieur = M. Omar Abdi Said). Les attributions des ministères (`/page/attributions-des-ministeres`) référençaient aussi l'ancien décret n°2021-114/PRE, alors que le site publie désormais une page à jour à l'URL `/page/attributions-des-ministeres-2` (décret n°2026-105/PRE du 31 mai 2026, suite au remaniement du 17 mai 2026).
- Script ponctuel créé : [`maj_gouvernement.py`](maj_gouvernement.py) — récupère les deux pages, découpe les attributions article par article (1 article = 1 ministère), supprime les anciens chunks (par filtre `url` exact — nouvel index Qdrant `keyword` créé sur le champ `url`, même mécanisme que l'index `source`), réingère le contenu à jour via Jina AI.
- Composition du gouvernement : 1 chunk (485 mots, tout le gouvernement).
- Attributions des ministères : 31 chunks (1 par article du décret 2026-105/PRE, 7849 mots au total), remplaçant les 17 anciens chunks liés au décret 2021-114/PRE.
- Base passée de 5173 → **5186 points** (nombre de sources inchangé, 49 — c'est un remplacement de contenu, pas un nouveau site).
- Réutilisable telle quelle lors du prochain remaniement ministériel : relancer `python maj_gouvernement.py` (les URLs sont en dur en tête de fichier, à ajuster si le site republie encore sous un nouveau slug comme `-2` → `-3`).

### 2026-08-29 (nuit) — Crawl complet Guichet Unique de Djibouti (création d'entreprise)
- Script créé : [`scraper_guichet_unique.py`](scraper_guichet_unique.py) — même architecture que `scraper_cnss.py` (crawl BFS, y compris les pages statiques legacy `/proced/*.html`, `/docs/*.html` en plus du WordPress), téléchargement PDF dans `./guichet-unique/`, embed Jina AI, upsert Qdrant.
- 13 pages avec contenu (types de sociétés — personne morale/physique/succursale, procédures de création, obtention de terrain, raccordements EDD/Djibouti Télécom, paiement des impôts/taxes, séjour/travail des étrangers, élaboration de plan d'affaires, gestion d'entreprise) + 37 PDF référencés.
- 32/37 PDF téléchargés avec succès ; **19 illisibles** (scans image sans couche texte, nécessiteraient de l'OCR) ; **tous les PDF hébergés sur djiboutinvest.com (~30 liens) se sont révélés morts** (renvoient une page HTML générique au lieu du PDF) — domaine exclu du scraper.
- Doublons évités : `CGI2017-cgi.pdf`, `Code-de-Commerce-complet-PDF.pdf`, `Loi-N003/N47-Code-Civil.pdf`, `Loi-N004/N46-Code-Procedure-Civile.pdf` — ces codes nationaux sont déjà indexés ailleurs avec un découpage article par article, on évite de les dupliquer en gros blocs bruts.
- 19 chunks pages + 29 chunks PDF exploitables (formulaires uniques personne physique/morale/étranger/travailleur/DATUH/domaines, Code des Investissements, barèmes fonciers, tarifs EDD, loi sur les architectes) = **48 chunks ajoutés**.
- Correctifs apportés en cours de route, réutilisables pour les prochains scrapers : (1) bug où les URLs de PDF étaient mises en file d'attente comme des pages HTML (ajout erroné d'un `/` final → 404 en boucle) — corrigé dans `scraper_cnss.py` et `scraper_guichet_unique.py` ; (2) `UnicodeEncodeError` sur console Windows (cp1252) quand un nom de fichier contient des caractères non-latins — corrigé par `sys.stdout.reconfigure(encoding='utf-8', errors='replace')`.
- Base passée de 5125 → **5173 points** (48 → 49 sources).
- Reste à faire : OCR sur les 19 PDF scannés si jugé utile ; les PDF djiboutinvest.com sont irrécupérables tant que ce site n'est pas réparé côté source.

### 2026-08-29 (soir) — Crawl complet CNSS (régimes, cotisations, procédures, centres de soins)
- Script créé : [`scraper_cnss.py`](scraper_cnss.py) — crawl BFS de tout le site `cnss.dj` (pages HTML + découverte des PDF), téléchargement des PDF dans `./cnss/`, extraction/chunking (~300-400 mots), catégorisation thématique automatique (cotisations, assurance_maladie, retraite, prestations_familiales, accident_travail, affiliation, centres_de_soins, juridique, formulaires, institution), embed Jina AI, upsert direct Qdrant (IDs stables `uuid5`, réexécutable).
- 45 PDF découverts (textes législatifs, formulaires, brochures, chartes) → **38 téléchargés** dans `./cnss/` (7 échecs : liens morts ou 404, 2 échecs réseau transitoires à retenter).
- 196 pages web + 141 chunks PDF = **337 chunks générés**, remplaçant les 242 anciens chunks (pages seules, sans PDF, catégorie générique) de l'ancien scraper ChromaDB.
- Contenu couvert : régimes AMU/AMO, taux de cotisation et assujettissement, procédures d'affiliation/immatriculation employeur et salarié, pénalités et sanctions, pensions de retraite (normale/anticipée/proportionnelle/réversion), prestations familiales, accidents du travail, centres de soins CNSS (centre de soins 1/2, pôle de soins spécialisés, hôpital régional d'Arta, Dji-Pharma), textes législatifs (Loi création AMU, Code du Travail, décrets d'application), formulaires téléchargeables.
- Ajout d'un index Qdrant `keyword` sur `source` (créé lors de l'enrichissement précédent, réutilisé ici).
- Base passée de 5030 → **5125 points** (47 → 48 sources ; cnss.dj reste 1 seule source mais son contenu est passé de 242 à 337 chunks avec bien plus de diversité thématique).
- Reste à faire : retélécharger 2 brochures (échec réseau), statuer sur 3 PDF illisibles (scannés, besoin d'OCR).

### 2026-08-29 (après-midi) — Ingestion Réglementation métiers
- Script créé : [`indexer_reglementation_metiers.py`](indexer_reglementation_metiers.py) — parse les recueils de Lois/Décrets/Arrêtés par secteur (saute les sommaires, découpe par texte réglementaire puis par article, ~300-400 mots/chunk), embed Jina AI, upsert direct dans Qdrant (IDs stables `uuid5`, donc réexécutable sans doublons — relancer le script réindexe/remplace proprement un secteur).
- 16 secteurs indexés avec succès (le 17e PDF du dossier, "Obock...", a été exclu car hors sujet — voir tableau ci-dessus) : **+1033 chunks**.
- Ajout d'un index Qdrant `keyword` sur le champ payload `source` (requis par Qdrant Cloud pour les filtres de suppression/mise à jour — absent jusqu'ici, a causé un premier échec).
- Base passée de 3997 → **5030 points** (31 → 47 sources).
- Validation par requête de test ("ouvrir un restaurant à Djibouti") : résultats pertinents remontés depuis les nouveaux chunks.

### 2026-08-29 (matin) — État des lieux initial
- Audit complet de la base Qdrant (3997 chunks / 31 sources) vs. documents locaux disponibles.
- Décision : indexer `Reglementation_metiers/` (17 PDF), mettre de côté les PDF Banque Centrale et Douanes.
- Création de ce document de suivi.
