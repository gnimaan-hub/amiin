# Archives — scripts hors service

Rien ici ne doit être relancé. Ces 28 scripts ont été sortis de la racine du dépôt le
9 décembre 2026, à la suite de l'audit RAG. Ils sont conservés parce qu'ils documentent
comment une partie de la base a été construite, pas parce qu'ils serviront encore.

La base de production est **Qdrant Cloud**, collection `djibouti_knowledge`. Tout script
qui l'alimente passe aujourd'hui par `kb_schema.normalize_payload()` et par la chaîne
`collect → build → compare → ingest` de son lot.

## `ecriture_base/` — écrivent dans le Qdrant de production

Trois scripts, périmés, qui **suppriment et réécrivent** des fiches de production en
ancien format. Chacun porte en tête un garde-fou qui l'arrête : il faut
`AMIIN_ARCHIVE_AUTORISEE=oui` pour passer outre, ce qui ne doit arriver qu'à dessein.

| Script | Ce qu'il faisait | Remplacé par |
|---|---|---|
| `migrate_to_qdrant.py` | Reconstruisait la collection Qdrant depuis la base ChromaDB locale `./amiin_db`, figée en avril 2026 | Rien : la base ne se reconstruit plus depuis ChromaDB. Pour restaurer, `tools/qdrant_backup.py restore` |
| `maj_gouvernement.py` | Supprimait et réécrivait composition et attributions du gouvernement | `scraper_gouvernement.py` |
| `fix_composition.py` | Redécoupait la composition du gouvernement en une fiche par membre | `scraper_gouvernement.py` |

`migrate_to_qdrant.py` est la cause directe de l'incident du 25 novembre 2026 : la
collection avait disparu, il l'a recréée depuis la copie d'avril, et les enrichissements
du 29 août — réglementation métiers, CNSS refait, Guichet unique, gouvernement 2026 — ont
été perdus. La base est passée de 5 212 à 3 548 fiches, et personne ne l'a vu pendant
cinq jours.

`fix_composition.py` et `maj_gouvernement.py` n'étaient pas suivis par git et ne
figuraient pas dans l'audit. Ils écrivent dans la production au même titre.

## `chromadb_avril/` — écrivent dans l'ancienne base locale

25 scripts d'avril 2026 : collecteurs génériques, indexeurs de codes, scripts de
nettoyage. Ils écrivent dans `./amiin_db` (ChromaDB), obsolète, et produisent des fiches
hors schéma : découpage par fenêtre de mots, titre absent du texte, catégories hors
liste. Ils n'ont pas de garde-fou parce qu'ils ne peuvent abîmer qu'une base déjà
périmée.

Collecte : `crawler_links.py`, `titre.egouv.py`, `scrapper.py`, `scrapper_universel.py`,
`scraper_enrichissement.py`, `scraper_banque_centrale.py`, `scraper_douanes.py`.

Indexation : `indexer_annuaire.py`, `indexer_code_civil.py`, `indexer_code_famille.py`,
`indexer_code_generique.py`, `indexer_code_penal.py`, `indexer_code_procedure_civile.py`,
`indexer_code_route.py`, `indexer_code_travail.py`, `indexer_codes_divers.py`,
`indexer_droit_afrique.py`, `run_all_indexers.py`.

Nettoyage et migration : `nettoyer_base.py`, `nettoyer_et_rescraper_egouv.py`,
`correction_categorie.py`, `corriger_base_amiin.py`, `fix_wiki.py`,
`migrer_base_cosine.py`, `visualiser_chunks.py`.

Si l'un de ces lots devait être refait, c'est un scraper de la famille actuelle qu'il
faut écrire, pas celui-ci qu'il faut relancer.

## Resté à la racine, volontairement

- `amiin_rag.py` — ancien pipeline RAG sur ChromaDB, mais **en lecture seule** et importé
  par `amiin_legal_api.py`, qui le dégrade proprement s'il manque. L'archiver changerait
  le comportement de l'API juridique sans rien sécuriser.
- `indexer_annuaire_qdrant.py`, `indexer_reglementation_metiers.py` — actifs, au schéma.
- `generer_pdf_migration.py` — ne fait que produire un PDF de documentation ; il cite les
  noms des scripts ci-dessus dans son texte, sans les importer.

## Comment c'est arrivé là

Déplacements faits avec `git mv`, l'historique des fichiers est conservé. Les commentaires
d'en-tête de quelques scripts actifs (`scraper_transport.py` par exemple) citent encore un
chemin à la racine : ils désignent les fichiers de ce dossier.
