# Dossier partenariat bancaire — Amiin

Dossier commercial pour proposer aux banques un abonnement à Amiin.

| Fichier | Contenu |
|---|---|
| `pdf/Amiin_Dossier_Partenariat_Bancaire.pdf` | Le dossier complet (5 pages) |
| `pdf/01_affiche.pdf` | Affiche A3 : smartphone Amiin, savoirs de la banque, mains d'utilisateurs |
| `pdf/02_one_pager.pdf` | One-pager : constat, solution, deux opportunités pour la banque |
| `pdf/03_benefices.pdf` | Ce que la banque y gagne + exemple de rapport mensuel (données fictives) |
| `pdf/04_croissance.pdf` | Chemin parcouru en 2026, objectifs 2027-2029, modèle économique |
| `pdf/05_offre.pdf` | Formules d'abonnement, pilote de 3 mois, partenaire fondateur, contact |

Sources des pages HTML : `01_affiche.html` … `05_offre.html` (+ `brand.css`, `logo.svg.txt`).
Regénérer les PDF : `node build.js` puis
`cd pdf && pdfunite 01_affiche.pdf 02_one_pager.pdf 03_benefices.pdf 04_croissance.pdf 05_offre.pdf Amiin_Dossier_Partenariat_Bancaire.pdf`.
Aperçus web : `node web_build.js` (dossier `web/`).

Chiffres d'Amiin tirés du dépôt (ETAT_BASE_CONNAISSANCES.md, GUIDE_AMIIN.md, rapport de campagne du 29/11/2026).
Contexte bancaire : DG Trésor (bancarisation 32,7 % fin 2023), DataReportal 2025 (population, internet).
Les objectifs 2027-2029 sont des cibles à ajuster, pas des résultats.
