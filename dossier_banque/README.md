# Dossier partenariat bancaire — Amiin

Dossier commercial pour proposer aux banques un abonnement à Amiin.

| Fichier | Contenu |
|---|---|
| `pdf/Amiin_Affiche_A3.pdf` | Affiche A3 : nuage des connaissances de la banque, smartphone Amiin, questions en 4 langues |
| `pdf/Amiin_Dossier_Partenariat_Bancaire.pdf` | Dossier A4 de 3 pages (présentation, bénéfices, croissance) |
| `pdf/02_one_pager.pdf` | Présentation : qui est Amiin, ce qu'il fait pour la banque, deux opportunités |
| `pdf/03_benefices.pdf` | Ce que la banque y gagne + exemple de rapport mensuel (données fictives) |
| `pdf/04_croissance.pdf` | Chemin parcouru en 2026, objectifs 2027-2029 |

Sources des pages HTML : `01_affiche.html` … `04_croissance.html` (+ `brand.css`, `logo.svg.txt`, logos officiels dans `assets/`).
Regénérer les PDF : `node build.js` puis
`cd pdf && pdfunite 02_one_pager.pdf 03_benefices.pdf 04_croissance.pdf Amiin_Dossier_Partenariat_Bancaire.pdf && cp 01_affiche.pdf Amiin_Affiche_A3.pdf`.
Aperçus web : `node web_build.js` (dossier `web/`).

Chiffres d'Amiin tirés du dépôt (ETAT_BASE_CONNAISSANCES.md, GUIDE_AMIIN.md, rapport de campagne du 29/11/2026).
Contexte bancaire : DG Trésor (bancarisation 32,7 % fin 2023), DataReportal 2025 (population, internet).
Les objectifs 2027-2029 sont des cibles à ajuster, pas des résultats.
