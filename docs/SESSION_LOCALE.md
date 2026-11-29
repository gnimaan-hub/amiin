# Consignes pour la session de code locale (VS Code)

Contexte : le travail de la session cloud du 26/11/2026 est sur la branche
`ccr-3074fd75-c0o8hp` (PR #12, en brouillon). Tout est décrit dans `JOURNAL.md`
(feuille de route, détail de chaque étape, liste « À faire de mon côté »). Cette
session-ci se fait **sur le PC du propriétaire**, car il faut le téléphone, les
vraies clés API et la clé de signature, qui ne sont pas dans le cloud.

## Règles pour la session
- **Tout en français.** Après chaque étape, ajouter une entrée datée à `JOURNAL.md`,
  dans le même format que les entrées existantes, et cocher les cases de la liste
  « À faire de mon côté ».
- **Ne jamais committer ni afficher de secret** : `.env`, `android/key.properties`,
  `*.jks` et `*.keystore` sont déjà dans `.gitignore`, ce qu'il faut vérifier avant chaque
  commit. Ne jamais recopier une clé dans le chat, un journal ou un commit.
- **Demander avant** : toute exécution qui consomme des crédits API (Claude, Groq, Jina),
  toute action sur la production (Render, base de production), et toute fusion ou tout push
  vers `master`. Les commits et pushes vont sur `ccr-3074fd75-c0o8hp` (PR #12).
- **Base de données** : ne jamais lancer les tests ni la campagne sur la base de production.
  Utiliser une base PostgreSQL locale ou une base de test dédiée.
- Détecter le système (Windows, macOS ou Linux) et adapter les commandes. Les scripts
  `*.sh` demandent bash (Git Bash ou WSL sous Windows).

## Étape 1 — Récupérer le travail et vérifier l'environnement
1. `git fetch origin` puis `git checkout ccr-3074fd75-c0o8hp && git pull`.
2. **Python** (3.12 conseillé) : venv, puis `pip install -r requirements.txt -r requirements-dev.txt`,
   puis `python -m pytest tests`. Sans `TEST_DATABASE_URL`, les tests qui ont besoin de
   PostgreSQL sont ignorés. Avec une base locale de test (rôle superutilisateur), les lancer
   tous : `TEST_DATABASE_URL=postgresql://…/amiin_test python -m pytest tests`. On en attend 87.
3. **Flutter** : `flutter --version`. Le projet a été validé avec **Flutter 3.38.10**
   (Gradle 8.14, SDK Android 36, NDK 28.2.13676358). Une version de Flutter plus récente peut
   exiger Gradle 9.3 ou plus : dans ce cas, **demander** avant de mettre Gradle à jour.
   Ensuite, dans `amiin_app_flutter/` : `flutter pub get`, `flutter analyze` (aucune erreur
   attendue), `flutter test`.
   Attention : `test/gen_splash_logo_test.dart` régénère les icônes dans `assets/`. Si
   `git status` les montre modifiées, les restaurer (`git checkout -- assets/`) sauf demande
   contraire.

## Étape 2 — Clé de signature Android (avec le propriétaire)
1. Confirmer l'identifiant d'application `dj.amiin.app`. **Il ne pourra plus changer après la
   première publication.**
2. Le propriétaire génère lui-même la clé d'upload, et saisit lui-même les mots de passe dans le
   terminal :
   `keytool -genkey -v -keystore <chemin hors du dépôt>/upload-keystore.jks -keyalg RSA -keysize 2048 -validity 10000 -alias upload`
3. Il crée `amiin_app_flutter/android/key.properties` (`storePassword`, `keyPassword`,
   `keyAlias=upload`, `storeFile=<chemin absolu du .jks>`). La session vérifie seulement que
   ce fichier est ignoré par git (`git check-ignore -v`).
4. Rappeler de **sauvegarder le .jks et les mots de passe** hors du PC. Sans eux, impossible de
   publier une mise à jour.

## Étape 3 — Tests de bout en bout du serveur avec les vraies clés
1. Créer un `.env` à la racine (jamais commité) avec les clés copiées depuis Render par le
   propriétaire : `ANTHROPIC_API_KEY`, `JINA_API_KEY`, `QDRANT_URL`, `QDRANT_API_KEY`,
   `GROQ_API_KEY`, `OWM_API_KEY` (optionnelle). Ajouter un `JWT_SECRET_KEY` de test
   (`openssl rand -hex 32`, différent de la production) et un `DATABASE_URL` vers une **base
   locale de test**.
   Le schéma de départ des tables `users` et `refresh_tokens` est `_BASE_SCHEMA` dans
   `tests/test_auth_db.py`. Le serveur ajoute lui-même le reste au démarrage.
2. Lancer un serveur SMTP local pour recevoir les codes de vérification :
   `tests/simulation/smtp_sink.py`, avec un certificat auto-signé comme dans
   `tests/simulation/simulate.sh`. Puis démarrer le **vrai serveur** :
   `SMTP_HOST=127.0.0.1 SMTP_PORT=2525 SMTP_FROM="Amiin <no-reply@amiin-test.dj>" QUOTA_DAILY_USD=0.005 uvicorn amiin_api:app --port 8000`.
   Contrôle : `GET http://127.0.0.1:8000/v1/chat/health`.
3. **Campagne réelle réduite** : **demander l'accord** avant, car elle consomme des crédits.
   Elle coûte au plus environ 0,04 $ (8 comptes × 0,005 $).
   - Utiliser `tests/simulation/run_campaign.py` contre ce serveur : 5 comptes en français
     (`--lang fr`), puis 3 en anglais (`--lang en`), `--quota 0.005`, avec `--db` vers la base
     de test et `--mailbox` vers la boîte du SMTP local.
   - Avant de lancer : ajouter une option pour enregistrer le texte des réponses d'Amiin dans
     `results.json`, afin de pouvoir juger leur qualité. Il n'y a pas de faux Claude ici, donc
     ne pas passer `--fake-log` : rendre l'option facultative.
4. **Rapport à produire pour le propriétaire**, à comparer à la simulation (section « Étape 3b »
   de `JOURNAL.md`) :
   - vérifications réussies ;
   - coût réel moyen par message et par type (table `usage_events`) ;
   - nombre de messages avant blocage ;
   - **part de cache lu** (`cache_read_tokens` doit être > 0 avec Haiku 5.5) ;
   - erreurs éventuelles dans les journaux ;
   - environ 15 exemples de questions et réponses en français et en anglais, pour juger la
     **qualité de Haiku 5.5**.
   Si la qualité ne convient pas : variable `CLAUDE_MODEL=claude-haiku-4-5-20251001` (aucun
   code à changer).
5. Tester aussi une fois le **vrai envoi d'e-mails par Brevo** avec l'adresse du propriétaire
   (`BREVO_API_KEY` et `SMTP_FROM` dans `.env`, sans `SMTP_HOST`). Le code doit arriver, et
   indiquer s'il tombe dans les indésirables.
6. Supprimer ensuite les comptes de test (`run_campaign.py --cleanup`) et la base de test.

## Étape 4 — APK sur le téléphone
1. Désinstaller l'ancienne app (`com.example.amiin_app_flutter`) du téléphone.
2. Pour que le téléphone parle au serveur local de l'étape 3, utiliser `adb reverse tcp:8000 tcp:8000`.
   La configuration réseau de l'app n'autorise le HTTP non chiffré que vers 127.0.0.1. Puis
   compiler : `AMIIN_API_URL=http://127.0.0.1:8000/v1 tool/build_release.sh apk` (dans
   `amiin_app_flutter/`) et `adb install -r build/app/outputs/flutter-apk/app-release.apk`.
3. Dérouler avec le propriétaire la liste de tests de `JOURNAL.md` (section « Build et tests de
   l'app ») :
   - inscription, code, écran « Vérifiez votre e-mail » ;
   - chat, notes, agenda, démarches ;
   - quota épuisé (barre de saisie bloquée) ;
   - jauge dans Réglages › Compte ;
   - changement de compte (A puis B : aucune donnée de A) ;
   - appareils connectés et déconnexion à distance ;
   - réglages branchés (rappels d'agenda, mémoire, animations réduites) ;
   - widget d'accueil ;
   - rappel d'agenda avec son icône.
   **Avant d'installer la nouvelle version sur le téléphone principal, rester connecté au
   compte principal** : les anciennes données locales sont rattachées au compte connecté au
   premier lancement.

## Étape 5 — Mise en production (seulement après validation par le propriétaire)
1. Le propriétaire règle sur Render (amiin-api › Environment) :
   - `ADMIN_EMAILS` ;
   - `BREVO_API_KEY` et `SMTP_FROM` ;
   - `QUOTA_DAILY_USD` (0,005 envisagé) ;
   - éventuellement `QUOTA_KEY_SECRET`.
   **`JWT_SECRET_KEY` ne doit pas changer.**
2. Passer la PR #12 de brouillon à prête, puis le propriétaire décide de la fusion (Render
   redéploie depuis `master`).
3. Après le déploiement :
   - `/v1/chat/health` répond ;
   - les journaux (`/v1/logs`, en-tête `X-Log-Secret`) montrent `claude_cache_read` > 0 ;
   - le compte admin affiche « Administrateur » après vérification de l'adresse.

## Étape 6 — Play Integrity (quand l'app existe dans la Play Console)
Guider le propriétaire, car ce sont des étapes dans le navigateur :
1. Play Console › Intégrité de l'application : associer un projet Google Cloud et activer l'API
   Play Integrity. Noter le **numéro** du projet.
2. Dans ce projet : créer un compte de service et générer une clé JSON.
3. Render : `PLAY_INTEGRITY_SA_JSON` (contenu de la clé) et `INTEGRITY_MODE=report`.
4. Compiler avec `AMIIN_CLOUD_PROJECT_NUMBER=<numéro> tool/build_release.sh appbundle` et
   publier sur une piste de test interne. L'attestation ne fonctionne que pour une app installée
   depuis le Play Store.
5. Après quelques jours de `report` sans refus anormal dans les journaux, passer en
   `INTEGRITY_MODE=enforce`.

## Décisions encore ouvertes (à poser au propriétaire)
- Garder la limite **par IP** sur l'inscription (20 par heure), la connexion et le mot de passe
  oublié, ou l'assouplir (CGNAT à Djibouti) ? Avec Play Integrity en `enforce`, on peut la relever.
- Ensuite : **intégration des paiements**. Le socle est prêt : quota par adresse, coût réel par
  message.
