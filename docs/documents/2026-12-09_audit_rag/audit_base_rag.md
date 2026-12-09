# Base de connaissances Amiin — audit RAG étape par étape

Dec 9, 2026 · @Guuleed

## Fiche récapitulative

La base Amiin est bien construite, mais mal interrogée et pas mesurée. Les 7 étapes de préparation (sources, nettoyage, découpage, contexte, métadonnées, vecteurs, stockage) sont solides. La recherche, le contexte envoyé à Claude, l'évaluation et la fraîcheur sont les maillons faibles. Base au 02/12/2026 : 9 051 fiches dans Qdrant Cloud.

| # | Étape | Verdict | Ce que nous avons fait | Ce qui manque | Ce que ça nous empêche de faire |
| --- | --- | --- | --- | --- | --- |
| 1 | Choisir et vérifier les sources | Solide | Sources officielles (Journal officiel, sites des administrations), archives web si un site est en panne, tri des actualités et données personnelles | Une liste des sources jamais collectées tenue à jour (economie.gouv.dj, ant.dj, brochures CNSS) | Savoir d'un coup d'œil quels sujets Amiin ne couvre pas |
| 2 | Extraire et nettoyer | Solide | Menus retirés, coquilles du JO corrigées, OCR et transcriptions manuelles des scans | Lecture fiable des tableaux scannés | Répondre sur les grilles de tarifs ou de taux encore en image |
| 3 | Découper en morceaux | Solide | Lois par article regroupés (≈ 380 mots), pages en morceaux de 330 à 430 mots | Un seul découpage pour toute la base : les fiches d'avril suivent encore l'ancien | Garantir une qualité égale entre anciens et nouveaux lots |
| 4 | Remettre le contexte dans le morceau | Solide | En-tête « intitulé + date du JO », titre de page en tête, phrases calquées sur les questions | Le même traitement pour les fiches d'avril | Retrouver un vieux morceau qui ne dit pas de quoi il parle |
| 5 | Métadonnées | Solide | Format unique `kb_schema.py`, catégories fermées, thème par lot, date d'indexation | Un champ « en vigueur / abrogé » et la date du texte lui-même | Écarter automatiquement un texte abrogé ou trop ancien |
| 6 | Vectorisation | Solide | Jina v3, mode « passage » pour indexer et « question » pour chercher | Un test comparatif du modèle sur nos propres questions | Savoir si un autre modèle trouverait mieux |
| 7 | Stockage et sauvegardes | Solide | Identifiants stables, remplacement par lot, simulation avant écriture, sauvegarde automatique | Une copie des sauvegardes hors du PC, l'archivage des scripts dangereux | Survivre à la perte du PC ou à un nouveau `migrate_to_qdrant.py` |
| 8 | Recherche | À renforcer | Recherche par le sens, reformulation par Claude pour les longues questions | Plus de candidats, reclassement, recherche par mots exacts, seuil de pertinence | Trouver « arrêté 2016-199 » ou « PROC-29 », et ne pas envoyer de fiches hors sujet |
| 9 | Contexte envoyé à Claude | À renforcer | Source, titre et catégorie de chaque fiche | Date, lien et statut de la fiche | Citer le lien, dater une information, préférer le texte récent |
| 10 | Évaluation | Manquant | 12 à 15 questions testées à la main par lot | Un jeu de questions permanent et un score calculé | Prouver qu'un changement améliore ou casse quelque chose |
| 11 | Fraîcheur des données | À renforcer | Date d'indexation sur chaque fiche, corrections notées dans le journal | Une surveillance du Journal officiel et des sites, des relances planifiées | Savoir qu'une fiche est périmée avant qu'un utilisateur ne le découvre |

**Les trois chantiers prioritaires**

1. Construire le jeu de test et le score (étape 10). Sans lui, aucune amélioration ne peut être prouvée.
2. Améliorer la recherche (étape 8) : 20 à 30 candidats, reclassement, recherche hybride, seuil.
3. Enrichir le contexte et les métadonnées (étapes 5 et 9) : date, lien, statut juridique.

## Ce qu'est une base RAG et comment lire ce dossier

Une base RAG sert à donner à Claude, au moment de chaque question, les quelques textes qui contiennent la réponse. RAG signifie « génération augmentée par la recherche » : on cherche d'abord, Claude rédige ensuite à partir de ce qu'on a trouvé. Claude ne connaît pas les décrets djiboutiens de 2026 ; sans la base, il invente ou répond avec des informations anciennes.

La chaîne compte 11 étapes en trois familles :

- **Préparer la base, une fois par lot (étapes 1 à 7)** : choisir les sources, extraire le texte, le découper, ajouter le contexte et les étiquettes, calculer les vecteurs, stocker.
- **Répondre, à chaque question (étapes 8 et 9)** : chercher les bonnes fiches, puis les présenter à Claude.
- **Piloter, en continu (étapes 10 et 11)** : mesurer la qualité, garder les données à jour.

&#91;embedded content: La chaîne RAG d'Amiin · 11 étapes, 3 familles, verdict par couleur\]

Les étapes 1 à 7 sont toutes solides ; les quatre suivantes, qui décident de la qualité vécue par l'utilisateur, sont à renforcer ou manquantes.

La base a connu deux époques. En avril 2026, une base locale ChromaDB construite par des scrapers génériques. Depuis fin novembre 2026, la base de production Qdrant Cloud, remplie par lots thématiques (CNSS, EDD, ONEAD, gouvernement…) qui suivent tous la même méthode : `collect` → `build` → `compare` → `ingest`. Les fiches d'avril sont encore en base à côté des nouvelles.

