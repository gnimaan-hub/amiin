# Score de la recherche documentaire

Mesure l'étape 8 de la chaîne RAG : parmi les 9 051 fiches de la base, la recherche
retrouve-t-elle celles qui contiennent la réponse ? Sans ce chiffre, aucun changement
de la recherche ne peut être défendu ni annulé sur preuve.

```
python tests/rag_eval/score.py                    # relevé rapide, vecteurs seuls
python tests/rag_eval/score.py --reformulation    # fidèle à la production (appelle Claude Haiku)
python tests/rag_eval/score.py --lot cnss --lot edd
python tests/rag_eval/score.py --pool 50 --markdown
python tests/rag_eval/score.py --sans-langues     # exclut le somali et l'arabe
```

### Comparer Jina et Voyage 4

```
python tools/construire_collection_voyage.py --simulation     # estime, n'écrit rien
python tools/construire_collection_voyage.py                  # copie Voyage de la base
python tests/rag_eval/score.py --json tests/rag_eval/resultats/ab_jina.json
python tests/rag_eval/score.py --embeddings voyage --json tests/rag_eval/resultats/ab_voyage_large.json
python tests/rag_eval/score.py --embeddings voyage --modele-question voyage-4-lite --json tests/rag_eval/resultats/ab_voyage_lite.json
```

La copie `djibouti_knowledge_voyage4` a les mêmes fiches et les mêmes métadonnées
que la production ; seul le vecteur change. Le script refuse un modèle sur la
mauvaise collection, et une collection Voyage sans index plein texte (la
recherche par références y échouerait en silence). Lancer les deux bras le
même jour, avec les mêmes options ; la reformulation par Haiku n'étant pas tout
à fait déterministe, comparer d'abord sans `--reformulation`.

Le script importe `amiin_api.py` et appelle **ses** fonctions de recherche
(`_cached_embed`, `_should_expand`, `expand_query`, `_search_with_embedding`) avec
**ses** constantes `TOP_K` et `TOP_K_FINAL`. Aucune valeur n'est recopiée : un
changement de la production change le score au relevé suivant, sans retoucher ce
dossier. Claude n'est appelé que pour la reformulation, jamais pour rédiger une
réponse. Rien n'est écrit dans Qdrant.

Coût d'un relevé complet : un embedding Jina par question (172 questions courtes) et
deux requêtes Qdrant chacune. Avec `--reformulation`, s'ajoutent un appel Haiku et
trois embeddings par question de 55 caractères ou plus.

## Les trois chiffres

| Chiffre | Ce qu'il dit |
|---|---|
| `rappel_retenues` | Part des questions dont au moins une fiche attendue figure parmi les `TOP_K_FINAL` fiches envoyées à Claude. **C'est le plafond de ce qu'Amiin peut répondre** : une fiche non retenue n'est jamais lue. |
| `rappel_pool` | Même part, mais sur un pool plus profond (30 par défaut). L'écart avec le précédent est exactement ce qu'un reclassement (reranker) peut récupérer sans rien changer à la base. |
| `rang_moyen` | Rang de la première fiche attendue dans ce pool. Il dit de combien un reclassement ferait gagner. |

## Les distances, pour le seuil de pertinence

Depuis le 09/12/2026 le rapport porte aussi un bloc `calibrage_seuil`, affiché en fin de
relevé. Il oppose deux populations de distances cosinus :

- `bonnes` — la distance de la première fiche attendue, question par question. Un seuil
  qui coupe au-dessous de ces chiffres jette une réponse juste : c'est le **plancher**.
- `hors_sujet` — les distances des fiches retenues pour les questions dont *aucune* fiche
  attendue n'était dans le pool. Là, tout ce qui remonte est du bruit par construction,
  sans jugement de notre part : c'est le **plafond**.

Si le p95 des bonnes passe sous le p05 des hors-sujet, un seuil tient entre les deux et le
rapport le propose (`seuil_possible`). Sinon les deux populations se recouvrent, et le
rapport dit qu'un seuil coûterait des réponses justes — ce qui est une réponse, pas un
échec de mesure.

Ce qui n'est **pas** compté comme hors-sujet : une fiche retenue qui ne « convient » pas
pour une question par ailleurs réussie. Les attentes de `questions.json` sont volontairement
permissives (le bon rayon, pas le bon paragraphe), donc une fiche voisine et utile y
figurerait à tort et ferait baisser le plafond pour rien.

## Conditions à ne pas changer entre deux relevés

Sinon deux scores ne se comparent pas : le même jeu de questions, les vecteurs Jina de
production en mode « question », le même `TOP_K_FINAL`, la même profondeur de pool, et
le nombre de fiches en base — que le rapport enregistre à chaque fois.

## Écrire une question

Une question porte les fiches attendues sous forme de conditions sur le payload Qdrant.
Une fiche convient si elle satisfait **au moins une** alternative de `attendu`, chaque
alternative étant un **et** de ses conditions. Comparaisons sans accents ni casse.

