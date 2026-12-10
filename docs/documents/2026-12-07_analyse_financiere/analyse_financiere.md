# Amiin — Ébauche d'analyse financière

Dec 7, 2026 · @Guuleed

## Le besoin d'accès à l'information à Djibouti

À Djibouti, l'information utile au quotidien existe, mais elle est
dispersée, souvent orale et rarement disponible dans la langue de la
personne qui la cherche.

- **Démarches administratives** : les pièces à fournir, les guichets,
  les coûts et les délais se transmettent surtout de bouche à oreille.
  Il faut souvent plusieurs déplacements pour obtenir la bonne réponse.

- **Langues** : le français et l'arabe sont les langues officielles,
  mais le somali et l'afar sont les langues du quotidien. L'écrit
  administratif est en français, la conversation se fait dans une autre
  langue.

- **Culture orale** : beaucoup de personnes préfèrent parler plutôt
  qu'écrire. La voix est le canal le plus naturel.

- **Sources éparpillées** : sites des ministères incomplets ou datés,
  pages Facebook, annuaires papier, intermédiaires payants.

Le coût de ce manque se paie en temps perdu, en déplacements inutiles et
en dépendance à des intermédiaires.

## Amiin, l'assistant IA expert de Djibouti

Amiin est une application mobile qui répond, à l'écrit comme à la voix,
aux questions sur la vie pratique à Djibouti. Elle répond en français,
en anglais, en arabe et en somali.

- **Expert de Djibouti** : un catalogue de 46 démarches administratives,
  un annuaire enrichi des services et des adresses, la météo locale.

- **Secrétaire IA** : des notes, un agenda avec des rappels, le suivi
  d'une démarche étape par étape, un résumé du matin et un conseil du
  jour.

- **Pensé pour l'oral** : on pose sa question au micro et Amiin peut
  lire sa réponse à voix haute.

- **Accès gratuit encadré** : chaque compte dispose d'un quota quotidien
  gratuit, calculé sur le coût réel des requêtes.

## Cas d'usage par profil

| Profil                                     | Besoin                                  | Ce que fait Amiin                                                                                                                |
|--------------------------------------------|-----------------------------------------|----------------------------------------------------------------------------------------------------------------------------------|
| Mère de famille, somalophone               | Inscrire son enfant à l'école           | Elle demande au micro, en somali, les pièces à fournir. Amiin lit la liste à voix haute et crée un rappel pour le jour du dépôt. |
| Étudiant                                   | Demander une bourse ou un passeport     | Amiin suit la démarche étape par étape et prévient avant chaque échéance.                                                        |
| Commerçant                                 | Créer ou renouveler sa patente          | Amiin indique le guichet, les frais et les délais, puis note le rendez-vous dans l'agenda.                                       |
| Expatrié ou nouvel arrivant                | Titre de séjour, logement, santé        | Il pose ses questions en anglais ou en français et retrouve les adresses utiles dans l'annuaire.                                 |
| Personne âgée ou peu à l'aise avec l'écrit | Comprendre un courrier ou une procédure | Elle parle à Amiin et écoute la réponse, sans rien taper.                                                                        |

## Marché cible

Le marché d'Amiin n'est pas toute la population, puisque tout le monde a
besoin d'information. Ce sont les personnes qui ont un téléphone mobile
et un accès à internet à proximité, soit **environ 600 000 personnes**,
concentrées à Djibouti-ville.