Chaque étape ci-dessous suit le même plan : à quoi elle sert, ce que nous avons fait avec des exemples, ce qui manque, à quoi ça servirait, pourquoi ça manque, ce que ça nous empêche de faire. Le mot « fiche » désigne un morceau de texte indexé dans la base (en anglais, un « chunk »).

## Étape 1 — Choisir et vérifier les sources (solide)

**À quoi elle sert.** Une réponse d'Amiin ne peut pas être meilleure que le texte qu'on lui a fourni : un RAG répète ce qu'il trouve, même faux. Cette étape décide quelles sources sont fiables et à jour, et ce qu'on exclut.

**Ce que nous avons fait.**

- Le texte officiel passe en premier. Dans le lot métiers, 122 lois et décrets du recueil de la Chambre de commerce (2012) ont été retrouvés au Journal officiel et repris dans leur version officielle. Dans le lot Guichet unique, les lois scannées ont été remplacées par leur texte JO.
- Un site en panne n'arrête pas la collecte. edd.dj coupait la connexion : 17 pages ont été reprises de web.archive.org, avec la date de capture dans l'en-tête de chaque fiche.
- Les exclusions sont motivées. Actualités mises à part (`actualites.jsonl`), données de démonstration du nouveau site onead.dj écartées, `developpeurs.pdf` supprimé (téléphones et numéros d'identité de candidats), education.gov.dj retiré (pages vides), 68 agréments accordés à des sociétés écartés.
- Les contradictions sont signalées dans les fiches. Exemple : pose d'un compteur d'eau de 100 mm à 33 130 FD sur le site, 38 130 FD dans l'arrêté.
- Chaque lot a son rapport (`data_X/rapport.md`) : textes retenus, textes écartés et pourquoi.

**Ce qui manque.**

*Une carte de couverture par sujet.*

- À quoi ça servirait : voir quels sujets de la vie courante sont couverts, partiellement couverts ou absents, et choisir le prochain lot.
- Pourquoi ça manque : le suivi est tenu lot par lot dans `ETAT_BASE_CONNAISSANCES.md`, pas par sujet de question. Les trous sont dispersés dans le texte : economie.gouv.dj et ant.dj jamais collectés, brochures CNSS n° 1 et 2 non téléchargées, collectivités locales reportées, sites du ministère des Affaires sociales et de l'Éducation inaccessibles.
- Ce que ça nous empêche de faire : savoir d'avance qu'Amiin ne peut pas répondre sur un sujet, et prioriser les lots selon les questions réellement posées.

*Un niveau de fiabilité par source.*

- À quoi ça servirait : faire passer un texte du JO ou une fiche officielle avant une fiche Google Places ou Wikipédia quand les deux répondent à la même question.
- Pourquoi ça manque : toutes les fiches ont le même poids. L'annuaire mélange 583 entrées Google Places, 105 du registre InfoClipper et 188 rédigées « de connaissance générale », à côté des 217 fiches de l'ancien annuaire.
- Ce que ça nous empêche de faire : garantir que l'officiel l'emporte. Les tests le montrent : pour « adresse du Guichet unique », la fiche officielle sort 7ᵉ ; pour « agence ONEAD Balbala », 3ᵉ, derrière Google Places. L'annuaire contient même une « Société Djiboutienne d'Eau » qui n'existe pas.

## Étape 2 — Extraire et nettoyer le texte (solide)

**À quoi elle sert.** Transformer une page web, un PDF ou un scan en texte propre. Le bruit (menus, en-têtes répétés, pieds de page, mots mal lus) déforme les vecteurs : une fiche peut remonter parce qu'elle contient le menu du site, pas parce qu'elle répond.

**Ce que nous avons fait.**

- Pages web : menus, pieds de page et scripts retirés (`page_text`, `html_to_text`). Bruits propres à un site supprimés : la devise « Unité - Egalité - Paix » répétée sur presidence.dj, un texte publicitaire « situs slot » injecté dans 4 pages de interieur.gouv.dj.
- PDF : lecture avec `fitz` ou `pdfplumber`, pages de sommaire sautées (26 pages pour le Code civil).
- Scans : OCR de Windows (`tools/ocr_windows.ps1`) avec un avertissement en tête de fiche, ou transcription à la main quand l'enjeu le justifie. Exemple : l'arrêté tarifaire de l'eau 2014-738, transcrit puis contrôlé sur le scan.
- Erreurs de lecture corrigées automatiquement (`normaliser_articles`) : « Art. ler » devient « Art. 1er », la coquille « Alrtice » du JO devient « Article ».
- Valeurs vides « nan » retirées (`kb_schema.clean_document`) : 217 fiches établissement nettoyées le 30/11.
- Contrôle de perte : le découpage d'un texte du JO signale quand il reprend moins de 90 % des mots.

**Ce qui manque.**

*L'extraction fiable des tableaux.*

- À quoi ça servirait : les tarifs, barèmes, taux de cotisation et grilles de frais sont presque toujours en tableau. Ce sont des réponses très demandées.
- Pourquoi ça manque : l'OCR de Windows lit le texte, pas les tableaux. Les tableaux du JO en ligne sont parfois illisibles (cas de l'arrêté ONEAD). Chaque grille est donc transcrite à la main, au cas par cas.
- Ce que ça nous empêche de faire : traiter les tableaux à grande échelle. Dans le lot métiers, 56 fiches n'ont été reprises que partiellement à cause des tableaux et des en-têtes de page. Les 167 PDF de la Banque centrale et les 83 des Douanes, remplis de tableaux, restent de côté.