```json
{"id": "cnss-01", "lot": "cnss", "q": "Quel est le taux de cotisation CNSS ?",
 "attendu": [{"theme": "cnss_cotisations"}]}
```

Conditions : `theme`, `theme_prefixe`, `source`, `type`, `category`, `loi_contient`,
`titre_contient` (liste, toutes présentes), `texte_contient` (liste, toutes présentes).
`langue` sur la question vaut `fr` par défaut.

**Ces attentes sont volontairement larges.** Attendre `theme: cnss_cotisations` accepte
n'importe laquelle des 18 fiches de ce thème, pas la bonne précisément. Le score dit
donc « la recherche est tombée dans le bon rayon », pas « elle a trouvé le bon
paragraphe ». C'est suffisant pour comparer deux versions de la recherche entre elles,
et insuffisant pour affirmer qu'Amiin répond juste : cela se mesure sur les réponses
elles-mêmes, qui restent à faire.

## Quand une question échoue

Vérifier laquelle des deux causes avant de conclure :

1. **L'attente est mal écrite** — la bonne fiche sortait en tête mais ne satisfaisait
   aucune condition. Cas fréquent : les fiches de l'ancien portail egouv et d'avril 2026
   n'ont pas de `theme`. Cinq attentes ont été élargies pour cette raison le 9 décembre
   2026 (`cnss-04`, `gu-10`, `trans-05`, `code-11`, `code-03`). Corriger l'attente.
2. **La base ou la recherche a un vrai trou** — à inscrire dans le journal de suivi, pas
   à masquer en élargissant l'attente.

## Relevé de référence — 9 décembre 2026 (jeu v3)

9 051 fiches, `TOP_K_FINAL` = 4, pool de 30, recherche hybride active,
reformulation active sans seuil de longueur. Rapport complet dans
`resultats/score_2026-12-09_jeu_v3_reference.json`.

| | Questions | Bonne fiche retenue | Bonne fiche dans le pool | Rang moyen |
|---|---:|---:|---:|---:|
| **Ensemble** | 207 | **98,1 %** | 94,7 % | 1,6 |
| dont lot `references` | 17 | 100 % | 70,6 % | 2,0 |
| dont lot `mal_ecrites` | 18 | 94,4 % | 83,3 % | 2,3 |
| dont somali et arabe | 8 | 100 % | 87,5 % | 4,6 |

Le rappel retenu dépasse le rappel du pool, et c'est voulu : le pool reste
purement sémantique, pour servir de plafond de comparaison stable, alors que
les fiches retenues passent par la recherche par mots exacts et la
reformulation. Une fiche trouvée par sa référence et absente du pool est
exactement l'effet recherché.

### Les trois versions du jeu, et pourquoi elles ne se comparent pas

| Version | Questions | Ce qui a changé | Relevé de référence |
|---|---:|---|---:|
| v1 | 172 | jeu d'origine | 95,3 % |
| v2 | 189 | + lot `references`, 5 attentes trop étroites corrigées | 96,3 % |
| v3 | 207 | + lot `mal_ecrites`, seuil de reformulation à 0 | 98,1 % |

Les relevés v1 et v2 restent dans `resultats/` à titre d'archive. **Un chiffre
d'ensemble ne se compare qu'à l'intérieur d'une même version.** Les
comparaisons qui suivent sont toutes faites à jeu constant.

### Ce que l'A/B de la recherche hybride a établi

Même jeu v2, seul le drapeau `RECHERCHE_HYBRIDE` changeant, sans reformulation
(`score_2026-12-09_jeu_v2_hybride_off.json` et `..._on.json`) :

| | Ensemble (189) | Lot `references` (17) |
|---|---:|---:|
| Sans recherche hybride | 94,2 % | 70,6 % |
| Avec | **97,4 %** | **100 %** |

Aucun lot en baisse. Seules les 15 questions portant une référence voient leurs
fiches changer ; les 174 autres ne bougent pas. Six questions passent de l'échec
à la réussite, aucune l'inverse. Les cinq échecs initiaux du lot `references`
étaient **introuvables même dans un pool de 30** : aucun reclassement n'aurait pu
les récupérer, seule la recherche par mots exacts le pouvait.

Un enseignement de méthode : cherchée sur le titre et le corps à la fois, la
recherche exacte plafonnait à 88,2 % parce qu'elle remontait la fiche qui *cite*
la référence au lieu de celle qui *est* le texte visé — plus proche de la
question par son vecteur. Interroger le titre d'abord, le corps en secours, règle
les deux cas restants. Ce défaut était invisible sans la mesure.

### La reformulation et la règle des 55 caractères

La règle marchait à l'envers, et c'est mesuré. Une question mal écrite est
**courte** ; une question bien écrite est **longue**. Le seuil de 55 caractères
réservait donc la reformulation aux questions qui n'en avaient pas besoin.

