<!-- Copie Markdown du doc Claude « Amiin — journal de suivi RAG ».
     Source : https://claude.ai/artifact/MfZiu6ePWU2qro2RgSQ37R
     NE PAS editer ici : editer le doc, puis regenerer cette copie avec
     tools/journal_audit_en_markdown.py (mode d'emploi en tete du script). -->

# Amiin — journal de suivi RAG

> **COPIE EN AVANCE SUR LE DOC** — mise à jour le 10/12/2026 directement ici, le
> connecteur Docs étant indisponible ce jour-là. Le doc Claude est resté au soir du
> 09/12 et ignore la bascule vers Voyage, l'indexation du Journal officiel et les
> niveaux de source. À reporter dans le doc dès que le connecteur revient, puis
> retirer ce bloc ; `tools/journal_audit_en_markdown.py` refuse d'écraser cette
> copie tant que le marqueur est là, pour ne pas perdre ces ajouts.

2026-12-10 · @Guuleed

Ce journal suit l'état de la base de connaissances et l'avancement des chantiers ouverts par l'[audit RAG étape par étape](https://claude.ai/artifact/6GoZcjoYXkEtSRaEUbtkGM). La mesure passe en premier : aucun changement de la recherche n'est retenu sans score avant/après. Les mises en sécurité avancent en parallèle, elles ne dépendent de rien.

## État actuel de la base

Qdrant Cloud, collection `djibouti_knowledge_voyage4` : **30 461 fiches**, comptées sur le cluster le 10 décembre 2026. Voyage `voyage-4-large`, 1 024 dimensions, distance cosinus. La collection Jina `djibouti_knowledge` est gardée telle quelle, **9 051 fiches**, comme chemin de retour arrière (`EMBEDDINGS_PROVIDER=jina`) ; elle ne contient pas le fonds du Journal officiel, le quota Jina n'y suffisant pas.

| Type | Fiches | Contenu |
| --- | --: | --- |
| `loi_article` | 25 855 | Fonds du Journal officiel 21 352 + 17 codes nationaux + lois et décrets des lots thématiques |
| `page_web` | 1 321 | justice.gouv.dj 552 · egouv.dj 526 · ccd.dj 414 · edd.dj 274 · Wikipédia et une dizaine d'autres sites |
| `reglementation` | 1 272 | Attributions des ministères et textes d'organisation |
| `annuaire` | 899 | Annuaire Amiin v2.0 (603 géolocalisés) |
| `document_pdf` | 516 | Lots scannés : CNSS, EDD, Guichet unique, Banque centrale, Douanes |
| `etablissement` | 217 | Ancien annuaire « Vie pratique » — gardé, mesure du 09/12 |
| `encyclopedie` | 199 | Wikipédia FR |
| `fiche_pratique` | 182 | Vie pratique, synthèses gouvernement, Président |

**132 thèmes**, et plus aucune fiche sans thème depuis le 10 décembre : les 2 783 qui n'en avaient pas ont reçu le leur selon leur source (un thème par code, `annuaire_vie_pratique`, `justice_site`, `encyclopedie_<catégorie>`…). Chaque lot reste donc remplaçable en bloc, y compris les fiches d'avril 2026.

**692 fiches portent un statut juridique** : 438 `modifie`, 135 `remplace_tacitement`, 119 `abroge`, soit 120 textes distincts. C'était 66 fiches et 12 textes avant l'indexation du Journal officiel — un texte dormait en vigueur dans la base tant que le texte qui l'abroge n'était pas indexé.

Deux époques cohabitent. Les fiches d'avril 2026 (Wikipédia, pages web, une partie des codes) ont été produites par des scrapers génériques : découpage par fenêtre de mots, titre absent du texte. Les lots de fin novembre et de décembre suivent la chaîne `collect → build → compare → ingest` et le schéma unique. Les premières n'ont jamais été reprises.

Les index `keyword` de Qdrant servent désormais la recherche, mais pas comme l'audit l'imaginait : plutôt qu'un filtre par index, c'est `statut_juridique` et `theme` que lit `niveau_source()` pour hiérarchiser les candidates. Voir la vague 2, action 5.

**Le fonds du Journal officiel est indexé depuis le 10 décembre 2026**, et c'est le changement le plus lourd depuis l'ouverture de ce journal. La moisson complète reste sur le disque (`data_jo/textes.jsonl`, 58 226 textes, 110 Mo, hors git, `tools/moissonner_journal_officiel.py`) ; ce qui entre en base est un sous-ensemble choisi, **21 352 fiches** issues d'environ 10 000 textes postérieurs au 27 juin 1977, sous `theme=jo_fonds`, pour 9,7 M de jetons Voyage. Écartés : les 46 316 textes antérieurs à l'indépendance ou sans date exploitable, 1 054 actes individuels (carrière d'agents, bourses, naturalisations — des noms de particuliers, aucune question d'usager), 384 textes quasi vides, et les codes déjà en base dans leur version consolidée. L'année retenue est celle du **numéro**, pas la date de parution : elles ne concordent que dans 69 % des cas.

Le fonds ne doit pas écraser les fiches rédigées, et à égalité il le faisait : le score tombait de 97,7 % à 94,1 %, le JO prenant 174 des 876 places retenues. D'où `PENALITE_JO` et les niveaux de source, décrits plus bas. Retour arrière : `tools/ingerer_journal_officiel.py --retirer`, ou `PENALITE_JO=5` qui le rend invisible sans rien effacer.

Le changement d'embedding vers Voyage, laissé de côté le 9 décembre, **a été tranché par la mesure le 10** : Voyage 97,7 % contre Jina 97,3 % sur les 219 questions, et le quota gratuit de 200 M de jetons a rendu l'indexation du Journal officiel possible, ce que le plafond Jina interdisait (1,81 M restants pour un besoin de 24 M). La réserve que j'avais émise — Voyage ne documente aucune liste de langues là où Jina déclare le somali et l'arabe — n'a pas été levée par la documentation mais par le relevé, lot des langues compris.

Deux travaux restent ouverts sur ce fonds. **La relecture humaine de deux décrets** signalés abrogés sans qu'aucun texte identifié ne l'abroge : `2008-0103` (CNDH, 8 fiches) et `78-065` (logements administratifs, 9 fiches). Rien n'est écrit sur eux. Et **un lot de questions dont seul le Journal officiel détient la réponse** : les 419 questions du jeu actuel ne visent que des fiches rédigées, si bien qu'on mesure ce que le fonds ne casse pas, jamais ce qu'il apporte. Un contrôle manuel sur 10 questions de ce genre (sûreté nucléaire, objets spatiaux, PPP, aviation civile, affaires maritimes, système de paiement) en voit 7 servies par le JO ; c'est une indication, pas une mesure.

En revanche les **27 objets tarifés sans lien d'abrogation** ne sont plus une hypothèse lointaine : le fonds étant indexé, la détection en a marqué 135 fiches `remplace_tacitement`, tarifs d'électricité, prix des hydrocarbures et de l'eau compris.

## Mises en sécurité

Ces six actions ne dépendent d'aucune mesure et ne touchent pas la qualité des réponses : elles protègent un travail humain non reproductible. Les sauvegardes pèsent 1 021 Mo et les dossiers `data_*/` environ 620 Mo ; ni les unes ni les autres ne sont dans le dépôt git, et tout est sur un seul PC.

| Action | Pourquoi | Statut |
| --- | --- | --- |
| Copier la dernière sauvegarde et les dossiers `data_*/` hors du PC | Les `data_*/` contiennent les fiches rédigées, les transcriptions de scans et les rapports : impossible à refaire automatiquement | En cours |
| Élaguer `_backups_qdrant/` : garder la dernière sauvegarde de chaque jour | 29 instantanés quasi identiques pour 1 021 Mo ; sans élagage la copie hors du PC est ingérable. Fait le 09/12 : 26 supprimés, 958 Mo libérés, 4 sauvegardes gardées | Fait |
| Déplacer `migrate_to_qdrant.py` dans un dossier d'archives | C'est ce script qui a reconstruit la base depuis la copie ChromaDB d'avril le 25 novembre ; il est encore à la racine, protégé par un simple avertissement | Fait |
| Archiver la vingtaine d'anciens scripts ChromaDB | Ils écrivent dans `amiin_db`, obsolète depuis avril, et hors schéma | Fait |
| Alerte automatique quand le nombre de fiches baisse | L'incident du 25 novembre a été découvert le 30, cinq jours plus tard. **Jamais armée** : le script et le destinataire existent, mais aucune tâche planifiée ne l'appelle, et sa référence est restée figée sur `djibouti_knowledge` à 9 051 fiches alors que la production est à 30 461 sur Voyage. En l'état, l'incident du 25/11 mettrait encore cinq jours à se voir. **Reprise le 10/12 côté serveur** (`surveillance.py`, minuteur dans le `lifespan` de l'API) : quatre contrôles toutes les 24 h, référence en PostgreSQL, alerte Brevo. Écrit et vérifié contre la base réelle ; reste à déployer et à poser `SURVEILLANCE_EMAIL` sur Render | En cours |
| Vérifier le type d'offre de l'hébergement | Fait pour Render le 10/12/2026 : espace de travail **Hobby** (0 $/mois), mais le service `amiin` tourne sur une instance **payante 0,5 CPU / 512 Mo** à 0,0097 $/h, donc **sans mise en veille** — c'est ce qui autorise un minuteur interne plutôt qu'un déclencheur externe. La base `amiin-db` est payante elle aussi, créée il y a 6 mois et toujours disponible : elle n'est **pas** exposée à l'expiration des Postgres gratuits au bout de 30 jours. Novembre : 2,49 $ en tout | Fait |
| Vérifier le type d'offre du cluster Qdrant | La disparition de la collection le 25 novembre n'est pas expliquée ; une suppression pour inactivité sur l'offre gratuite est l'hypothèse la plus probable | À faire |

Une copie hors du PC coûte moins cher que les jetons déjà dépensés : les seuls lots de fin novembre et début décembre représentent plus de 2,7 millions de jetons Jina.

Ce qui doit quitter le PC n'est pas d'un seul bloc, et l'inventaire du 9 décembre le découpe en trois paliers (`tools/paquet_hors_pc.py --inventaire`). Palier 1, **irremplacable, 120 Mo** : fiches rédigées, transcriptions, rapports de lot, sorties `.jsonl` et `.json` des `data_*/`, plus la dernière sauvegarde Qdrant. Palier 2, **difficile à retrouver, 264 Mo** : les PDF sources des lots actifs, dont ceux d'edd.dj, site hors service depuis. Palier 3, **retéléchargeable, 1 031 Mo** : les rendus PNG des scans, le HTML brut, et les PDF de la Banque centrale et des Douanes, mis de côté et toujours en ligne.

Un palier 0 s'est ajouté le 9 décembre : ce qu'un humain a écrit, transcrit ou décidé, plus les fiches construites de chaque lot. 18 Mo de texte, 4 Mo compressés — assez petit pour passer par un connecteur, et c'est la partie dont la perte serait irréparable. Elle est sur Google Drive depuis le 9 décembre, dans le dossier « Amiin — sauvegardes base de connaissances ». Le palier 1 complet tient dans une archive de 64 Mo, construite dans `_hors_pc/`. Celle-là est encore sur le PC : le connecteur Drive plafonne à 10 Mo par envoi, elle doit être déposée à la main dans le même dossier.

**Un risque nouveau depuis le 10 décembre** : la collection Jina, qui sert de chemin de retour arrière, ne contient pas le fonds du Journal officiel — 21 352 fiches et 9,7 M de jetons Voyage qui n'existent qu'en un seul endroit, plus les sauvegardes `_backups_qdrant/djibouti_knowledge_voyage4_*.jsonl.gz` prises avant chaque écriture. Un repli sur Jina rendrait donc une base amputée du fonds, ce qui est voulu et documenté, mais une perte du cluster Voyage sans sauvegarde fraîche coûterait les 9,7 M de jetons. Le quota Voyage restant les rend rejouables ; le temps, non.

Deux découvertes du 9 décembre, absentes de l'audit. `fix_composition.py` et `maj_gouvernement.py`, non suivis par git, **supprimaient et réécrivaient des fiches du Qdrant de production** en ancien format ; ils sont aussi dangereux que `migrate_to_qdrant.py` et sont archivés avec lui. Et l'ensemble des PDF sources (`cnss/`, `edd/`, `guichet-unique/`…), 264 Mo, n'est pas davantage dans le dépôt que les `data_*/`.

## Chantiers

L'ordre n'est pas libre. La vague 1 conditionne la vague 2 : sans score, un changement de recherche ne peut être ni défendu ni annulé sur preuve, et deux décisions passées — 8 fiches ramenées à 4, seuil de reformulation à 55 caractères — ont été prises sur le coût seul. La vague 3 dépend d'elle-même : les champs de métadonnées doivent exister avant que `build_context()` puisse les transmettre. La vague 4 ne bloque personne et avance quand il y a du temps.

**Vague 1 — Mesurer (étape 10)**

| Action | Statut |
| --- | --- |
| Écrire environ 150 questions couvrant tous les lots, chacune avec la ou les fiches attendues, et les verser dans `tests/` | Fait |
| Écrire le script de score : part des questions dont la bonne fiche est dans les fiches retenues, et rang moyen | Fait |
| Relever le score de départ sur la base actuelle et l'inscrire plus bas | Fait |

**Vague 2 — Mieux chercher (étape 8), chaque changement mesuré avant et après**

| Action | Statut |
| --- | --- |
| Chercher 20 à 30 candidats, les reclasser avec le reranker de Jina, garder les 4 à 6 meilleurs | Abandonné |
| Ajouter un seuil de pertinence sous lequel une fiche n'est pas envoyée à Claude | Abandonné |
| Ajouter la recherche par mots exacts (recherche hybride Qdrant), pour les numéros, sigles et références | Fait |
| Revoir la règle des 55 caractères de la reformulation, au moins pour les questions qui ne sont pas en français | Fait |
| Se servir des 10 index existants comme filtres : officiel d'abord, actualités et textes abrogés écartés, diversité des résultats | Fait |

Les deux abandons sont des réponses mesurées, pas des renoncements. Le seuil de pertinence : les distances des bonnes fiches recouvrent celles des fiches hors sujet, aucun seuil ne sépare les deux. Le reranker : le 9 décembre, un reclassement parfait du pool ne valait que +1,6 point ; au 10 décembre les fiches retenues (99,1 %) **dépassent** le pool de 30 (97,7 %), donc il n'y a plus rien à reclasser. À reprendre seulement si un futur relevé fait replonger l'écart.

L'action 5 a été livrée autrement que prévu, et c'est le changement le plus utile de la journée du 10. Plutôt que des filtres par index, `niveau_source()` classe chaque candidate : **niveau 1** fiche rédigée, **niveau 2** texte en vigueur (`loi_article`, `reglementation`), **niveau 3** fonds du Journal officiel ou tout texte marqué `abroge` / `remplace_tacitement`, où qu'il soit indexé. `PENALITE_JO` (0,10) s'ajoute à la distance du niveau 3, et `selectionner_finales()` n'en laisse passer que `MAX_FICHES_NIVEAU_3` (2) sur les 4 envoyées à Claude — sauf s'il n'y a pas d'autre candidate, pour ne pas museler une question à laquelle seul le JO répond. La recherche par référence exacte garde le droit d'ajouter une fiche au-delà. Les textes abrogés sont donc écartés non par un filtre mais par leur rang, ce qui est plus sûr : une fiche abrogée reste accessible si rien d'autre ne répond.

**Vague 3 — Mieux informer Claude (étapes 5 et 9)**

| Action | Statut |
| --- | --- |
| Ajouter à `kb_schema.py` un champ de statut juridique (en vigueur, modifié, abrogé) et un champ de date de l'information | En cours |
| Remplir ces deux champs pour les lots déjà en base, en commençant par les textes du Journal officiel | Fait |
| Transmettre la date, le lien et le statut dans `build_context()` | En cours |
| Revoir la consigne « Complète avec tes connaissances » pour les faits qui changent : personnes, tarifs, délais | À faire |

C'est la vague la moins avancée, et la seule qui reste structurante. Le statut juridique est fait : trois valeurs dans `kb_schema.STATUTS_JURIDIQUES`, 692 fiches marquées, et `_MENTIONS_STATUT` les annonce à Claude en toutes lettres (« ATTENTION : texte ABROGÉ par… »). **Le champ de date de l'information n'existe pas**, vérifié le 10 décembre : `kb_schema.py` ne porte que `date_indexation`, qui dit quand nous avons indexé, pas depuis quand le fait est vrai. C'est ce qui manquait aux 38 actualités de justice.gouv.dj dont 28 ne portent aucune année repérable.

`build_context()` transmet aujourd'hui la source, le titre, la catégorie, le statut juridique et, pour les fiches du Journal officiel, une mention d'origine datée (« texte d'origine de AAAA tel que paru : il a pu être modifié ou abrogé depuis »). Il ne transmet **ni l'URL, ni une date d'information** — les deux moitiés qui manquent à cette action.

**Vague 4 — Assainir et tenir à jour (étapes 1 à 4 et 11)**

| Action | Statut |
| --- | --- |
| Ajouter le titre dans le texte des 199 fiches Wikipédia et des pages d'avril | Fait |
| Statuer sur l'ancien annuaire (217 fiches `etablissement`) et sur les 30 actualités de justice.gouv.dj | Fait |
| Mesurer les tailles de fiches sur la base entière et lister celles qui sortent des bornes | Fait |
| Tenir une carte de couverture par sujet, pour choisir les prochains lots | En cours |
| Relancer chaque mois l'index du Journal officiel et signaler les textes qui touchent un lot existant | À faire |
| Retirer la correction du ministre de la Défense quand le décret paraîtra au Journal officiel | À faire |
| Trouver une lecture fiable des tableaux scannés, pour les grilles de tarifs et de taux | À faire |

La carte de couverture existe comme outil depuis le 10 décembre : `tools/auditer_base.py couverture` sonde 40 domaines de la vie publique et dit lesquels la base sert mal. Elle a déjà payé trois fois. La base servait le **Code minier de 1994**, abrogé par l'article 95 de celui de **2016** qui était absent : les 35 fiches de 2016 sont indexées, les 25 de 1994 marquées `abroge` et pénalisées. Le **Code des marchés publics** était tronqué, articles 1, 2, 28 et 29 manquants, 70 000 caractères sur 99 000 : remplacé par le texte complet du JO, 51 fiches. Et les codes pétrolier, des investissements, des zones franches et des pêches, signalés comme courts, ont été vérifiés contre le JO et sont **complets** — un faux positif qu'il valait mieux lever que supposer. Reste à en faire un relevé régulier plutôt qu'un passage unique, d'où « En cours ».

L'index mensuel du Journal officiel change de nature maintenant que le fonds est en base : il ne s'agit plus de signaler des textes à lire, mais d'ingérer l'incrément et de relancer la détection des textes périmés.

## Score de référence

Premier relevé le 9 décembre 2026, sur 172 questions couvrant les 15 lots. Le jeu de questions, le script et le détail des réponses sont dans `tests/rag_eval/`.

| Relevé | Questions | Bonne fiche retenue | Bonne fiche dans un pool de 30 | Rang moyen |
| --- | --: | --: | --: | --: |
| 09/12/2026 — jeu v1 (archive) | 172 | 95,3 % | 98,3 % | 1,5 |
| dont somali et arabe | 8 | 62,5 % | 87,5 % | 4,6 |
| 09/12/2026 — jeu v2 (archive) | 189 | 96,3 % | 95,8 % | 1,5 |
| dont lot references | 17 | 100 % | 70,6 % | 2,0 |
| dont somali et arabe (v2) | 8 | 62,5 % | 87,5 % | 4,4 |
| 09/12/2026 — jeu v3, hybride actif, reformulation sans seuil (archive) | 207 | 98,1 % | 94,7 % | 1,6 |
| dont lot mal\_ecrites | 18 | 94,4 % | 83,3 % | 2,3 |
| dont somali et arabe (v3) | 8 | 100 % | 87,5 % | 4,6 |
| 09/12/2026 — jeu v4, titres corrigés, attentes honnêtes (fin de l'ère Jina) | 219 | 97,3 % | 95,4 % | 1,7 |
| dont lot sujet\_dans\_le\_titre | 12 | 83,3 % | 91,7 % | 1,5 |
| 10/12/2026 — bascule Voyage 4 large | 219 | 97,7 % | 98,2 % | — |
| 10/12/2026 — Journal officiel indexé, sans pénalité | 219 | 94,1 % | 97,3 % | — |
| 10/12/2026 — Journal officiel, `PENALITE_JO` 0,10 | 219 | 97,7 % | 97,7 % | — |
| 10/12/2026 — niveaux de source et plafond du niveau 3 | 219 | 98,2 % | 97,7 % | — |
| **10/12/2026 — thèmes posés, Code minier 2016, marchés publics complet (RELEVÉ DE RÉFÉRENCE)** | **219** | **99,1 %** | 97,7 % | — |
| 10/12/2026 — questions d'usager rédigées | 100 | 97 % | 99 % | — |
| 10/12/2026 — questions d'usager courtes | 100 | 91 % | 99 % | — |

Le jeu a changé de nature le 10 décembre. Aux 219 questions adossées aux lots se sont ajoutées **200 questions d'usager** (`tests/rag_eval/questions_pratiques.json`, 100 rédigées et 100 courtes), dont les fiches attendues ne sont **jamais** du Journal officiel : c'est le garde-fou qui dit si le fonds noie la base. Le jeu de mesure passe donc de 219 à **419 questions**.

Deux mises en garde sur ces chiffres. Les questions courtes bougent de ±5 points d'un passage à l'autre, non-déterminisme de la reformulation Haiku : un écart sous 5 points n'y signifie rien. Et les 419 questions ne mesurent pas ce que le Journal officiel **apporte**, seulement ce qu'il ne casse pas — le lot de questions dont seul le JO détient la réponse reste à écrire.

Le jeu v2 ne se compare pas au v1 : 17 questions a reference ont ete ajoutees et 5 attentes trop etroites corrigees. Dans le releve v2, le rappel retenu depasse le rappel du pool, et c'est voulu — le pool reste purement semantique pour servir de plafond stable, alors que les fiches retenues passent par la recherche par mots exacts. Une fiche trouvee par sa reference et absente du pool est exactement l'effet recherche.

Deux mesures faites le meme jour, a jeu constant, qui changent l'ordre des chantiers. **Recherche hybride** : ensemble 94,2 % -> 97,4 %, lot `references` 70,6 % -> 100 %, aucun lot en baisse ; les cinq echecs initiaux etaient introuvables meme dans un pool de 30, donc aucun reclassement ne les aurait recuperes. **Reformulation Claude Haiku** : elle ne fait gagner aucune question et en fait perdre deux, pour un cout en jetons sur chaque question de plus de 55 caracteres — mais les 189 questions sont bien ecrites, alors que la reformulation existe pour les questions mal ecrites, que ce jeu ne represente pas. Il faut donc un lot de questions volontairement fautives avant de conclure.

Ce relevé déplace une priorité de l'audit. L'écart entre 95,3 % et 98,3 % est tout ce qu'un reclassement peut récupérer : trois points, pas davantage, et un rang moyen de 1,5 dit que la bonne fiche est presque toujours déjà en tête. Le reranker garde son intérêt, mais il n'est plus le premier levier. Les deux vrais trous sont ailleurs : les références exactes et les langues.

Trois questions n'ont aucune fiche attendue dans les 30 premières, et chacune était annoncée par l'audit :

- « Que dit la démarche PROC-29 ? » renvoie des textes sur les marchés publics. La recherche par le sens ne voit pas une référence exacte : c'est le cas d'école de la recherche hybride qui manque.
- « Quel est l'âge de la majorité civile à Djibouti ? » ne fait remonter ni le Code civil ni le Code de la famille ; la recherche part sur l'âge de la retraite.
- « Sidee baan u helaa kaarka aqoonsiga qaranka ? » (carte d'identité nationale, en somali) renvoie des textes d'organisation ministérielle.

Les 8 questions en somali et en arabe chiffrent pour la première fois l'écart de langue. Elles sont écrites par nous et n'ont pas été relues par un locuteur natif : l'écart est réel, sa valeur exacte reste à confirmer.

Deux chiffres suffisent, et ils mesurent la recherche, pas la rédaction :

1. **Rappel dans les fiches retenues** — part des questions dont au moins une fiche attendue figure parmi celles envoyées à Claude. C'est le plafond de ce qu'Amiin peut répondre : une fiche non retenue n'est jamais lue.
2. **Rang moyen de la première bonne fiche**, sur les questions où elle est trouvée. Il dit ce qu'un reclassement ferait gagner : les tests cités dans l'audit trouvent la bonne fiche en 3ᵉ, 4ᵉ et 7ᵉ position, donc hors des 4 retenues.

Quatre conditions, figées au relevé du 9 décembre et à ne plus changer, sans quoi deux scores ne se comparent pas : le même jeu de questions, les vecteurs de production Jina en mode « question », le même nombre de fiches retenues, et le nombre de fiches en base au moment du relevé.

Une évaluation des réponses elles-mêmes — le bon article cité, rien d'ajouté, un « je ne sais pas » quand la base n'a rien — viendra après, sur un sous-ensemble des mêmes questions.

## Journal des interventions

Une ligne par intervention, la plus récente en tête. Le détail technique des lots reste dans `ETAT_BASE_CONNAISSANCES.md` ; ce tableau ne retient que les chantiers de l'audit.

| Date | Intervention | Effet |
| --- | --- | --- |
| 09/12/2026 | Audit RAG terminé, ce journal ouvert, nombre de fiches vérifié sur le cluster | 9 051 fiches confirmées ; 6 mises en sécurité et 19 actions inscrites, aucune commencée |
| 09/12/2026 | Vague 1 faite : jeu de 172 questions, script de score branché sur les fonctions de recherche de l'API, relevé de référence (tests/rag\_eval/) | 95,3 % de bonne fiche retenue, 98,3 % dans un pool de 30, rang moyen 1,5 ; 3 lacunes confirmées ; 5 attentes trop étroites corrigées |
| 09/12/2026 | Mises en securite : 28 scripts archives sous archives/, garde-fou dur sur les 3 qui ecrivent dans le Qdrant de production, tools/surveiller\_base.py, tools/paquet\_hors\_pc.py, sauvegarde fraiche du jour | Relance accidentelle impossible sans AMIIN\_ARCHIVE\_AUTORISEE=oui ; baisse de fiches detectee en code 1 ; noyau irremplacable de 64 Mo pret dans \_hors\_pc/, pas encore sorti du PC |
| 09/12/2026 | Elagage des sauvegardes, palier 0 depose sur Google Drive, alerte par e-mail ajoutee a tools/surveiller\_base.py | 958 Mo liberes, 4 sauvegardes gardees (154 Mo) ; 4 Mo de travail humain hors du PC ; e-mail pret, destinataire SURVEILLANCE\_EMAIL a renseigner |
| 09/12/2026 | Vague 2, action 1 : index plein texte crees sur document et title, recherche par mots exacts branchee dans les deux pipelines derriere le drapeau RECHERCHE\_HYBRIDE (defaut 0), distances enregistrees par le script de score | Mecanisme verifie en direct sur PROC-29, 2016-199, 212/AN/07 et article 148 : la fiche citee passe en tete. Une seule place reservee au lieu de deux, la deuxieme ramenait du bruit. 20 tests passent. Score avant/apres encore du : requests n'atteint plus api.jina.ai depuis ce poste |
| 09/12/2026 | Recherche hybride mesuree et activee par defaut. Lot references ajoute au jeu de questions (17 questions adossees a des references reelles, jeu en version 2, 189 questions). Correctif issu de la mesure : le titre est interroge avant le corps. | A/B a jeu constant : ensemble 94,2 % -> 97,4 %, lot references 70,6 % -> 100 %, aucun lot en baisse. Seules les 15 questions a reference changent de fiches ; 6 passent de l'echec a la reussite, aucune l'inverse. Les 5 echecs initiaux etaient introuvables meme dans un pool de 30. |
| 09/12/2026 | Seuil de pertinence : calibrage mesure sur les 189 questions, action abandonnee | Les distances des bonnes fiches (p95 0,506) recouvrent celles des fiches hors-sujet (p05 0,368, minimum 0,344). Aucun seuil n'ecarte le bruit sans jeter des reponses justes : la distance cosinus de Jina ne separe pas le pertinent du hors-sujet sur cette base. Reponse mesuree, non un renoncement. |
| 09/12/2026 | Plafond du reranker Jina calcule sur le releve de reference, au lieu d'etre suppose | Un reclassement PARFAIT du pool ne gagnerait que +1,6 point (3 questions : onead-07, lang-so-03, lang-so-04), dont deux en somali. Le reranker n'est pas le levier : les langues le sont. Action a repousser derriere la vague sur les langues. |
| 09/12/2026 | Regle des 55 caracteres : lot mal\_ecrites cree (18 questions degradees a attente identique), seuil nomme LONGUEUR\_MIN\_REFORMULATION et ramene de 55 a 0. Jeu en version 3, 207 questions. Cout mesure avec la table de tarifs du projet (tools/mesurer\_cout\_reformulation.py). | La regle marchait a l'envers : une question mal ecrite est courte, une bien ecrite est longue. Mal ecrire coutait 27,8 points et la regle n'y changeait rien (72,2 % avec, 72,2 % sans, 94,4 % en reformulant). Le meme verrou expliquait le retard des langues : somali et arabe passent de 62,5 % a 100 %. Releve de reference v3 : 98,1 % sur 207 questions, 4 echecs reels. Cout : 0,000123 $ par question reformulee, 1,23 $ pour 10 000 requetes, soit 10 % du cout d'une requete sans cache de prompt et environ 29 % avec. Repli a 55 par variable d'environnement. |
| 09/12/2026 | Vague 2, action 5 mesurée avant d'être construite : filtres sur les 10 index (officiel d'abord, actualités écartées, diversité des résultats) | Trois des quatre volets sont sans objet, mesure faite : la base ne contient AUCUNE fiche d'actualités ; l'officiel passe déjà devant sans aucun filtre (encyclopedie 2,2 % de la base -> 0,4 % du retenu, fiche\_pratique 2 % -> 14,7 %, les 8 premières sources retenues toutes officielles) ; la redondance ne pèse que 1,7 % des places et est souvent justifiée (4 articles du même décret sur le Code de la route est le bon comportement). Le vrai problème adjacent est ailleurs : les textes périmés. |
| 09/12/2026 | Fonds du Journal officiel moissonné en entier sur le disque (58 226 textes). Détecteur de textes périmés croisé avec la moisson, règle de l'abrogation tacite ajoutée pour les textes qui fixent une valeur, statut remplace\_tacitement ajouté au schéma et à build\_context() | Relations vues : 7 textes depuis la base seule -> 12 textes / 66 fiches (0,73 %), car un texte dort abrogé en base quand le texte qui l'abroge n'est pas indexé. Quatre défauts trouvés et corrigés en route : mon extrapolation de 1 000 relations était 5 fois trop haute (205 en réalité, densité de 0,18 % avant 1977 contre 1,70 % sur 2000-2014) ; la règle tacite annonçait un décret sur un projet solaire remplacé par un arrêté sur les bourses, car 877 numéros du fonds (4,7 %) sont portés par des textes différents ; ma correction écartait à tort l'arrêté 2000-0002, dont l'objet est énoncé APRÈS la clause « Abrogeant » ; et perime\_par portait un numéro nu quand deux textes le partagent. Les 14 remplaçants portent désormais leur référence complète, départagée par les mots d'objet. 220 tests passent. RIEN n'est écrit en base. |
| 09/12/2026 | Statut juridique ECRIT en production : 66 fiches de 12 textes marquees (48 modifie, 10 remplace\_tacitement, 8 abroge), index statut\_juridique cree. Regle de l'abrogation tacite durcie apres coup. | Verifie de bout en bout sur << Quel est le prix du kWh ? >> : la 4e fiche envoyee a Claude, l'arrete de 1983, porte desormais << ATTENTION : texte ABROGE par 2000-0002/MERN >>. C'est le defaut qui a ouvert ce chantier. Defaut trouve APRES l'ecriture et corrige : le champ date du Journal officiel est la date de PARUTION, pas celle du texte (la Decision 2023-452 y est datee du 04/11/2026), et elle ne concorde avec l'annee du numero que dans 69,2 % des cas. La regle tacite s'y fiait seule, ce qui aurait inverse la chronologie d'un texte sur trois. L'annee du numero fait desormais foi. Les 66 marques ont ete reverifiees sous la regle stricte : memes 12 textes, aucune a reprendre. Decret 2008-0103 (8 fiches) toujours en attente de relecture humaine. |
| 09/12/2026 | Vague 4 : titre remis dans le texte de 83 fiches (tools/ajouter\_titre\_au\_texte.py, liste blanche de sources, journal de retour arriere). Lot sujet\_dans\_le\_titre cree, 12 questions, jeu en version 4 (219 questions). | Lot : 75,0 % -> 83,3 % retenues, pool 83,3 % -> 91,7 %, rang moyen 1,8 -> 1,5. Ensemble 219 questions : 96,8 % -> 97,3 %. L'audit annoncait << les 199 fiches Wikipedia >> : c'est 46 sur 199, et 157 fiches en tout sur sept sources. Surtout, le correctif NE PEUT PAS s'appliquer partout : 74 des 157 sont ecartees, car << Visa et formalites d'entree a Djibouti (partie 4) >> parle de la poste et du climat et (partie 5) de la location de voiture. Prefixer ce titre aurait fait passer une fiche sur la location de voiture pour une fiche sur les visas. Ecartees aussi justice.gouv.dj (titre = fragment de phrase mal decoupe), banque-centrale.dj (titres vides de contenu) et 13 fiches du Code general des impots qui sont des tables de concordance brutes, qu'aucun titre ne rend repondables. 37 071 jetons Jina. 16 tests. |
| 09/12/2026 | Non-regression du correctif de titre controlee : deux defauts de MESURE, dont une conclusion que j'ai annoncee trop vite | Le lot codes semblait tomber de 93,3 % a 86,7 %. Deux defauts, pas un. Premier : l'attente de code-03 (<< age de la majorite civile >>) etait si lache qu'elle REUSSISSAIT sur une fiche qui ne mentionne pas l'age, celle de la loi 56/AN/14 modifiant les titres 6 et 7 du Code de la famille. Attente resserree a texte\_contient << 18 ans revolus >>, qui ne designe qu'une fiche, l'article 169 du Code de la famille. Second : j'ai d'abord annonce que codes revenait a 93,3 % avec l'attente juste, sur la foi d'un passage sur ce seul lot ; le releve complet donne 86,7 %. C'est code-11 qui est instable (non-determinisme de Haiku a temperature 0, environ 3 questions sur 207 basculent entre deux passages identiques), et le passage isole etait l'exception. Verification faite : aucune des 4 fiches retenues pour code-03 AVANT le correctif ne contient << 18 ans revolus >>, donc code-03 aurait deja echoue avec l'attente juste. Aucune regression, mais parce que la reference d'avant etait surevaluee, pas parce que le lot serait revenu a son niveau. code-03 devient une vraie lacune de recherche : la reponse est en base sans etre retrouvee, meme dans un pool de 30. Fait decouvert au passage : la base mele 2 783 identifiants de points entiers et 6 268 UUID (sequelle de la migration ChromaDB d'avril), ce que l'audit ne mentionnait pas ; convertir les entiers en chaine fait refuser l'ecriture par Qdrant. |
| 09/12/2026 | Vague 4 : taille des fiches mesuree sur la base entiere ; ministre de la Defense verifie contre la moisson du Journal officiel | Tailles : faux probleme. 83,5 % des fiches dans les bornes, aucune au-dela de 683 mots ; les 415 << trop courtes >> sont a 412 des fiches d'annuaire, dont la brievete est normale, et les 370 << trop longues >> a 279 des articles de loi qu'on ne peut pas couper. Le vrai defaut etait ailleurs, et l'histogramme le masquait : 111 fiches commencent au milieu d'une phrase. Ministre de la Defense : la correction doit RESTER. Le fonds ne contient aucun decret de composition du gouvernement posterieur a 1971, et il est a jour au 26/11/2026, donc l'absence est significative. Verifiable automatiquement desormais. |
| 09/12/2026 | Vague 4 : sort de l'ancien annuaire (217 fiches etablissement) et des actualites de justice.gouv.dj, tranche par la mesure. Conclusion : NE RIEN SUPPRIMER. | Ancien annuaire : a garder. Seules 13 des 217 fiches portent un nom deja present dans l'annuaire v2.0 et 81 un etablissement proche — 136 n'ont donc AUCUN equivalent, et les supprimer perdrait du contenu. Elles pesent 2,4 % de la base pour 0,9 % des places retenues sur les 219 questions : sous-representees, pas envahissantes. Actualites justice : 552 fiches au total et non 30, dont 38 d'evenements ponctuels (ateliers, visites, ceremonies). Elles occupent 0 des 876 places retenues : elles ne remontent jamais, donc ce n'est pas un probleme de recherche. Leur seul risque est la peremption, et 28 des 38 ne portent aucune annee reperable — ce qui plaide pour le champ << date de l'information >> de la vague 3, pas pour une suppression. |
| 09/12/2026 | Ce journal verse dans le depot : JOURNAL\_AUDIT\_RAG.md, genere par tools/journal\_audit\_en\_markdown.py | Le doc reste la source, c'est ici qu'on ecrit, avec les menus de statut. Mais un doc hors du depot n'est ni sauvegarde, ni diffable, ni lisible hors ligne, et le journal est la seule trace des mesures avant/apres. La copie Markdown est fidele : 25 menus de statut, 8 tableaux, 7 listes, les liens et les blocs de code passent. Regle : on edite le doc, puis on regenere la copie ; le fichier porte un en-tete qui l'interdit en edition directe. Deux defauts du doc corriges en passant : le palier 0 portait des asterisques litterales au lieu d'un gras, et l'etiquette RELEVE DE REFERENCE etait restee sur le jeu v3. |
| 10/12/2026 | Bascule vers Voyage 4 large, Jina gardé comme retour arrière. `embeddings.py` centralise fournisseur et collection ; Voyage dès que `VOYAGE_API_KEY` existe, `EMBEDDINGS_PROVIDER=jina` pour revenir sans redéployer | 219 questions : Jina 97,3 % → Voyage 97,7 %. La réserve du 09/12 — Voyage ne documente aucune liste de langues — n'a pas été levée par la documentation mais par le relevé, lot des langues compris. Le quota gratuit de 200 M de jetons est ce qui a rendu l'indexation du Journal officiel possible : le plafond Jina (1,81 M restants pour 24 M de besoin) l'interdisait. Collection `djibouti_knowledge_voyage4`, l'ancienne gardée intacte à 9 051 fiches |
| 10/12/2026 | Journal officiel indexé depuis l'indépendance : 21 352 fiches, `theme=jo_fonds`, 9,7 M de jetons Voyage, 28 min. Base : 9 051 → 30 461 fiches | À égalité le fonds écrasait les fiches rédigées : 97,7 % → **94,1 %**, le JO prenant 174 des 876 places retenues (des décrets d'attributions de 2011 devant celui de 2026, un aménagement de 1997 du Code du travail de 1952). `PENALITE_JO` 0,10 rétablit 97,7 % en ne lui laissant qu'une place, et un contrôle sur 10 questions dont seul le JO a la réponse en voit 7 servies. Sélection documentée : année du numéro et non date de parution (69 % de concordance), 1 054 actes individuels écartés, codes déjà consolidés écartés. Retour arrière : `--retirer`, ou `PENALITE_JO=5` |
| 10/12/2026 | Niveaux de source : `niveau_source()` (1 rédigée, 2 en vigueur, 3 fonds du JO ou texte abrogé / dépassé), plafond `MAX_FICHES_NIVEAU_3` à 2 sur 4, mention d'origine datée pour les fiches du JO. Livre l'action 5 de la vague 2, autrement que prévu | 219 questions 97,7 % → **98,2 %**. Les textes abrogés sont écartés par leur rang et non par un filtre, donc une fiche abrogée reste accessible quand rien d'autre ne répond — plus sûr qu'un filtre dur. Ajout de 200 questions d'usager dont les fiches attendues ne sont jamais du JO : le jeu passe à 419 questions |
| 10/12/2026 | Textes périmés relancés sur la base Voyage, et détection étendue par le fonds indexé | 12 textes / 66 fiches → **120 textes / 692 fiches** (438 `modifie`, 135 `remplace_tacitement`, 119 `abroge`), comptés sur le cluster. Un texte dormait en vigueur tant que le texte qui l'abroge n'était pas indexé : c'est la raison du facteur 10. Deux décrets restent à relire à la main, `2008-0103` et `78-065`, rien n'est écrit sur eux |
| 10/12/2026 | Carte de couverture outillée (`tools/auditer_base.py couverture`, 40 domaines), thèmes posés sur les 2 783 fiches qui n'en avaient pas, Code minier 2016 et Code des marchés publics complétés | 219 questions 98,2 % → **99,1 %**. La base servait le Code minier de 1994, abrogé par celui de 2016 qui était absent ; le Code des marchés publics était tronqué de 29 000 caractères. Les codes pétrolier, investissements, zones franches et pêches, signalés courts, sont en fait complets — faux positif levé par vérification plutôt que supposé. Plus aucune fiche sans thème, 132 thèmes |
| 10/12/2026 | Reranker Jina abandonné, sur mesure et non par renoncement | Les fiches retenues (99,1 %) dépassent désormais le pool de 30 (97,7 %) : il n'y a plus rien à reclasser. Le 09/12 un reclassement parfait valait déjà seulement +1,6 point. À reprendre si un futur relevé fait réapparaître l'écart |
| 10/12/2026 | Point d'étape sur l'alerte de surveillance, demandé avant de l'armer | Défaut trouvé : l'alerte n'a **jamais été armée**. Le script et le destinataire existent, mais aucune tâche planifiée ne l'appelle et sa référence est restée sur `djibouti_knowledge` à 9 051 fiches, alors que la production est à 30 461 sur Voyage. En l'état l'incident du 25/11 mettrait encore cinq jours à se voir. Piste retenue à étudier : faire porter le contrôle par le serveur Render plutôt que par une tâche Windows sur un seul PC |
| 10/12/2026 | Hébergement Render vérifié sur le tableau de bord, et `render.yaml` corrigé sur deux points faux | Le fichier décrivait un service qui n'existe pas : `name: amiin-api` alors que le service s'appelle **`amiin`** (`amiin-api.onrender.com` renvoie un 404 Render), et `plan: free` alors que l'instance est **payante, 0,5 CPU / 512 Mo**. Une synchronisation du Blueprint aurait donc créé un second service gratuit aux variables vides, au lieu de mettre à jour celui-ci. Trois consignes renvoyant au mauvais onglet corrigées (`JOURNAL.md` ×2, `docs/SESSION_LOCALE.md`). Deux inquiétudes levées : l'instance payante ne se met jamais en veille, donc un minuteur interne suffit à la surveillance ; et `amiin-db` est payante, créée il y a 6 mois, donc hors du piège de l'expiration à 30 jours des Postgres gratuits. Reste à surveiller : son stockage est à 10 % de 1 Go avec l'autoscaling **désactivé** |
| 10/12/2026 | Surveillance de la base portée par le serveur : `surveillance.py`, minuteur dans le `lifespan` de l'API, endpoints `/v1/admin/surveillance` derrière `LOG_SECRET`. 27 tests, suite à 337 | Quatre contrôles, et le premier ne suffit pas. **Nombre de fiches** contre une référence tenue dans PostgreSQL — pas un fichier, le disque de Render étant effacé à chaque déploiement — et par collection, de sorte qu'un changement de fournisseur ouvre une référence neuve au lieu d'alerter à tort. **Cohérence** fournisseur / collection / dimension des vecteurs : un décalage y est silencieux, la recherche rend du faux sans lever. **Question témoin** (« acte de naissance » doit ramener PROC-10) : le compte peut être juste pendant que la recherche est cassée, et c'est le seul contrôle qui teste la chaîne entière. **Stockage PostgreSQL**, l'autoscaling étant désactivé sur `amiin-db`. Deux défauts trouvés par les tests avant livraison : `derniere_alerte` était inscrite AVANT la décision d'envoyer, si bien que la toute première alerte se taisait elle-même ; et une référence illisible s'affichait comme une baisse de fiches, ce qui aurait fait chercher un incident inexistant. Contrôle réel passé sur la base de production : témoin en rang 1, cohérence Voyage/1024 bonne, 30 461 fiches comptées |