*Un contrôle automatique de la propreté des fiches.*

- À quoi ça servirait : repérer sans tout relire les fiches pleines de caractères bizarres, de mots coupés ou d'en-têtes de page répétés.
- Pourquoi ça manque : les lots récents sont relus à la main, lot par lot. Les fiches d'avril (pages web, Wikipédia, codes) n'ont jamais eu ce contrôle.
- Ce que ça nous empêche de faire : connaître la part de fiches de mauvaise qualité dans la base, et les corriger avant qu'elles ne prennent la place d'une bonne fiche.

## Étape 3 — Découper en morceaux (solide)

**À quoi elle sert.** La recherche ne compare pas une question à un document entier, mais à des morceaux. Un vecteur résume un morceau en un seul point : trop long, il se dilue ; trop court, il perd son sens. Il faut aussi couper aux frontières naturelles (article, paragraphe) pour ne pas séparer une règle de son exception.

**Ce que nous avons fait.** Chaque type de contenu a sa règle :

| Contenu | Règle de découpage | Taille visée | Script |
| --- | --- | --- | --- |
| Textes du JO (lots récents) | Par article, articles d'une même section regroupés | ≈ 380 mots, 480 au plus | `split_articles` + `group_articles` |
| Pages web et PDF (lots récents) | Aux sauts de ligne ; un dernier morceau de moins de 60 mots est fusionné | ≈ 330 mots, 430 au plus | `decouper` |
| Fiches rédigées | Aux sauts de ligne | ≈ 400 mots, 500 au plus | `fiches_md` |
| Annuaire v2.0 | Une fiche par établissement | Variable | `indexer_annuaire_qdrant.py` |
| Codes nationaux (avril) | Par article, articles courts regroupés | 280 à 480 mots | `indexer_code_*.py` |
| Wikipédia et pages web (avril) | Fenêtre de mots avec 50 mots de chevauchement | 480 à 500 mots | `scraper_enrichissement.py`, `scrapper.py` |

Deux exemples montrent que le découpage a été testé et corrigé :

- La composition du gouvernement était un seul bloc de 26 ministres. Pour « qui est le ministre de la santé ? », il ne sortait même pas dans les 30 premiers résultats. Découpé en une fiche par membre, il sort en 2ᵉ position.
- Le découpage par article perdait le texte placé sous un titre de section sans « Article » (annexes, listes). L'option `garder_hors=True` l'a corrigé : 32 lignes de la loi sur l'Habitat récupérées.

**Ce qui manque.**

*Un découpage homogène pour toute la base.*

- À quoi ça servirait : que chaque fiche, ancienne ou récente, respecte les frontières du texte et une taille maîtrisée.
- Pourquoi ça manque : les fiches d'avril (Wikipédia, pages web, une partie des codes) ont été coupées par fenêtre de mots, parfois au milieu d'une phrase. Le diagnostic d'avril avait trouvé 11 fiches de plus de 700 mots. Refaire ces lots demande de recollecter et de payer à nouveau les vecteurs.
- Ce que ça nous empêche de faire : garantir la même qualité partout. Un article de code peut être coupé en deux, et chaque moitié répond mal.

*Une mesure des tailles sur la base entière.*

- À quoi ça servirait : repérer d'un coup les fiches trop longues (diluées) ou trop courtes (sans contexte).
- Pourquoi ça manque : la taille est contrôlée au moment du `build` de chaque lot, jamais sur l'ensemble après coup.
- Ce que ça nous empêche de faire : savoir combien de fiches sortent des bornes, et lesquelles reprendre en premier.

Les lots récents n'ont pas de chevauchement entre morceaux. Ce n'est pas un défaut ici : le découpage suit les articles et les paragraphes, ce qui limite les phrases coupées.

## Étape 4 — Remettre le contexte dans chaque morceau (solide)

**À quoi elle sert.** Un morceau découpé perd ce qui l'entourait. « Le taux est fixé à 4 % » ne dit ni de quel texte, ni de quel taux il s'agit. On réécrit donc en tête de chaque morceau ce qu'il faut pour le comprendre seul. C'est ce texte complet qui est vectorisé et lu par Claude.

**Ce que nous avons fait.**

- Textes du JO : chaque morceau commence par l'intitulé du texte, sa date de publication et la section. Exemple de tête : « Décret n° 2026-105/PRE portant attributions des ministères (Journal officiel de la République de Djibouti, publié le …) \[Section\] », puis les articles.
- Pages web et PDF des lots : le titre de la page en tête de chaque morceau. Les fiches rédigées répètent leur titre, avec « (suite) » sur les morceaux suivants.
- Codes nationaux : un titre du type « Art X-Y | Contexte | Sujet » placé dans le texte de la fiche.
- Faits précis formulés comme la question qu'on poserait : « Le Ministre de la Santé de Djibouti est Madame Mouna Osman Aden. »
- Avertissements dans le texte : date de capture pour les pages d'archive, « lu par OCR » pour les scans, « abrogé par l'arrêté 2016-199 » pour les anciens tarifs d'électricité, « texte reproduit tel qu'en 2012 » pour les arrêtés du recueil métiers.

**Ce qui manque.**

*Le titre dans les fiches Wikipédia et les pages d'avril.*