Le lot `mal_ecrites` le démontre proprement : 18 questions reprennent
l'attente d'une question du jeu qui réussit, et n'en changent que la
formulation (abréviations, fautes, style télégraphique). Elles font **toutes**
55 caractères ou moins.

| Condition | Bonne fiche retenue |
|---|---:|
| Les 18 originales, bien écrites | 100 % |
| Mal écrites, sans reformulation | 72,2 % |
| Mal écrites, **avec la règle des 55 caractères** | 72,2 % |
| Mal écrites, reformulation sur toutes | **94,4 %** |

Mal écrire coûtait 27,8 points, et la règle n'y changeait **rien** — chiffre
identique au point près, puisqu'elle ne se déclenchait sur aucune de ces
questions.

Le même verrou expliquait l'essentiel du retard des langues, que nous avions
d'abord pris pour un manque de fiches : les 8 questions en somali et en arabe
font 37 à 44 caractères, donc n'étaient jamais reformulées. Seuil à 0, elles
passent de **62,5 % à 100 %**.

Sur les 189 questions du jeu v2, passer de 55 à 0 gagne 5 questions et en perd
une (`ann-07`) ; les six concernées font 37 à 58 caractères. Le seuil est donc
à 0 par défaut depuis le 09/12/2026 (`LONGUEUR_MIN_REFORMULATION`, repli
immédiat à 55 par variable d'environnement).

Attention à un piège de mesure rencontré en route : `code-11` a changé d'avis
d'un relevé à l'autre dans des conditions identiques. Haiku n'est pas tout à
fait déterministe même à température 0 — une question isolée qui bascule n'est
pas un signal.

#### Ce que cela coûte

Mesuré par `tools/mesurer_cout_reformulation.py`, avec la table de tarifs du
projet (`usage.MODEL_PRICES`), donc les chiffres de la facturation réelle et
non une estimation. Par question reformulée : 361 jetons Haiku 5.5 en entrée,
161 en sortie, et 127 jetons Jina pour les trois variantes.

| | |
|---|---:|
| Par question reformulée | 0,000123 $ |
| Pour 1 000 questions | 0,12 $ |
| Pour 10 000 questions | 1,23 $ |
| Part du coût d'une requête, sans cache de prompt | 10,6 % |
| Part du coût d'une requête, avec le cache actif | ≈ 29 % |

La part grimpe avec le cache parce que la réponse devient très bon marché
alors que la reformulation, elle, ne se met pas en cache. En valeur absolue le
surcoût reste négligeable au regard des 22 points gagnés sur les questions mal
écrites et des 37,5 points gagnés sur les langues.

Les salutations ne paient rien : `_is_conversational` court-circuite le RAG
avant la reformulation, et les reprises de conversation restent exclues par
`_FOLLOWUP_PREFIXES`.

Une piste a été écartée faute de preuve suffisante : ne reformuler que les
questions courtes. Sur les questions longues et propres, la reformulation ne
gagne rien et perd `onead-09` — mais une seule question ne justifie pas d'en
exclure tout un pan.

### Les quatre échecs qui restent, au relevé v3

Quatre questions sur 207 n'obtiennent pas de bonne fiche parmi les quatre
retenues. Elles ne se ressemblent pas, et c'est utile :

- `onead-09` « Ai-je le droit de brancher un surpresseur…? » et `ann-07` « Y
  a-t-il des espaces de coworking à Djibouti ? » — la bonne fiche est **au
  premier rang du pool** et la reformulation l'a délogée. Ce sont les deux
  seules questions que le seuil à 0 coûte, et elles sont le prix connu et
  assumé des 5 questions qu'il gagne.
- `onead-07` « Où se trouve l'agence ONEAD de Balbala ? » — la bonne fiche est
  au rang 9. Un problème de classement, pas de contenu : la fiche existe.
- `mal-14` « combien sarl prix delai » (dégradée de `gu-03`) — rien dans les 30
  premières. La seule des 18 questions mal écrites que la reformulation ne
  rattrape pas ; trois mots sans verbe ne portent pas assez de sens.

### Lacunes de contenu, distinctes des échecs de recherche

Onze questions n'ont aucune fiche attendue dans le pool **purement sémantique**
de 30. Il ne faut pas les lire comme onze échecs : sept sont rattrapées dans les
fiches retenues par la recherche par mots exacts ou par la reformulation, ce qui
est précisément leur raison d'être. Restent, comme vraies difficultés de
contenu :

- `code-03` « Quel est l'âge de la majorité civile à Djibouti ? » — ni le Code
  civil ni le Code de la famille ne remontent ; la recherche part sur l'âge de
  la retraite. Rattrapée au relevé v3, mais par chance plus que par structure.
- `mal-14`, ci-dessus.

Les questions en somali et en arabe sont écrites par nous et n'ont pas été
relues par un locuteur natif : leur score mesure un écart réel, mais sa valeur
exacte reste à confirmer. Leur passage de 62,5 % à 100 % est en revanche solide,
puisqu'il ne dépend pas de la qualité de la traduction mais du seul réglage du
seuil de reformulation.