| Niveau                                                  | Effectif            | Source                                                                               |
|---------------------------------------------------------|---------------------|--------------------------------------------------------------------------------------|
| Population totale                                       | ~1,18 million       | approximatif, déduit du taux de pénétration                                          |
| Utilisateurs d'internet (oct. 2025)                     | 772 000, soit ~65 % | [DataReportal, Digital 2026](https://datareportal.com/reports/digital-2026-djibouti) |
| Connexions mobiles cellulaires (fin 2025)               | 616 000             | [DataReportal, Digital 2026](https://datareportal.com/reports/digital-2026-djibouti) |
| Utilisateurs de réseaux sociaux (oct. 2025)             | 234 000             | [DataReportal, Digital 2026](https://datareportal.com/reports/digital-2026-djibouti) |
| **Marché adressable : mobile + internet**               | **~600 000**        | estimation                                                                           |
| Marché de départ : smartphone Android, adultes en ville | ~234 000            | aligné sur les utilisateurs de réseaux sociaux                                       |

Toutes les connexions mobiles n'incluent pas internet : certaines ne
servent qu'à la voix et aux SMS. Les 234 000 comptes sur les réseaux
sociaux donnent le noyau des utilisateurs déjà à l'aise avec une
application. Les chiffres DataReportal ont été relevés dans un résultat
de recherche : la page n'a pas pu être ouverte d'ici et reste à
vérifier.

## Comment marche Amiin

Chaque question suit le même chemin : l'application l'envoie au serveur,
qui appelle les services de traitement puis renvoie la réponse.

<img src="media/image1.png" style="width:6in;height:3.15178in"
alt="architecture actuelle d&#39;Amiin · d&#39;après le dépôt" />

architecture actuelle d'Amiin · d'après le dépôt

1.  **Application** : l'utilisateur écrit ou parle. L'audio est envoyé
    au serveur.

2.  **Serveur** : il vérifie le compte et le quota, transcrit la voix,
    cherche les documents utiles, puis interroge le modèle de langage.

3.  **Services de traitement** : raisonnement, recherche documentaire,
    voix, stockage. Ce sont eux qui coûtent à chaque requête, et ce sont
    eux qui changent d'un scénario à l'autre.

Les notes, l'agenda et les démarches suivies restent sur le téléphone de
l'utilisateur.

## Scénario 1 : externe (services payants à l'usage)

**Dix requêtes, soit le quota journalier d'un utilisateur, coûtent
environ 1 centime de dollar. Au quota plein, un utilisateur coûte au
plus 0,29 \$ par mois ; à l'usage moyen de 4 requêtes par jour, environ
0,12 \$.** Toutes les réponses sont lues à voix haute avec Edge TTS, qui
est gratuit.

Amiin loue chaque brique à un fournisseur et paie à la requête. C'est le
fonctionnement actuel.

| Service                  | Fournisseur                                   | Tarif                                                               |
|--------------------------|-----------------------------------------------|---------------------------------------------------------------------|
| Raisonnement et langage  | Claude Haiku 5.5 (Anthropic)                  | 0,10 \$ par million de tokens envoyés, 0,50 \$ par million produits |
| Recherche documentaire   | Jina (vecteurs) et Qdrant Cloud               | moins de 1 % du coût d'une requête                                  |
| Transcription de la voix | Whisper large v3 (Groq)                       | 0,111 \$ par heure d'audio, 10 s facturées au minimum               |
| Voix de synthèse         | Edge TTS (Microsoft), voix somalies comprises | gratuit, sans garantie de service                                   |
| Hébergement et stockage  | Render (serveur), PostgreSQL, Brevo           | environ 50 à 75 \$ par mois, fixe                                   |

**Avantages**

- Installation simple : quelques clés d'accès, pas de matériel.

- Malléable : la capacité suit la demande, à la hausse comme à la
  baisse, sans rien changer.

- Peu ou pas d'entretien : les fournisseurs gèrent les mises à jour, la
  disponibilité et la sécurité des modèles.

**Inconvénients**

- Coût : il croît avec chaque requête, sans palier.

- Données externalisées : les questions des utilisateurs passent par des
  serveurs étrangers.

- Latence : chaque appel fait un aller-retour vers l'Europe ou les
  États-Unis. Mesuré le 29/11 : 2,5 s en médiane, 6 s pour les 10 % les
  plus lents.

**Prix de dix requêtes, soit le quota journalier d'un utilisateur**

| Poste                     | Hypothèse                                                                                       | Coût pour 10 requêtes     |
|---------------------------|-------------------------------------------------------------------------------------------------|---------------------------|
| Raisonnement et recherche | ~0,07 centime par requête : 0,065 mesuré en français et en anglais, +20 % en somali et en arabe | 0,71 c                    |
| Transcription             | 8 requêtes vocales de 10 s                                                                      | 0,25 c                    |
| Voix de synthèse          | 10 réponses lues avec Edge TTS                                                                  | 0 c                       |
| **Total**                 |                                                                                                 | **~1 centime (0,010 \$)** |

Edge TTS n'est pas un service commercial garanti : Microsoft l'a déjà
bloqué le 06/12. Une voix payante (Azure Neural, environ 15 \$ par
million de caractères) ferait passer dix requêtes à environ 11 centimes.
Les coûts fixes d'hébergement ne sont pas comptés dans ce prix.

## Scénario 2 : local (serveurs loués, services installés chez nous)

**Le local coûte environ 1 200 \$ par mois quel que soit l'usage. À 3,6
millions de requêtes par mois, l'usage moyen prévu au T4, dix requêtes
reviennent à environ 0,3 centime.** Il ne devient moins cher que le
scénario externe qu'au-delà d'environ 1,2 million de requêtes par mois,
soit environ 10 000 utilisateurs actifs à l'usage moyen, ou 4 000 qui
consomment tout leur quota chaque jour.

Amiin loue des serveurs à carte graphique et y installe ses propres
modèles. Seules la recherche par vecteurs (Jina) et la voix de synthèse
(Edge TTS, gratuite) restent externes : leur coût est négligeable ou
nul.

| Serveur                                                             | Rôle                                                                             | Prix mensuel                              |
|---------------------------------------------------------------------|----------------------------------------------------------------------------------|-------------------------------------------|
| [Hetzner GEX130](https://www.hetzner.com/gpu) (RTX 6000 Ada, 48 Go) | Modèle de langage ouvert de 25 à 30 milliards de paramètres (type Gemma ou Qwen) | ~931 \$ (838 €)                           |
| [Hetzner GEX44](https://www.hetzner.com/gpu) (RTX 4000 Ada, 20 Go)  | Transcription (Whisper large v3)                                                 | ~235 \$ (environ 212 € depuis avril 2026) |
| Serveur sans carte graphique                                        | API, PostgreSQL, Qdrant, sauvegardes                                             | ~45 \$                                    |
| **Total**                                                           |                                                                                  | **~1 200 \$ par mois**                    |

Cette configuration vise 300 requêtes par minute, à confirmer par un
test de charge. Au T4, l'usage moyen représente environ 83 requêtes par
minute en moyenne, et le quota plein environ 210 : les heures de pointe
dépasseraient alors cette capacité. Tarifs relevés dans les résultats de
recherche, hors TVA, à vérifier sur le site de Hetzner.

**Avantages**

- Coût de fonctionnement faible : un forfait fixe, presque nul par
  requête quand l'usage grandit.

- Souveraineté des données : les questions ne quittent pas nos serveurs.

- Maîtrise de tout le processus : choix des modèles, de leurs réglages
  et de leurs mises à jour.

**Inconvénients**

- Coût d'installation important : mise en place, choix et réglage des
  modèles, tests de qualité en somali, frais d'ouverture des serveurs.

- Rigidité : la capacité est fixée par les machines. Un pic au-delà
  demande une nouvelle machine, et un creux se paie quand même.

- Suivi constant : surveillance, mises à jour de sécurité, pannes et
  sauvegardes sont à notre charge.

- Qualité : les modèles ouverts sont moins bons en somali que Claude.

**Prix de dix requêtes selon le volume, soit le quota journalier d'un
utilisateur**

| Requêtes par mois | Exemple                                                        | Coût pour 10 requêtes | Scénario externe, pour comparer |
|-------------------|----------------------------------------------------------------|-----------------------|---------------------------------|
| 300 000           | T1, usage moyen                                                | ~4 c                  | ~1 c                            |
| 1 200 000         | seuil : 10 000 actifs à l'usage moyen, ou 4 000 au quota plein | ~1 c                  | ~1 c                            |
| 3 600 000         | T4, usage moyen (30 000 actifs)                                | ~0,3 c                | ~1 c                            |
| 9 000 000         | T4, quota plein (30 000 actifs)                                | ~0,13 c               | ~1 c                            |

## Prévisions d'adoption sur 4 trimestres

**Objectif : 50 000 inscrits et 30 000 utilisateurs actifs par mois fin
2027, soit environ 21 % du marché de départ et 3,6 millions de requêtes
par mois.**

| Trimestre             | Inscrits cumulés | Actifs par mois | Requêtes par mois, usage moyen | Requêtes par mois, quota plein | Part du marché de départ | Leviers                                                                                     |
|-----------------------|------------------|-----------------|--------------------------------|--------------------------------|--------------------------|---------------------------------------------------------------------------------------------|
| T1 2027 (janv.–mars)  | 5 000            | 2 500           | 300 000                        | 750 000                        | 2,1 %                    | Lancement sur le Play Store, réseaux sociaux, bouche-à-oreille                              |
| T2 2027 (avr.–juin)   | 15 000           | 7 000           | 840 000                        | 2 100 000                      | 6,4 %                    | Partenariats avec des écoles et des associations, campagne en somali                        |
| T3 2027 (juil.–sept.) | 30 000           | 13 000          | 1 560 000                      | 3 900 000                      | 12,8 %                   | Version iOS, nouvelles démarches, offre payante                                             |
| T4 2027 (oct.–déc.)   | 50 000           | 30 000          | 3 600 000                      | 9 000 000                      | 21,4 %                   | Partenariat avec un opérateur (données gratuites vers Amiin), offre pour les professionnels |

Hypothèses : la part des inscrits actifs chaque mois va de 43 % à 60 %
selon le trimestre. En moyenne, un actif envoie 4 requêtes par jour,
soit 120 par mois : questions rapides (un sigle, une vérification) et
secrétariat (notes, agenda, rappels, démarches). Le quota plafonne
l'usage à 10 requêtes par jour, soit 300 par mois : c'est le cas le plus
coûteux. Le marché de départ compte environ 234 000 personnes.

<img src="media/image2.png" style="width:6in;height:3.84821in"
alt="calculé à partir des prévisions ci-dessus · externe : 0,096 centime par requête + ~60 $ fixes · local : ~1 200 $ fixes" />

calculé à partir des prévisions ci-dessus · externe : 0,096 centime par
requête + ~60 \$ fixes · local : ~1 200 \$ fixes

À l'usage moyen, l'externe passe d'environ 350 \$ à 3 520 \$ par mois et
dépasse les 1 200 \$ du local au 3e trimestre, vers 10 000 utilisateurs
actifs. Au quota plein, il les dépasse dès le 2e trimestre et atteint
environ 8 700 \$ par mois au T4. Démarrer en externe, puis basculer vers
le local vers 10 000 actifs, au plus tard au T3, limite le risque, à
condition que la qualité en somali tienne.

## Pourquoi un quota gratuit

**Dans le scénario local, le quota gratuit n'est pas du gaspillage : les
serveurs coûtent 1 200 \$ par mois quel que soit l'usage, et chaque
requête supplémentaire fait baisser le coût de toutes les autres.**

- **Atteindre le seuil** : en dessous d'environ 1,2 million de requêtes
  par mois, le local coûte plus cher que l'externe et nous sommes en
  perte. Le quota gratuit amène le volume nécessaire pour franchir ce
  seuil.

- **Faire baisser le coût de chaque requête** : dix requêtes coûtent
  environ 4 centimes à 300 000 requêtes par mois, 1 centime à 1,2
  million et 0,3 centime à 3,6 millions.

- **Utiliser la capacité déjà payée** : les serveurs peuvent traiter
  environ 13 millions de requêtes par mois (300 par minute). Au T4,
  l'usage moyen n'en occupe qu'environ 28 %. Les requêtes gratuites
  remplissent cette capacité sans dégrader les performances.

- **Gagner des utilisateurs** : un accès gratuit lève le premier frein à
  l'essai et nourrit le bouche-à-oreille.

- **Apprendre** : chaque question révèle les besoins réels, les
  démarches manquantes et les faiblesses en somali. Ces connaissances
  améliorent le service.

- **Convertir** : une base large d'utilisateurs habitués à Amiin prépare
  l'offre payante (T3) et l'offre pour les professionnels (T4).

Le plafond de 10 requêtes par jour garde les heures de pointe sous la
capacité des serveurs. Le taux de conversion vers le payant et le prix
des offres restent à chiffrer.

## Hypothèses à confirmer

- [ ] **Répartition des langues** : le calcul suppose environ 50 % de
  francais, 35 % de somali, 10 % d'arabe et 5 % d'anglais.

- [ ] **Coût de Haiku 5.5 en somali** : jamais mesuré. Il est estimé à
  +20 % par rapport au français.

- [ ] **Voix de synthèse** : toutes les réponses sont lues à voix haute
  avec Edge TTS (décidé le 07/12). Prévoir une voix de secours si
  Microsoft le bloque à nouveau.

- [ ] **Durée moyenne d'une question vocale** : 10 s supposées.

- [ ] **Tarifs à vérifier** : Azure Neural TTS, Hetzner, Render, et les
  chiffres de DataReportal.

- [x] **Coût d'installation du local** : il dépend du nombre de jours de
  travail et du tarif journalier retenu.

- [x] **Modèle local** : sa qualité en somali reste à tester avant toute
  bascule.

## Sources

- Mesures internes : campagne réelle du 29/11/2026
  (docs/RAPPORT_CAMPAGNE_2026-11-29.md) et journal du projet
  (JOURNAL.md).

- [DataReportal, Digital 2026 :
  Djibouti](https://datareportal.com/reports/digital-2026-djibouti)

- [Hetzner, serveurs GPU](https://www.hetzner.com/gpu)

- [Azure, tarifs du service
  Speech](https://azure.microsoft.com/pricing/details/speech/)