- À quoi ça servirait : qu'une fiche dise toujours de quoi elle parle.
- Pourquoi ça manque : `scraper_enrichissement.py` enregistre le texte de la section seul, sans le titre de l'article ni de la section. Le titre n'est que dans les métadonnées, que le vecteur ne voit pas.
- Ce que ça nous empêche de faire : retrouver un passage qui parle « du lac » sans le nommer. Ces 199 fiches et une partie des 777 pages web répondent moins bien qu'elles le pourraient.

*Une phrase de situation générée pour les longs textes.*

- À quoi ça servirait : ajouter en tête de chaque morceau une phrase qui le situe dans son document (« Cet article fixe les pénalités de retard de cotisation CNSS »). La technique s'appelle « recherche contextuelle ».
- Pourquoi ça manque : elle demande un appel à Claude par morceau lors de l'indexation, donc un coût, et l'en-tête JO couvre déjà une partie du besoin.
- Ce que ça nous empêche de faire : bien retrouver les articles du milieu d'un long décret, dont l'intitulé général ne dit rien de leur sujet propre. C'est une amélioration, pas une urgence.

## Étape 5 — Métadonnées (solide)

**À quoi elle sert.** Les métadonnées sont les étiquettes rangées à côté du texte : source, type, catégorie, date, lien. Elles ne servent pas à la recherche par le sens, mais à tout le reste : filtrer, trier, remplacer un lot, afficher et citer la source.

**Ce que nous avons fait.**

- Un format unique, `kb_schema.py`, imposé à tout script qui écrit : `normalize_payload()` refuse une fiche dont le type ou la catégorie est hors liste, ou dont le texte, le titre, la source ou l'identifiant manque.
- 8 types (article de loi, réglementation, page web, PDF, encyclopédie, fiche pratique, annuaire, établissement) et 23 catégories fermées. Les anciennes valeurs sont converties : « ministères » devient « gouvernement », « securite\_sociale » devient « protection\_sociale ».
- Un `theme` par lot (`cnss_retraite`, `edd_tarifs`, `egouv_sante`…). C'est lui qui permet de remplacer tout un lot sans toucher au reste.
- Des champs propres aux lois (`loi`, `chapitre`, `article_debut`, `article_fin`) et à l'annuaire (`quartier`, `telephone`, `latitude`, `longitude`). L'API et l'app les lisent : 603 des 899 établissements sont géolocalisés et s'ouvrent dans Maps.
- `url` n'est gardée que si c'est une vraie adresse web ; les fausses URL des lois (le nom du code) ont été supprimées.
- 10 index dans Qdrant pour filtrer vite. Contrôle : `tools/normaliser_base.py --dry-run` trouve 0 fiche hors format au 02/12.

**Ce qui manque.**

*Le statut juridique en étiquette.*

- À quoi ça servirait : marquer chaque texte « en vigueur », « modifié » ou « abrogé », pour écarter ou reléguer automatiquement un texte abrogé.
- Pourquoi ça manque : le statut est écrit dans le texte de la fiche (12 textes signalés dans le lot métiers, puis 21 et 4 fiches de ce lot marquées abrogées par les lots EDD et ONEAD), mais `kb_schema.py` n'a pas de champ pour lui.
- Ce que ça nous empêche de faire : filtrer les textes abrogés. Pour « frais de coupure d'électricité », les anciens arrêtés du lot métiers sortent devant les fiches EDD à jour.

*La date de l'information.*

- À quoi ça servirait : connaître la date du texte ou de la page (publication au JO, capture d'archive), pas seulement celle de l'indexation.
- Pourquoi ça manque : `date_indexation` dit quand la fiche est entrée en base. Une page de 2016 indexée en 2026 porte la date de 2026.
- Ce que ça nous empêche de faire : préférer la source la plus récente quand deux fiches se contredisent, ou dire à l'utilisateur « selon un tarif de 2007 ».

Le niveau de fiabilité par source (étape 1) manque pour la même raison. Et les étiquettes déjà présentes ne servent pas encore à la recherche du chat (étape 8).

## Étape 6 — Vectorisation (solide)

**À quoi elle sert.** Un modèle transforme chaque fiche en vecteur : une liste de 1 024 nombres qui représente son sens. Deux textes qui disent la même chose, même avec des mots différents, obtiennent des vecteurs proches. La question est vectorisée par le même modèle, et on cherche les fiches les plus proches d'elle.

**Ce que nous avons fait.**

- En avril : un petit modèle local (`paraphrase-multilingual-MiniLM-L12-v2`), puis passage de la distance euclidienne à la distance cosinus (`migrer_base_cosine.py`), mieux adaptée au texte.
- Aujourd'hui : Jina AI `jina-embeddings-v3`, 1 024 dimensions, distance cosinus.
- Le bon réglage du modèle : mode « passage » pour indexer les fiches, mode « question » pour chercher. Jina optimise chaque mode pour son rôle.
- Envoi par paquets de 32 fiches, avec nouvel essai automatique quand Jina limite le débit (erreur 429).
- Coût suivi par lot : 308 280 tokens pour le Guichet unique, 245 079 pour EDD. `normaliser_base.py` ne recalcule un vecteur que si le texte a changé.
- Côté API, les vecteurs des questions déjà posées sont gardés en mémoire pour ne pas repayer Jina.

**Ce qui manque.**

*Un test du modèle sur nos propres questions.*

- À quoi ça servirait : comparer Jina v3 à d'autres modèles multilingues sur des questions djiboutiennes réelles, et garder le meilleur.
- Pourquoi ça manque : il faut un jeu de questions avec les bonnes réponses connues, qui n'existe pas encore (étape 10).
- Ce que ça nous empêche de faire : savoir si un autre modèle trouverait plus souvent la bonne fiche.

*Une recherche aussi bonne en somali et en arabe.*

- À quoi ça servirait : la base est en français. Une question en somali doit retrouver les mêmes fiches qu'en français.
- Pourquoi ça manque : la reformulation par Claude traduit la question en français, mais elle ne se déclenche que pour les questions de 55 caractères et plus (étape 8). Une question courte en somali est cherchée telle quelle ; Jina v3 est multilingue, mais moins précis d'une langue à l'autre.
- Ce que ça nous empêche de faire : garantir la même qualité aux utilisateurs somalophones et arabophones. Aucun test ne mesure aujourd'hui cet écart.

Les textes sont gardés à côté des vecteurs : changer de modèle reste possible, au prix d'un recalcul complet des 9 051 fiches.

## Étape 7 — Stockage, mises à jour et sauvegardes (solide)

**À quoi elle sert.** Ranger vecteurs, textes et étiquettes dans une base qui cherche vite, et pouvoir la modifier sans rien casser : remplacer un lot, revenir en arrière, ne jamais créer de doublons.

**Ce que nous avons fait.** C'est le point fort du projet.

- Base Qdrant Cloud, collection `djibouti_knowledge`.
- Identifiant stable : l'identifiant Qdrant est calculé à partir de `original_id` (par exemple `cnss:page:retraite:2`). Relancer un lot remplace ses fiches au lieu de les dupliquer.
- `ingest` en quatre temps : simulation (`--dry-run`, qui affiche ce qui serait supprimé et ajouté), sauvegarde complète automatique, suppression de l'ancien lot par son `theme`, ajout du nouveau.
- Comparaison avant remplacement (`compare`). Pour la CNSS : sur 242 anciennes fiches, 131 reprises entièrement, 109 actualités mises à part, 2 abandonnées volontairement.
- Sauvegarde et restauration avec vecteurs (`tools/qdrant_backup.py`). Elles ont servi après l'incident du 25/11, quand la base était tombée de 5 212 à 3 548 fiches.
- Un journal tenu à jour (`ETAT_BASE_CONNAISSANCES.md`) : nombre de fiches avant et après chaque lot, sauvegarde utilisée, tokens dépensés.

**Ce qui manque.**

*Une copie hors du PC.*

- À quoi ça servirait : survivre à la perte du PC et du cluster en même temps.
- Pourquoi ça manque : `_backups_qdrant/` est exclu de git et reste sur le PC. Les dossiers `data_*/` ne sont pas dans le dépôt non plus. Or ils contiennent un travail humain impossible à refaire automatiquement : fiches rédigées, transcriptions de scans, rapports.
- Ce que ça nous empêche de faire : reconstruire la base après un sinistre. La cause de la disparition du cluster le 25/11 n'est pas établie (peut-être une suppression pour inactivité). Les seuls lots de fin novembre et début décembre ont coûté plus de 2,7 millions de tokens Jina.

*La mise à l'écart des scripts dangereux.*

- À quoi ça servirait : rendre impossible de relancer par erreur un script qui écrase la base.
- Pourquoi ça manque : `migrate_to_qdrant.py`, qui a reconstruit la base depuis la copie d'avril le 25/11, est toujours à la racine, protégé seulement par un avertissement dans la documentation. Une vingtaine d'anciens scripts ChromaDB sont aussi encore là.
- Ce que ça nous empêche de faire : écarter le risque de répéter l'incident du 25/11.

*Une alerte quand la base change de taille.*

- À quoi ça servirait : être prévenu si le nombre de fiches chute ou si la collection disparaît.
- Pourquoi ça manque : le nombre de fiches n'est vérifié qu'à la main. L'incident du 25/11 a été découvert lors de l'audit du 30/11, cinq jours plus tard.
- Ce que ça nous empêche de faire : réagir le jour même, avant que des utilisateurs reçoivent des réponses appauvries.

## Étape 8 — Recherche (à renforcer)

**À quoi elle sert.** À chaque question, retrouver parmi 9 051 fiches les quelques-unes qui contiennent la réponse. C'est l'étape qui décide de tout : une fiche parfaite qui n'est pas retrouvée ne sert à rien. Claude ne voit que ce que la recherche lui donne.

**Ce que nous avons fait.** Le circuit actuel dans `amiin_api.py` :

1. Un message purement conversationnel (« merci », « ok ») ne déclenche aucune recherche.
2. La question est vectorisée par Jina, en mode « question ».
3. Si elle fait 55 caractères ou plus et ne commence pas par « qui », « comment », « où », « combien », « pourquoi », « quand », « et », « mais »…, Claude Haiku la reformule en trois variantes en français : juridique, pratique, mots-clés. Chaque variante est cherchée et les résultats sont fusionnés.
4. Chaque recherche renvoie 6 fiches ; on garde les 4 plus proches. Sans reformulation, on prend directement les 4 plus proches.

**Ce qui manque.**

*Plus de candidats, puis un reclassement.*

- À quoi ça servirait : la recherche par vecteurs est rapide mais approximative. Un modèle de reclassement (« reranker », Jina en propose un) relit la question et chaque fiche ensemble, et remet les vraies réponses en tête. On cherche large (20 à 30 fiches), on reclasse, on garde les meilleures.
- Pourquoi ça manque : on ne garde que 4 fiches, nombre réduit pour économiser des tokens (environ −34 % sur les questions juridiques), et aucun reclassement n'a été mis en place.
- Ce que ça nous empêche de faire : lire les bonnes fiches mal classées. Nos propres tests en citent : contacts du Guichet unique en 7ᵉ position, Code de l'environnement en 4ᵉ, agence ONEAD de Balbala en 3ᵉ. Une fiche en 5ᵉ position n'est jamais lue par Claude.

*Une recherche par mots exacts (recherche hybride).*

- À quoi ça servirait : les vecteurs captent le sens, mais repèrent mal un numéro, une référence, un sigle ou un nom propre. La recherche hybride combine le sens et les mots exacts.
- Pourquoi ça manque : la collection Qdrant ne contient que des vecteurs de sens ; aucun index des mots n'a été créé.
- Ce que ça nous empêche de faire : répondre de façon sûre à « que dit l'arrêté 2016-199 ? », « PROC-29 », « article 148 du Code de l'environnement », « loi 212/AN/07 ». Pour une base juridique, ce sont des questions courantes.

*Un seuil de pertinence.*

- À quoi ça servirait : ne pas envoyer à Claude une fiche trop éloignée de la question, et savoir quand la base n'a rien.
- Pourquoi ça manque : le chat envoie toujours ses 4 fiches, quelle que soit leur distance. Seule la recherche de l'annuaire a un seuil.
- Ce que ça nous empêche de faire : distinguer « la base répond » de « la base n'a rien ». Claude reçoit des fiches hors sujet et peut s'en servir à tort.

*La reformulation pour les questions courtes.*

- À quoi ça servirait : retrouver la fiche même quand l'utilisateur n'emploie pas les mots du texte, et traduire en français une question posée en somali ou en arabe.
- Pourquoi ça manque : elle est coupée sous 55 caractères et pour les questions qui commencent par « qui », « comment », « combien »…, pour gagner environ 3 secondes et des tokens.
- Ce que ça nous empêche de faire : aider la plupart des vraies questions. « Qui est le directeur de l'ONEAD ? » (33 caractères) ou « Comment payer ma facture d'eau ? » ne sont jamais reformulées.

*Des filtres et une diversité des résultats.*

- À quoi ça servirait : utiliser les étiquettes de l'étape 5 pour favoriser l'officiel, écarter les actualités ou les textes abrogés, et éviter que les 4 places soient prises par 4 morceaux presque identiques.
- Pourquoi ça manque : `_search_with_embedding` accepte un filtre par catégorie, mais le chat ne s'en sert pas. Toutes les fiches sont candidates.
- Ce que ça nous empêche de faire : profiter du travail fait sur les métadonnées. L'ancien et le nouveau portail egouv, ou l'ancien annuaire et l'annuaire v2.0, peuvent occuper ensemble les 4 places sur la même démarche.

## Étape 9 — Contexte envoyé à Claude (à renforcer)

**À quoi elle sert.** Présenter les fiches trouvées à Claude pour qu'il réponde juste : qu'il sache d'où vient chaque information, de quand elle date, et ce qu'il doit faire quand la base ne répond pas.

**Ce que nous avons fait.**

- `build_context()` assemble les 4 fiches, chacune précédée d'une ligne `[Source 1 : source | titre | catégorie]`.
- Les consignes de Claude encadrent l'usage : utiliser en priorité le contexte, ne jamais fabriquer de donnée absente, citer le texte et le numéro d'article pour toute question de droit (« Code du travail djiboutien, art. 45 »), avouer un doute sur un numéro plutôt que l'inventer.
- Pas de recherche pour un message de politesse ni pour la seconde passe après un outil : moins de bruit et de coût.

**Ce qui manque.**

*La date et le statut de chaque fiche.*

- À quoi ça servirait : permettre à Claude de dire « selon l'arrêté tarifaire de 2014 », et de préférer le texte récent quand deux fiches se contredisent.
- Pourquoi ça manque : `build_context()` ne transmet que la source, le titre et la catégorie. La date d'indexation n'est pas envoyée, et la date du texte n'existe pas en étiquette (étape 5).
- Ce que ça nous empêche de faire : dater une réponse, et trancher entre deux fiches contradictoires autrement qu'au hasard de leur ordre.

*Le lien de chaque fiche.*

- À quoi ça servirait : citer une source vérifiable (la page du Journal officiel, le site de la CNSS) que l'utilisateur peut ouvrir.
- Pourquoi ça manque : l'`url` est dans les métadonnées, mais `build_context()` ne la transmet pas.
- Ce que ça nous empêche de faire : donner à l'utilisateur le moyen de vérifier, ce qui compte pour une app dont le nom signifie « digne de confiance ».

*Une frontière nette entre la base et la mémoire de Claude.*

- À quoi ça servirait : que les faits qui changent (ministres, directeurs, tarifs, délais) viennent toujours de la base, jamais de la mémoire de Claude, qui date de son entraînement.
- Pourquoi ça manque : la consigne dit « Complète avec tes connaissances si le contexte est insuffisant ». Sans seuil de pertinence (étape 8), Claude ne sait pas quand le contexte est insuffisant. Il reçoit toujours 4 fiches, pertinentes ou non.
- Ce que ça nous empêche de faire : garantir qu'une réponse sur le gouvernement ne cite pas un ancien ministre. C'est exactement le risque découvert le 29/08, quand la fiche de composition ne remontait pas.

## Étape 10 — Évaluation (manquant)

**À quoi elle sert.** Mesurer la qualité avec des chiffres, sur deux plans. La recherche : la bonne fiche est-elle dans les 4 envoyées à Claude, et à quel rang ? La réponse : est-elle exacte, fidèle aux fiches, avec le bon article cité ? Sans mesure, on ne sait pas si un changement améliore ou dégrade Amiin.

**Ce que nous avons fait.**

- Pour chaque lot, 12 à 15 questions posées à la base avec les vrais vecteurs de production, et le rang de la bonne fiche noté dans le journal. Environ 60 questions le 02/12 pour les lots sécurité, social, éducation et transport.
- Les échecs sont notés honnêtement : « Direction des Mines » renvoie d'abord aux mines du ministère de l'Énergie ; « résilier mon contrat d'eau » sort une fiche EDD en premier.
- C'est un test de ce type qui a révélé le problème de la composition du gouvernement le 29/08.
- Les campagnes de simulation (`tests/simulation/`) et les tests de l'API mesurent le coût, le cache et les quotas, pas la pertinence.

**Ce qui manque.**

*Un jeu de questions permanent.*

- À quoi ça servirait : environ 150 questions couvrant tous les lots, chacune avec la ou les fiches attendues, rejouées après chaque changement.
- Pourquoi ça manque : les questions sont écrites à la volée pour chaque lot, puis abandonnées. Les fichiers `q_securite`, `q_social`… sont restés sur le PC et ne sont pas dans le dépôt.
- Ce que ça nous empêche de faire : savoir si un nouveau lot fait reculer les anciens. Les 1 264 fiches métiers ont pu faire perdre des places aux fiches CNSS ou EDD sans que personne ne le voie.

*Un score calculé automatiquement.*

- À quoi ça servirait : un script qui donne le pourcentage de questions dont la bonne fiche est dans les 4 retenues, et son rang moyen. Il permet de décider avec des chiffres.
- Pourquoi ça manque : le contrôle est fait à l'œil, question par question.
- Ce que ça nous empêche de faire : arbitrer entre coût et qualité. Le passage de 8 à 4 fiches a été décidé sur le gain de tokens, sans mesurer ce qu'on perdait en pertinence. Même chose pour le seuil de 55 caractères de la reformulation.

*Une évaluation des réponses elles-mêmes.*

- À quoi ça servirait : vérifier que Claude cite le bon article, n'ajoute rien qui ne soit pas dans les fiches, et dit « je ne sais pas » quand la base n'a rien.
- Pourquoi ça manque : les tests s'arrêtent à la recherche ; personne ne relit les réponses de façon systématique.
- Ce que ça nous empêche de faire : détecter un numéro d'article inventé, ou une réponse faite de mémoire alors que la base disait autre chose.

*Des questions réelles d'utilisateurs.*

- À quoi ça servirait : tester sur ce que les gens demandent vraiment, avec leurs mots, leurs fautes et leurs langues.
- Pourquoi ça manque : les questions de test sont rédigées par nous, en français correct.
- Ce que ça nous empêche de faire : mesurer la qualité vécue par les utilisateurs. Un échantillon anonymisé des questions posées dans l'app suffirait.

## Étape 11 — Fraîcheur des données (à renforcer)

**À quoi elle sert.** L'information administrative change : remaniements, nominations, nouveaux tarifs, nouvelles lois. Une fiche juste hier peut être fausse aujourd'hui, et Amiin la répétera avec assurance. Cette étape repère ce qui est périmé et le remet à jour.

**Ce que nous avons fait.**

- Chaque fiche porte sa date d'indexation. Chaque lot peut être relancé et remplace proprement l'ancien.
- Les changements récents ont été cherchés au-delà des sites, souvent anciens. CNSS : pensions mensuelles depuis 2025, régime zone franche aligné en 2020, caisse militaire rattachée en 2026 — alors que le site date surtout de 2022.
- Le nouveau ministre de la Défense (nommé le 5/11/2026, décret pas encore au JO) est codé dans `CORRECTIONS` de `scraper_gouvernement.py`, avec la consigne de le retirer à la publication.
- Un index local des 8 596 intitulés du JO (`jo_index_titres.json`) sert à trouver le texte le plus récent et à repérer les textes abrogés.
- La liste de ce qui reste à faire par lot est tenue dans `ETAT_BASE_CONNAISSANCES.md` : sites à retenter, documents à télécharger.

**Ce qui manque.**

*Une surveillance du Journal officiel.*

- À quoi ça servirait : être prévenu quand un nouveau texte touche un lot existant (nomination, tarif, organisation d'un ministère).
- Pourquoi ça manque : l'index du JO a été téléchargé une fois, le 30/11, et n'est pas relancé.
- Ce que ça nous empêche de faire : savoir quand retirer la correction du ministre de la Défense, ou qu'un tarif d'eau ou d'électricité a changé, avant qu'un utilisateur ne le signale.

*Des relances planifiées.*

- À quoi ça servirait : relancer régulièrement la collecte des sites, et retenter ceux qui étaient en panne (edd.dj, justice.gouv.dj, economie.gouv.dj, mass.gouv.dj).
- Pourquoi ça manque : tout se fait à la main depuis le PC, lot par lot, quand on y pense.
- Ce que ça nous empêche de faire : garder la base à jour sans y consacrer une session de travail à chaque fois.

*Une durée de validité par type de fiche.*

- À quoi ça servirait : une composition du gouvernement se périme en quelques mois, le Code civil en plusieurs années. Une durée par type permettrait de sortir chaque mois la liste des fiches à revoir.
- Pourquoi ça manque : rien dans le format des fiches ne dit combien de temps elles restent fiables, et leur date d'origine manque (étape 5).
- Ce que ça nous empêche de faire : savoir quelles fiches sont probablement périmées aujourd'hui, et par où commencer.

## Plan d'action

La mesure passe en premier : chaque amélioration suivante doit être prouvée par le score, avant et après. Les mises en sécurité sont rapides et peuvent se faire en parallèle.

**Mesurer (étape 10)**

- [ ] Écrire un jeu d'environ 150 questions couvrant tous les lots, avec les fiches attendues, et le verser dans `tests/`.
- [ ] Écrire le script de score (bonne fiche dans les 4, rang moyen) et noter le score actuel comme point de départ.

**Mettre en sécurité (étape 7)**

- [ ] Copier `_backups_qdrant/` et les dossiers `data_*/` hors du PC (stockage en ligne ou dépôt privé séparé).
- [ ] Déplacer `migrate_to_qdrant.py` et les anciens scripts ChromaDB dans un dossier d'archives.
- [ ] Ajouter une alerte quand le nombre de fiches baisse.

**Mieux chercher (étape 8), en mesurant chaque changement**

- [ ] Chercher 20 à 30 candidats, les reclasser avec le reranker de Jina, garder les 4 à 6 meilleurs.
- [ ] Ajouter un seuil de pertinence sous lequel une fiche n'est pas envoyée.
- [ ] Ajouter la recherche par mots exacts (recherche hybride dans Qdrant).
- [ ] Revoir la règle des 55 caractères pour la reformulation, au moins pour les questions qui ne sont pas en français.

**Mieux informer Claude (étapes 5 et 9)**

- [ ] Ajouter à `kb_schema.py` un champ de statut juridique et un champ de date de l'information, puis les remplir pour les lots existants.
- [ ] Transmettre la date, le lien et le statut dans `build_context()`.
- [ ] Revoir la consigne « Complète avec tes connaissances » pour les faits qui changent (personnes, tarifs, délais).

**Assainir et tenir à jour (étapes 1 à 4 et 11)**

- [ ] Ajouter le titre dans le texte des fiches Wikipédia et des pages d'avril ; décider du sort de l'ancien annuaire (217 fiches) et des 30 actualités de justice.gouv.dj.
- [ ] Tenir une carte de couverture par sujet.
- [ ] Relancer chaque mois l'index du Journal officiel et signaler les nouveaux textes qui touchent un lot.

## Annexe — Fichiers du dépôt par étape

Les scripts actifs sont ceux de la base Qdrant ; les scripts d'avril écrivent dans l'ancienne base ChromaDB et ne sont plus relancés.

| Étape | Scripts actifs (Qdrant) | Scripts d'avril (ChromaDB, obsolètes) |
| --- | --- | --- |
| 1. Sources | `scraper_*.py` (étape `collect`), `indexer_reglementation_metiers.py`, `lot_commun.jo_collecte` | `crawler_links.py`, `titre.egouv.py`, `scrapper.py`, `scrapper_universel.py`, `scraper_enrichissement.py`, `scraper_banque_centrale.py`, `scraper_douanes.py` |
| 2. Extraction et nettoyage | `scraper_gouvernement.page_text`, `scraper_cnss.extraire`, `lot_commun.normaliser_articles`, `tools/ocr_windows.ps1` | `nettoyer_base.py`, `nettoyer_et_rescraper_egouv.py`, `correction_categorie.py`, `corriger_base_amiin.py`, `fix_wiki.py` |
| 3. Découpage | `scraper_cnss.decouper`, `scraper_gouvernement.split_articles` et `group_articles`, `lot_commun.fiches_md` | `indexer_code_*.py`, `indexer_codes_divers.py`, `indexer_droit_afrique.py`, `indexer_annuaire.py`, `run_all_indexers.py` |
| 4. Contexte | `lot_commun.jo_fiches` (en-tête JO), étape `build` des lots | Titres « Art X-Y » des `indexer_code_*.py` |
| 5. Métadonnées | `kb_schema.py`, `tools/normaliser_base.py` | — |
| 6. Vectorisation | `lot_commun.ingest`, `indexer_annuaire_qdrant.py` (Jina v3) | `migrer_base_cosine.py` (MiniLM local) |
| 7. Stockage | `lot_commun.ingest`, `tools/qdrant_backup.py`, `ETAT_BASE_CONNAISSANCES.md` | `migrate_to_qdrant.py` (ne jamais relancer), `visualiser_chunks.py` |
| 8. Recherche | `amiin_api.py` : `run_pipeline`, `expand_query`, `_search_with_embedding` | `amiin_rag.py` |
| 9. Contexte envoyé | `amiin_api.py` : `build_context`, consignes de Claude | `amiin_rag.py` |
| 10. Évaluation | Aucun script ; tests notés dans `ETAT_BASE_CONNAISSANCES.md` | — |
| 11. Fraîcheur | `CORRECTIONS` dans `scraper_gouvernement.py`, `jo_index_titres.json` (hors dépôt) | — |

Ce que l'app lit directement : `amiin_app_flutter/assets/data/annuaire_enrichi.json` (écrit par `indexer_annuaire_qdrant.py --export-flutter`) et `demarches_catalog.json` (écrit par `tools/generer_demarches_app.py`).
