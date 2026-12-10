# Journal des modifications — Amiin

Suivi chronologique des changements apportés au projet (backend + app Flutter).
Chaque entrée indique **quoi**, **pourquoi**, **les fichiers touchés**, **ce qui
reste à vérifier** et **les actions manuelles** éventuelles.

Ce journal-ci couvre le backend et l'app. La base de connaissances a le sien,
`JOURNAL_AUDIT_RAG.md` : état de la base, mises en sécurité, chantiers de l'audit
RAG et scores de référence avant/après. Il est écrit dans un doc Claude et copié
dans le dépôt par `tools/journal_audit_en_markdown.py`.

Feuille de route en cours (priorités avant l'intégration des paiements) :

1. **APK publiable** — identifiant, signature, R8, sauvegardes, permissions ✅ (code fait, build à valider)
2. **Comptes** — vérification e-mail, compte admin, contrôle `is_active`, limites persistantes ✅
   - 2b. **Données locales propres à chaque compte** — aujourd'hui, en changeant de compte sur
     le même téléphone, on voit les discussions, notes, agenda, démarches et profil du compte
     précédent (stockage Hive commun à tous les comptes). Signalé le 2026-11-26. ✅
3. **Quotas** — coût réel par appel, enveloppe quotidienne, blocage du chat, jauge ✅
4. **Paramètres** — réglages sans effet branchés ou retirés, sessions par appareil ✅
   (« Rappels à l'heure exacte » : reporté à ta demande ; traduction anglaise : projet à part)
5. **Play Integrity + revue de sécurité** ✅ (code fait, mise en service à faire de ton côté), puis paiements

---

## ✅ À faire de mon côté (liste unique, mise à jour à chaque étape)

À faire en une seule fois. Chaque ligne renvoie à l'étape qui l'a ajoutée.

**Build et tests de l'app**
- [x] `flutter clean && flutter pub get && flutter analyze` sur ta version de Flutter (déjà propre avec 3.50.1 ici) (étapes 1-2)
      — 29/11 : `pub get` et `analyze` faits sur 3.44.6, aucune erreur ; `flutter clean` à faire
      juste avant la compilation de l'APK. `clean` fait le 29/11 avant la compilation
- [x] Désinstaller l'ancienne app (`com.example…`) des téléphones de test (étape 1)
- [x] `tool/build_release.sh apk` avec `key.properties` : l'app démarre, un rappel d'agenda
      s'affiche avec son icône, le widget d'accueil s'ajoute et se met à jour (étape 1)
- [ ] Sans `key.properties`, le build release doit échouer avec le message prévu (étape 1)
- [ ] Parcours inscription → écran « Vérifiez votre e-mail » → code reçu → accès à l'app ;
      « Renvoyer le code » ; mauvais code ; « Utiliser une autre adresse » (étape 2)
- [ ] Se connecter avec le compte admin : Réglages › Compte affiche « Administrateur » (étape 2)
- [ ] Mettre à jour l'app sur ton téléphone EN RESTANT CONNECTÉ à ton compte principal : tes
      conversations, notes, agenda et démarches lui seront rattachés. Ensuite, compte A → déconnexion →
      compte B : B ne voit rien de A ; retour sur A : tout est là. Vérifier aussi les rappels
      d'agenda et le widget après le changement de compte (étape 2b)
- [ ] Réglages : couper « Rappels agenda » → un rappel programmé ne sonne plus, le rallumer → il
      revient ; « Mémoire long terme » coupée → Amiin ne cite plus vos actions passées ;
      « Animations réduites » → plus de glissement entre les écrans (étape 4)
- [ ] Appareils connectés : se connecter sur deux appareils (ou téléphone + démo web), vérifier la
      liste dans Réglages › Sécurité, déconnecter l'autre appareil → il revient à l'écran de
      connexion en une minute au plus (étape 4)
- [ ] Quota : envoyer quelques messages (écrits et vocaux) et suivre la jauge dans
      Réglages › Compte ; vérifier qu'une fois la limite atteinte la barre de saisie est
      remplacée par le message « Limite d'utilisation du jour atteinte » et que le micro est
      refusé. Avec le compte admin : « Utilisation illimitée » (étape 3)
- [ ] Notifications (06/12) : sur un compte neuf, l'explication « Ne manquez rien » apparaît
      après le didacticiel (pas au démarrage) ; « Plus tard » → Paramètres › Notifications affiche
      le bandeau « Notifications bloquées » → « Autoriser » (demande système ou réglages du téléphone)
- [ ] Demander à Amiin « RDV chez le dentiste demain à 10 h au cabinet du Dr Ali » : rappel
      30 min avant, texte « Dans 30 min, à 10:00 · Cabinet du Dr Ali » ; le toucher ouvre le
      rendez-vous (app fermée ET app ouverte)
- [ ] Démarche : « Rappel » sur une étape → l'heure s'affiche sur le bouton ; la notification
      ouvre le suivi ; couper « Rappels de démarches » → plus de rappel ; supprimer la démarche →
      plus de rappel
- [ ] Résumé du matin à 7 h (un jour avec un RDV) et conseil du jour vers 17 h ; les couper dans
      Paramètres › Notifications › Chaque jour

**Play Integrity (étape 5)**
- [ ] Play Console › Intégrité de l'application : associer un projet Google Cloud et y activer
      l'API Play Integrity ; noter le **numéro** du projet
- [ ] Dans ce projet Google Cloud : créer un compte de service et générer sa clé JSON
- [ ] Render : `PLAY_INTEGRITY_SA_JSON` = contenu de la clé JSON ; `INTEGRITY_MODE=report`
- [ ] Compiler avec `AMIIN_CLOUD_PROJECT_NUMBER=<numéro> tool/build_release.sh appbundle`
- [ ] Après quelques jours en `report` (journaux « Play Integrity [report] … : ok »), passer
      `INTEGRITY_MODE=enforce`. Attention : un APK installé hors Play Store (comme l'APK de test)
      sera refusé en `enforce`, sauf pour les adresses de `ADMIN_EMAILS`

**Publication**
- [x] Confirmer l'identifiant `dj.amiin.app` avant la première publication (étape 1)
      — confirmé le 29/11
- [x] Générer la clé d'upload, la sauvegarder hors du dépôt, créer `android/key.properties` :
      `keytool -genkey -v -keystore ~/upload-keystore.jks -keyalg RSA -keysize 2048 -validity 10000 -alias upload` (étape 1)
      — fait le 29/11 (`D:\projet\cles_amiin\upload-keystore.jks`)
- [ ] Copier le `.jks` et son mot de passe **hors de ce PC** (clé USB, gestionnaire de mots de
      passe) (session locale, étape 2)
- [ ] Play Console : activer Play App Signing (étape 1)

**Serveur (Render › amiin › Environment)**
- [ ] `ADMIN_EMAILS` = ton adresse e-mail (étape 2). Le rôle admin n'est accordé qu'une fois
      l'adresse vérifiée par le code reçu par e-mail (correctif de la revue de sécurité).
- [ ] Vérifier dans les journaux de production (`/v1/logs`, champ `claude_cache_read`) si le cache
      de prompt fonctionne : la simulation indique que non avec Haiku 4.5 (voir revue du 26/11)
- [ ] **Haiku 5.5 (défaut désormais en français et en anglais) : tester la QUALITÉ des réponses
      avec la vraie clé** (la simulation ne mesure que le coût). Si elle déçoit : variable Render
      `CLAUDE_MODEL=claude-haiku-4-5-20251001`, sans redéploiement de code (étape 3b)
- [ ] Ne jamais changer `JWT_SECRET_KEY` (ou définir `QUOTA_KEY_SECRET` une fois pour toutes) :
      les quotas sont rattachés aux adresses via ce secret (étape 3b)
- [ ] Créer un compte Brevo (gratuit, 300 e-mails/jour), valider l'adresse d'expédition,
      créer une clé API, puis renseigner `BREVO_API_KEY` et `SMTP_FROM` (ex. `Amiin <adresse@validée>`) (étape 2)
- [ ] (Optionnel) `QUOTA_DAILY_USD` : 0.10 par défaut pour les tests, passer à `0.02` plus tard ;
      `QUOTA_ENFORCE=0` pour mesurer sans bloquer personne (étape 3)
- [ ] Vérifier les tarifs voix chez Groq (whisper-large-v3 : 0,111 $/h, 10 s minimum par requête
      retenus) et Jina (0,05 $/M tokens retenu) ; ajustables par variables d'environnement (étape 3)
- [ ] Après le déploiement : la vérification devient active toute seule. Les comptes existants
      (hors admin) devront saisir un code une fois à leur prochaine ouverture de l'app (étape 2)

---

## 2026-11-26 — Étape 1 : rendre l'APK publiable et durcir le build Android

### 1. Identifiant d'application définitif : `dj.amiin.app`
- **Avant** : `com.example.amiin_app_flutter`, préfixe refusé par le Play Store.
- **Après** : `applicationId` et `namespace` = `dj.amiin.app`. Les sources Kotlin ont été
  déplacées de `kotlin/com/example/amiin_app_flutter/` vers `kotlin/dj/amiin/app/`
  (`MainActivity.kt`, `AmiinBriefWidgetProvider.kt`, package mis à jour).
- Même identifiant reporté sur iOS / macOS (`PRODUCT_BUNDLE_IDENTIFIER`) et Linux
  (`APPLICATION_ID`). Les mentions « com.example » ont été remplacées par « Amiin »
  (copyright macOS, Runner.rc Windows).
- ⚠️ **Irréversible après la première publication** sur le Play Store / App Store.
  À confirmer avant le premier upload (en principe on utilise un domaine qu'on
  possède, écrit à l'envers : `amiin.dj` → `dj.amiin.app`).
- ⚠️ Pour Android, c'est une **nouvelle application** : une version déjà installée
  sous l'ancien identifiant reste en place à côté de la nouvelle, et ses données
  locales ne sont pas reprises. Désinstaller l'ancienne sur les téléphones de test.

### 2. Signature release obligatoire
- **Avant** : sans `android/key.properties`, la release était signée
  **silencieusement** avec la clé debug. L'APK obtenu n'était ni publiable ni mettable
  à jour.
- **Après** : un build `*Release*` sans `key.properties` échoue avec un message clair.
  Pour un test local ponctuel, il reste une échappatoire explicite :
  `AMIIN_ALLOW_DEBUG_SIGNING=1`.
- Fichier : `amiin_app_flutter/android/app/build.gradle.kts`.

### 3. R8 : réduction et obfuscation du code natif + règles de conservation
- `isMinifyEnabled = true`, `isShrinkResources = true` et
  `proguard-android-optimize.txt` sont désormais explicites. Le plugin Flutter les
  active déjà par défaut ; l'écrire évite une désactivation silencieuse.
- Nouveau `android/app/proguard-rules.pro` :
  - règles Gson + `com.dexterous.**`, requises par `flutter_local_notifications` (sans
    elles, les rappels d'agenda planifiés peuvent casser en release) ;
  - conservation du widget ;
  - `dontwarn` Play Core.
- Nouveau `android/app/src/main/res/raw/keep.xml` : empêche la suppression de l'icône
  de notification (résolue par son nom à l'exécution) et des ressources du widget.

### 4. Obfuscation du code Dart — script de build
- Nouveau `amiin_app_flutter/tool/build_release.sh` (`appbundle` par défaut ou `apk`) :
  `--obfuscate --split-debug-info=symbols/<version>` et URL de l'API de production.
- `symbols/` est ajouté au `.gitignore`. **Archiver ce dossier pour chaque version
  publiée** : sans lui, les traces de plantage sont illisibles.

### 5. Sauvegardes Android désactivées
- `android:allowBackup="false"`, `android:fullBackupContent="false"` et
  `android:dataExtractionRules="@xml/data_extraction_rules"` (nouveau fichier qui exclut
  tout du cloud et du transfert entre appareils, Android 12+).
- **Pourquoi** : les données locales (Hive) et les jetons sont chiffrés avec une clé du
  Keystore Android, propre à l'appareil. Une fois restaurées sur un autre téléphone,
  elles seraient illisibles (boîtes recréées vides, session corrompue). Cela évite aussi
  que les jetons de session partent dans Google Drive.

### 6. Alarmes exactes : retrait de `USE_EXACT_ALARM`
- **Avant** : `USE_EXACT_ALARM` + `SCHEDULE_EXACT_ALARM`. Google Play réserve
  `USE_EXACT_ALARM` aux applis de réveil ou de calendrier, avec une déclaration
  obligatoire et un risque de refus.
- **Après** : seule `SCHEDULE_EXACT_ALARM` est conservée. Dans
  `lib/services/notification_service.dart`, `_scheduleMode()` vérifie
  `canScheduleExactNotifications()` et passe en `inexactAllowWhileIdle` si
  l'autorisation manque, au lieu de lever une exception et de perdre le rappel.
- **Effet** : sur Android 14+, l'autorisation est refusée par défaut, donc les rappels
  d'agenda peuvent arriver **quelques minutes en retard**. À traiter à l'étape 4
  (paramètres) : un bouton « Rappels à l'heure exacte » qui appelle
  `requestExactAlarmsPermission()`.

→ Vérifications et actions manuelles : voir la liste « À faire de mon côté » en haut.

---

## 2026-11-26 — Étape 2 : comptes (vérification d'e-mail, admin, comptes désactivés, limites)

### 1. Vérification de l'adresse e-mail par code à 6 chiffres
- **Principe** : même mécanique que « mot de passe oublié ». À l'inscription, le serveur envoie
  un code (valable 30 min, 5 essais) ; l'app affiche l'écran **« Vérifiez votre e-mail »**
  (`lib/screens/auth/verify_email_screen.dart`) jusqu'à ce que le code soit saisi.
  « Renvoyer le code » est possible une fois par minute, 5 fois par heure. Un lien
  « Utiliser une autre adresse » déconnecte l'utilisateur.
- **Serveur** (`auth.py`) :
  - `POST /v1/auth/verify-email` (code) et `POST /v1/auth/verify-email/send` ;
  - `/auth/me` renvoie `email_verified` et `role` ;
  - nouvelle table `email_verification_codes` (code stocké en HMAC, séparé des codes de
    réinitialisation : un code de vérification ne peut pas servir à changer le mot de passe).
- **Ce qui est bloqué tant que l'adresse n'est pas vérifiée** : côté serveur, le chat, la
  synthèse et la reconnaissance vocales (`/v1/chat*`, `/v1/tts`, `/v1/stt` → 403). Ce sont les
  fonctions qui coûtent de l'argent. Côté app, l'utilisateur reste sur l'écran de vérification.
- **Activation** (`EMAIL_VERIFICATION`) : par défaut, la vérification est exigée **dès qu'un envoi
  d'e-mails est configuré**. Sans envoi configuré, elle est désactivée, pour que personne ne
  reste bloqué. `EMAIL_VERIFICATION=off` ou `required` force l'un ou l'autre.
- **Comptes existants** : colonne `email_verified` ajoutée à `FALSE`. Ils saisiront un code une
  fois, quand la vérification sera active.
- **Envoi des e-mails** : nouvelle fonction `_send_email`, utilisée aussi par « mot de passe
  oublié ». Elle passe par l'**API HTTP Brevo** si `BREVO_API_KEY` est définie, sinon par SMTP
  comme avant. L'API HTTP fonctionne même si l'hébergeur bloque les ports SMTP.
- **Prototype puis production** :
  - *Prototype (maintenant)* : Brevo gratuit (300 e-mails/jour), expéditeur = une adresse que tu
    valides chez Brevo (Gmail possible). Les e-mails risquent d'arriver dans les indésirables,
    d'où la mention dans l'écran.
  - *Production* : domaine à nous (ex. `amiin.dj`) authentifié chez Brevo (SPF, DKIM, DMARC),
    expéditeur `no-reply@amiin.dj`, e-mail HTML soigné aux couleurs d'Amiin, blocage des
    adresses jetables, suivi des rebonds. Plus tard, éventuellement, un code par SMS (plus
    naturel à Djibouti), le jour où un fournisseur SMS local est choisi.

### 2. Compte administrateur
- Colonne `role` (`user` | `admin`) sur `users`. **`ADMIN_EMAILS`** (variable Render, adresses
  séparées par des virgules) est la source de vérité : au démarrage, ces comptes passent admin,
  et un e-mail retiré de la liste redevient simple utilisateur. Une inscription avec une adresse
  de la liste est admin immédiatement.
- Un admin a une adresse réputée vérifiée (aucun code demandé) et **aucune limite d'usage**
  (plus de plafond par minute sur le chat et la voix ; les quotas de l'étape 3 l'excluront aussi).
- Dans l'app, Réglages › Compte affiche « Type de compte : Administrateur ».
- Aucun mot de passe admin dans le code ni dans les variables : on promeut un compte normal.

### 3. Compte désactivé ou supprimé : accès coupé en 1 minute au lieu de 30
- **Avant** : le jeton d'accès (JWT) suffisait. Un compte désactivé ou supprimé gardait l'accès
  jusqu'à l'expiration du jeton (30 min).
- **Après** : `get_current_user` relit l'état du compte en base (`is_active`, `email_verified`,
  `role`) avec un cache de 60 s par processus. Le renouvellement de session (`/auth/refresh`) est
  aussi refusé pour un compte désactivé.
- Si la base est momentanément injoignable, on garde le dernier état connu, ou on laisse passer
  un jeton valide, plutôt que de couper toute l'application.

### 4. Limites persistantes
- Nouvelle table `auth_rate_events`. Les limites **par compte** sont désormais en base et
  survivent aux redémarrages et aux mises en veille de Render :
  - 10 échecs de connexion par e-mail en 15 min ;
  - 3 demandes « mot de passe oublié » par heure ;
  - envois de codes de vérification (1 par minute, 5 par heure).
- Restent en mémoire, volontairement :
  - les plafonds grossiers **par IP** (beaucoup d'utilisateurs partagent la même IP à Djibouti) ;
  - l'anti-rafale par minute sur le chat et la voix : il protège seulement d'une boucle, et
    une remise à zéro au redéploiement ne pose pas de problème.

  Les vrais plafonds d'usage seront les quotas journaliers en base, à l'étape 3.
- Les événements de plus de 2 jours sont purgés au démarrage.

### 5. App : messages d'erreur du chat
- 403 → « Votre adresse e-mail n'est pas encore vérifiée… » ; 429 → « Patientez un instant… »,
  au lieu du message générique « impossible de joindre le service ».

### Tests
- `tests/test_auth_db.py` (nouveau) : 10 tests contre une vraie base PostgreSQL (inscription →
  code → accès, tentatives limitées, renvoi limité, code de vérification refusé pour un reset,
  admin sans limite, admin retiré de la liste, compte désactivé coupé, échecs de connexion
  conservés après redémarrage, mode `off`, suppression du compte). Ces tests sont ignorés sans
  `TEST_DATABASE_URL`.
- Résultat : **55 tests passent** (PostgreSQL 16 local).
- App : `flutter analyze` (Flutter 3.50.1) ne trouve **aucune erreur**, et rien sur les
  fichiers modifiés aux étapes 1 et 2. Les remarques restantes existaient déjà. Les tests
  Flutter existants passent (18/18). Pas de build Android ici (pas de SDK Android).

### Fichiers
`auth.py`, `amiin_api.py`, `render.yaml`, `tests/test_auth.py`, `tests/test_auth_db.py`,
`lib/services/auth_service.dart`, `lib/navigation/app_router.dart`,
`lib/screens/auth/verify_email_screen.dart` (nouveau), `lib/services/chat_controller.dart`,
`lib/screens/settings/settings_account_screen.dart`.

---

## 2026-11-26 — Étape 2b : données locales propres à chaque compte

### Le problème
Sur le téléphone, toutes les données personnelles étaient enregistrées dans des « boîtes » Hive
communes à tous les comptes : conversations, mémoire d'Amiin, notes, agenda, démarches suivies,
profil et préférences d'Amiin. En changeant de compte, on voyait donc celles du compte précédent.

### La solution
- **Une boîte par compte.** Chaque boîte porte l'identifiant du compte, par exemple
  `notes_box_u_<id>`, et elles sont toutes chiffrées. Hors connexion, l'app pointe vers un
  espace « invité » vide.
- **Rien n'est perdu à la déconnexion.** Les données d'un compte restent sur le téléphone (chiffrées)
  et réapparaissent quand ce compte se reconnecte. Un autre compte ne les voit jamais.
- **Ce qui reste commun à l'appareil** : thème, taille du texte, police, langue de l'interface,
  voix, réglages des notifications, catalogue des démarches et brief d'accueil (météo, prières, taux).
- **Ce qui devient propre au compte** : profil (prénom, nom, année de naissance, profession…),
  comportement d'Amiin (ton, longueur, expertise, mémoire, sujets favoris), langue des réponses,
  devise, affichage des sources, mode vocal par défaut.
- **Au changement de compte** :
  - les rappels programmés (agenda, relances de démarches) de l'ancien compte sont annulés,
    puis ceux du nouveau sont reprogrammés ;
  - le widget d'accueil est mis à jour ;
  - le chat affiche l'historique du nouveau compte.

### Données existantes (première ouverture de cette version)
- Si un compte est **connecté au lancement**, les anciennes données communes lui sont attribuées.
  C'est presque toujours le propriétaire du téléphone.
- Si **personne n'est connecté**, on ne peut pas savoir à qui elles appartiennent : elles sont
  **effacées** plutôt que risquer de les montrer au mauvais compte.
- Conséquence pratique : mettre à jour l'app en restant connecté à son compte principal (voir la liste).

### Bug corrigé au passage
- « Supprimer toutes mes données » (Confidentialité) et l'effacement local lors de la
  suppression du compte **plantaient** dès la première boîte : `Hive.box<dynamic>` refuse une
  boîte ouverte avec un type précis. Les données n'étaient donc pas effacées. L'effacement passe
  maintenant par chaque service et ne touche que le compte actif.

### Technique
- Nouveau `lib/services/user_scope.dart` :
  - `UserScope.activate(userId)` bascule toutes les données ;
  - `ScopedBox` se rouvre sur la boîte du compte actif ;
  - `BoxChanges` est un « listenable » stable qui notifie aussi au changement de compte ;
  - contient aussi la migration et `wipeLocalUserData()`.
- `AuthService` appelle la bascule à chaque changement d'utilisateur : démarrage, connexion,
  inscription, déconnexion, suppression du compte, session expirée. Jamais dans la tâche de fond
  du widget, qui ne touche pas à Hive.
- `SettingsService` : `accountKeys` liste les préférences propres au compte, stockées dans
  `settings_account_<compte>` ; les autres restent dans `settings`.
- `MemoryService`, `NotesService`, `AgendaService`, `DemarchesService` : boîtes par compte.
  `ChatController` recharge l'historique au changement de compte.
- `bootstrap.dart` n'ouvre plus les données personnelles : c'est la bascule de compte qui s'en charge.

### Tests
- `test/user_scope_test.dart` (nouveau, 3 tests) :
  - deux comptes sur le même téléphone ne partagent ni notes, ni messages, ni profil, alors
    que le thème reste commun ;
  - reprise des anciennes données par le compte connecté au lancement, effacement si personne
    n'est connecté ;
  - « Supprimer toutes mes données » n'efface que le compte actif.
- `flutter analyze` : aucune erreur, rien sur les fichiers modifiés. `flutter test` : 22/22.

---

## 2026-11-26 — Étape 3 : quota d'utilisation quotidien (coût réel)

### Décisions (prises avec toi)
- **Unité** : le **coût réel** de chaque appel, en dollars. Une grande question, un long
  historique, une tâche en plusieurs passes ou une réponse en somali (Sonnet, 2× plus cher)
  consomment automatiquement plus. Aucune pondération faite à la main.
- **Enveloppe** : **0,10 $ par jour** pendant les tests (`QUOTA_DAILY_USD`), à descendre à 0,02 $
  ensuite. Remise à zéro **chaque jour à minuit, heure de Djibouti**.
- **Au-delà** : **chat bloqué**. Plus d'envoi ni de dictée jusqu'à minuit.
- **Voix dans la même enveloppe** :
  - la reconnaissance vocale est débitée selon la durée d'audio (tarif Groq, 10 s minimum) ;
  - la synthèse est débitée à 4 $ par million de caractères. Edge TTS est gratuit ; ce tarif est
    volontairement modéré, pour que **l'oral consomme un peu plus que l'écrit** sans le
    pénaliser. Il est réglable (`TTS_USD_PER_MILLION_CHARS`) pour calibrer.

### Serveur
- Nouveau `usage.py` :
  - `UsageMeter` additionne le coût de tous les appels déclenchés par une requête : réponse
    principale, reformulation de la question, embeddings Jina, voix ;
  - tarifs par modèle : Haiku 4.5 1 $/5 $, Sonnet 5 2 $/10 $ par million de tokens. Le cache
    est compté à 0,1× en lecture et 1,25× en écriture. Les tarifs de Haiku 5.5 et Sonnet 5.5
    sont prêts ; un modèle inconnu reçoit le tarif prudent ;
  - table `usage_events` : une ligne par requête (coût en micro-dollars, tokens par catégorie,
    secondes d'audio, caractères lus) ;
  - `ensure_quota` renvoie **402** (en-tête `X-Amiin-Error: quota_exceeded`) une fois
    l'enveloppe épuisée.
- **Réponse arrêtée en cours de route** (bouton stop, réseau coupé) : les tokens ont quand même
  été facturés par Anthropic. Le coût est estimé de façon prudente, sinon arrêter chaque
  réponse permettrait de contourner le quota.
- **Contrôles** :
  - `/v1/chat`, `/v1/chat/stream` et `/v1/stt` sont bloqués dès l'enveloppe épuisée ;
  - `/v1/tts` garde une marge de 25 %, pour pouvoir lire à voix haute la réponse qui vient de
    faire franchir le seuil.
- **Admins** (`ADMIN_EMAILS`) : jamais bloqués, mais leur usage est enregistré.
  `QUOTA_ENFORCE=0` : mesure seule, personne n'est bloqué.
- Nouveau `GET /v1/me/usage` : pourcentage utilisé, épuisé ou non, illimité ou non, heure de
  remise à zéro.
- Reconnaissance vocale : Groq est interrogé en `verbose_json` pour obtenir la durée exacte de
  l'audio.
- `Dockerfile` : copie de `usage.py`.

### App
- Nouveau `UsageService` : suit la jauge, se rafraîchit après chaque réponse, au changement de
  compte et à minuit.
- **Chat** : quand le quota est épuisé, la barre de saisie est remplacée par « Limite
  d'utilisation du jour atteinte. Vous pourrez à nouveau écrire à Amiin à 00:00 ». L'envoi et
  le micro sont refusés, et un 402 du serveur bascule l'app dans cet état.
- **Réglages › Compte** : section « Utilisation aujourd'hui » avec la jauge et l'heure de
  recharge (« Utilisation illimitée » pour un admin).

### Bugs trouvés par les tests et corrigés
- PostgreSQL renvoie la somme du jour en `Decimal` : la jauge plantait (503). Elle est
  maintenant convertie en nombre décimal.

### Tests
- `tests/test_usage.py` (13 tests) :
  - coût avec cache, somali 2× plus cher, plusieurs passes ;
  - préfixes de modèles, voix, estimation d'une réponse interrompue, journée de Djibouti ;
  - streaming complet et streaming interrompu, avec un faux client Anthropic ;
  - avec PostgreSQL : jauge, blocage (402) du chat, du streaming et de la dictée, marge de la
    lecture à voix haute, la veille non comptée, admin et mode mesure jamais bloqués.
- Résultat : **68 tests serveur passent** ; `flutter analyze` ne trouve aucune erreur ;
  `flutter test` : 22/22.

### À calibrer ensuite
- Observer le coût moyen réel d'un message (table `usage_events`) avant de descendre à 0,02 $.
- Évaluer Haiku 5.5 (10 fois moins cher que Haiku 4.5), surtout en somali.
- Côté serveur, plafonner les passes d'outils (aujourd'hui seule l'app limite à 3) : le coût est
  de toute façon compté.

---

## 2026-11-26 — Étape 4 : paramètres et appareils connectés

### Réglages branchés
- **Notifications › Activer les notifications** et **Rappels agenda** : avant, seuls les rappels
  de démarches les respectaient. Désormais, couper l'un ou l'autre annule les rappels d'agenda
  déjà programmés, et le rallumer les reprogramme. Un nouvel événement ne programme rien si
  c'est coupé (`AgendaService.cancelAllReminders` / `rescheduleAllReminders`).
- **Comportement d'Amiin › Mémoire long terme** : coupée, Amiin n'enregistre plus vos actions
  (notes, agenda, démarches) et ne reçoit plus celles déjà mémorisées.
- **Suggestions automatiques** : coupées, Amiin ne propose plus d'enregistrer une réponse en note.
- **Texte & accessibilité › Animations** : deux choix (Complètes / Réduites). « Réduites » active
  `disableAnimations` pour toute l'app : écrans sans glissement, et les animations qui
  respectent ce réglage s'arrêtent. Le réglage d'accessibilité du téléphone est aussi respecté.
  L'ancien choix « Désactivées » vaut « Réduites ».

### Réglages retirés (aucune fonctionnalité derrière)
- Notifications : Conseil du jour, Relance d'actions, Résumé hebdomadaire, Ne pas déranger.
- Comportement d'Amiin : Résumé quotidien.
- Langue & région : formats de date et d'heure (l'app est en 24 h, JJ/MM).
- **Langue de l'interface** : l'anglais est affiché « Bientôt » et l'app reste en français.
  Traduire toute l'interface est un chantier à part entière (fichiers de traduction, environ
  20 000 lignes d'écrans à reprendre). La **langue des réponses d'Amiin**, elle, fonctionne
  déjà (français, anglais, arabe, somali).

### Appareils connectés (sessions par appareil)
- **Serveur** (`auth.py`) :
  - chaque connexion ouvre une **session** (`family_id`) qui garde son identité à chaque
    renouvellement du jeton ;
  - nouvelles colonnes sur `refresh_tokens` : `family_id`, `device_label`, `created_at`,
    `family_started_at`, `revoked_reason`. Les jetons existants deviennent chacun une session ;
  - le JWT porte l'identifiant de session (`sid`) ;
  - `GET /v1/auth/sessions` liste les sessions ouvertes (appareil, connexion, dernière activité,
    « cet appareil ») ;
  - `DELETE /v1/auth/sessions/{id}` ferme la session d'un autre appareil. Il perd l'accès en
    **une minute au plus**, car `get_current_user` vérifie que la session est encore ouverte
    (cache de 60 s).
- **Faille corrigée au passage** : un jeton rejoué dans la minute qui suit une **déconnexion**
  bénéficiait du délai de grâce prévu pour les renouvellements, ce qui rouvrait la session. Le
  délai de grâce est maintenant réservé aux jetons simplement renouvelés (`revoked_reason`).
- **Changement de mot de passe** : les autres appareils sont déconnectés et celui-ci reste connecté.
- **App** :
  - l'app envoie le type d'appareil (« Android », « iPhone ou iPad », « Navigateur web »…) dans
    l'en-tête `X-Amiin-Device` ;
  - Réglages › Sécurité affiche la liste des appareils ; toucher un autre appareil le déconnecte
    après confirmation.

### Tests
- 4 nouveaux tests PostgreSQL : sessions par appareil (liste, appareil courant, renouvellement
  dans la même session, déconnexion à distance), impossibilité de fermer la session d'un autre
  compte, pas de délai de grâce après déconnexion, changement de mot de passe.
- **72 tests serveur passent**. `flutter analyze` ne trouve aucune erreur ; `flutter test` : 22/22.

---

## 2026-11-26 — Revue de sécurité et campagne de test « 20 comptes »

### Revue de sécurité (toutes les modifications de la branche)
- Rien n'atteint le seuil de confiance d'une vulnérabilité exploitable :
  - requêtes SQL toutes paramétrées ;
  - sessions et quota limités à l'utilisateur connecté ;
  - JWT HS256 imposé avec `exp` et `sub` obligatoires ;
  - codes de vérification tirés au hasard cryptographique, hachés en HMAC, séparés par usage,
    expirant au bout de 30 minutes, limités à 5 essais ;
  - pas d'énumération des comptes par « mot de passe oublié ».
- **Corrigé quand même** (faiblesse moyenne) : s'inscrire **en premier** avec une adresse de
  `ADMIN_EMAILS` donnait le rôle admin sans prouver qu'on possède la boîte mail. Le rôle n'est
  désormais accordé qu'à la vérification de l'adresse (ou au démarrage, pour une adresse déjà
  vérifiée). Tests : `test_admin_verifie_et_sans_limite`, `test_admin_non_verifie_jamais_promu`.

### Campagne de test (simulation, sans clé)
- **Outil** : `tests/simulation/` (README inclus). Il fait tourner le **vrai serveur** avec
  PostgreSQL et un SMTP local en STARTTLS. Seul Claude est remplacé par un faux serveur qui compte
  les tokens d'après la taille réelle des requêtes. Qdrant et Jina sont remplacés par une recherche
  vide. Les clés réelles n'ont pas été fournies : environnement dédié refusé, clé sur
  l'environnement par défaut refusée.
- **Paramètres** : 20 comptes joués l'un après l'autre, quota de **0,02 $ (2 centimes) par jour**,
  français uniquement, sans voix.
- **Résultat** : **364 vérifications sur 364 réussies**, aucune erreur côté serveur, 22 s au total.
  - Inscription, e-mail reçu (0,36 s en moyenne, en STARTTLS, code dans l'objet), chat refusé
    avant vérification, mauvais code refusé, vérification : 20/20.
  - 80 messages servis, 14 notes créées, 10 démarches suivies, 26 tâches en deux passes.
  - Blocage par le quota : 20/20. Le chat (normal et streaming) et la dictée renvoient 402, et la
    jauge affiche 100 %.
  - L'usage enregistré par Amiin (0,46237 $) correspond à la consommation vue par le faux Claude
    (0,46225 $) : écart de 0,03 %.
  - Suppression des 20 comptes : il ne reste aucun compte, aucune session, aucun code. La base de
    simulation a ensuite été supprimée.
- **Consommation mesurée (Haiku 4.5)** :

  | Type de message | Coût moyen |
  |---|---|
  | salutation | 0,40 centime |
  | question | 0,44 |
  | note | 0,47 |
  | démarche | 0,46 |
  | lecture des notes (2 passes) | 0,84 |
  | détail d'une démarche (2 passes) | 0,90 |
  | **moyenne** | **0,58** |

  → **3 à 5 messages par jour** avec 2 centimes. Le dépassement moyen du quota est de 0,31 centime
  (0,70 au maximum), c'est-à-dire la dernière réponse.
- **94 % du coût vient du texte envoyé à Claude** : environ 3 900 tokens par appel (consignes, catalogue
  des démarches, outils, historique). Les réponses ne pèsent que ~53 tokens.
  **Le cache de prompt ne se déclenche jamais** : le préfixe commun fait environ 3 000 tokens,
  alors que Haiku 4.5 ne met rien en cache en dessous de 4 096. À confirmer en production.

### Corrigé grâce à la campagne
- **Tâche coupée en deux par le quota** : quand le seuil était franchi entre les deux passes d'une
  tâche (« Quelles sont mes notes ? »), la seconde passe était refusée et l'utilisateur restait sur
  « Je regarde vos notes. ». La passe de suivi (résultats d'outils) a maintenant une marge de 50 %
  (`_ensure_chat_quota` dans amiin_api.py). Le contrôle du quota du chat se fait désormais dans
  l'endpoint, une fois le corps de la requête lu.

### Constats laissés en l'état (décision à prendre)
- **Suppression de compte : 10 par heure et par IP.** Pendant la campagne, 10 suppressions sur 20
  ont été refusées (429) parce que tout venait de la même IP. À Djibouti, beaucoup d'abonnés
  mobiles partagent une IP (CGNAT). La limite pourrait passer à une limite par compte.
- **`usage_events` est conservé après la suppression d'un compte** (106 lignes). Elles ne
  contiennent que l'identifiant du compte supprimé et des compteurs, aucun contenu. Il faut choisir
  entre les garder pour la facturation et les effacer avec le compte.

### Pistes d'économie (par ordre d'impact)
1. **Haiku 5.5** (0,10 $ / 0,50 $ par million de tokens, cache possible dès 512 tokens) : un message
   coûterait environ **0,04 centime** au lieu de 0,42, soit à peu près 50 messages pour 2 centimes.
   Qualité à évaluer, surtout en somali.
2. Alléger ce qui est envoyé à chaque message, en particulier le catalogue complet des 46 démarches
   injecté à chaque appel.
3. Si on reste sur Haiku 4.5, viser un préfixe de plus de 4 096 tokens pour que le cache s'active,
   ou retirer les `cache_control` inutiles.

---

## 2026-11-26 — Étape 3b : décisions de suite de campagne (limites, quota, Haiku 5.5, cache)

### Décisions et mise en œuvre
1. **Limites par compte, plus de limite par message.**
   - Supprimer le compte et changer le mot de passe : 10 fois par heure **par compte** (et non plus
     par IP), compté en base même en cas d'échec (`_account_hit`).
   - Chat, voix et dictée : **plus de plafond par minute**. C'est le quota (coût réel) qui limite.
     Il reste un garde-fou : **2 requêtes en cours au maximum par compte** (`_inflight_*`).
     Sans lui, 50 requêtes lancées en même temps passeraient toutes le contrôle du quota avant
     d'être débitées. Les admins ne sont pas concernés.
   - Restent par IP, faute de compte à ce stade : inscription (20/h), connexion (30/min),
     mot de passe oublié (10/h), code de réinitialisation (20/h), renouvellement de session (60/min).
2. **Le quota survit à la suppression du compte.**
   - Les lignes `usage_events` sont conservées.
   - Le quota est rattaché à l'**adresse e-mail normalisée et hachée** (HMAC, colonne
     `quota_key`), et non plus au compte : on retire `+étiquette`, et les points pour Gmail.
   - Supprimer puis recréer un compte avec la même adresse, ou une variante, ne remet donc pas
     le compteur à zéro. Les lignes existantes ont été rattachées au démarrage.
   - Secret : `QUOTA_KEY_SECRET` (par défaut `JWT_SECRET_KEY`), **à ne jamais changer**.
3. **Haiku 5.5 pour le français et l'anglais** (`CLAUDE_MODEL`, par défaut `claude-haiku-5-5`).
   La reformulation suit le même modèle (`CLAUDE_EXPAND_MODEL`). Somali : Sonnet 5 inchangé.
   Arabe : Haiku 4.5 tant que Haiku 5.5 n'y est pas évalué (`CLAUDE_MODEL_AR`). Adaptations
   imposées par Haiku 5.5 (documentation de migration Anthropic) :
   - `temperature` est refusée (400) : retirée pour ce modèle, y compris dans la reformulation ;
   - réflexion coupée (`thinking: disabled`) et effort bas, ce qui convient à une conversation.
     Cela évite aussi de devoir renvoyer les blocs de réflexion à la 2e passe d'outils ;
   - le texte de la reformulation est lu par type de bloc, et non plus comme premier bloc ;
   - refus de sécurité (`stop_reason: refusal`, sans modèle de repli côté serveur) : la réponse
     affichée est « Désolé, je ne peux pas répondre à cette demande… » (ou en anglais).
4. **Catalogue des démarches en cache.** Il **était déjà marqué** pour le cache (premier bloc
   système, avec les consignes), mais Haiku 4.5 ne met rien en cache sous 4 096 tokens.
   Haiku 5.5 met en cache dès 512 tokens. **86 % du texte envoyé est désormais lu depuis le cache**
   (10 fois moins cher). Le cache est commun à tous les utilisateurs, car le préfixe est identique.

### Campagnes comparatives (simulation, 20 comptes chacune, quota 0,02 $/jour)
Faux Claude rendu plus fidèle : tokeniseur de Haiku 5.5 (+30 % de tokens), cache dès 512 tokens,
**rejet (400) des paramètres interdits par Haiku 5.5**. Aucun rejet n'a eu lieu, ce qui valide
l'adaptation de la requête. Contrôle ajouté : supprimer puis recréer 3 comptes avec la même adresse
doit les laisser bloqués.

| | A : Haiku 4.5, français | B : Haiku 5.5, français | C : Haiku 5.5, anglais |
|---|---|---|---|
| Vérifications | 364/364 | 364/364 | 364/364 |
| Messages servis par compte (2 centimes) | **4** (3 à 5) | **84** (82 à 85) | **86** (84 à 87) |
| Coût moyen d'un message | 0,578 centime | **0,024 centime** | **0,023 centime** |
| Question simple / tâche en 2 passes | 0,44 / 0,84–0,90 c | 0,018 / 0,035–0,038 c | 0,017 / 0,034–0,038 c |
| Texte envoyé par appel | ~3 900 tokens, 0 % en cache | ~5 450 tokens, **86 % en cache** | ~5 575 tokens, 87 % en cache |
| Recréation de compte bloquée | 3/3 | 3/3 | 3/3 |
| Comptes supprimés, données restantes | 20/20, aucune | 20/20, aucune | 20/20, aucune |
| Erreurs serveur | 0 | 0 | 0 |

- **Environ 24 fois moins cher par message, donc environ 21 fois plus de messages par jour pour le même budget.**
- Les 20 suppressions passent maintenant d'un coup (limite par compte).
- L'écart entre le coût enregistré et le faux Claude (0,6 % en B et C) correspond aux
  embeddings Jina, que seul Amiin compte.
- **Limite de la simulation** : les réponses sont fictives. La **qualité** de Haiku 5.5 en
  français et en anglais reste à vérifier avec la vraie clé.

### Tests
- 5 nouveaux tests :
  - normalisation et hachage des adresses ;
  - suppression puis recréation (même adresse et variante `+bis`) toujours bloquée ;
  - requêtes simultanées par compte ;
  - paramètres de Haiku 5.5 ;
  - lecture de la reformulation par type de bloc.
- **78 tests serveur passent** ; `flutter analyze` ne trouve aucune erreur.
- App : le message 429 dit maintenant « Une réponse est déjà en préparation ».

---

## 2026-11-26 — Compilation de l'APK, pull request, Play Integrity

### APK compilé et vérifié (validation de l'étape 1)
- **Outils** : SDK Android (plateforme 36, build-tools 36.0.0, NDK 28.2) installé ici, et
  **Flutter 3.38.10**, la version compatible avec le projet (Gradle 8.14). Flutter 3.50 exige
  Gradle 9.3 : on ne met pas le projet à niveau pour l'outil.
- **Compilation release réussie** avec `tool/build_release.sh apk` et une clé de test jetable
  (pas la clé d'upload). Résultat : APK de 62 Mo.
- **Vérifié dans l'APK** :
  - paquet `dj.amiin.app` (version 1.1.0, code 2), SDK cible 36 ;
  - `allowBackup=false`, `fullBackupContent=false`, `dataExtractionRules` présent ;
  - `USE_EXACT_ALARM` absent ;
  - signature valide ;
  - R8 actif (`mapping.txt` produit), avec `MainActivity`, `AmiinBriefWidgetProvider` et les
    modèles de `flutter_local_notifications` conservés ;
  - symboles Dart séparés dans `symbols/1.1.0+2/` ;
  - **sans `key.properties`, la compilation s'arrête avec le message prévu**.
- Le téléchargement depuis Maven Central échoue parfois (429 « trop de requêtes ») : il suffit de
  relancer.
- Il reste les tests de l'APK sur un téléphone (au retour).

### Pull request
- **#12** (brouillon) : branche `ccr-3074fd75-c0o8hp` vers `master`. À ne pas fusionner avant les tests
  de bout en bout avec les vraies clés et les tests sur téléphone.

### Play Integrity (étape 5)
- **But** : n'accepter les inscriptions et les connexions que depuis la **vraie app**, installée
  depuis le Play Store, sur un appareil Android intègre. Cela bloque les scripts et les apps
  modifiées qui créeraient des comptes en masse pour consommer le quota gratuit.
- **App** :
  - `MainActivity.kt` : canal `dj.amiin.app/integrity`, API Play Integrity « Standard »,
    bibliothèque `com.google.android.play:integrity:1.6.0`. Le fournisseur est préparé une fois,
    puis préparé à nouveau s'il expire ;
  - `lib/services/integrity_service.dart` : jeton lié à l'action et à l'adresse (empreinte
    SHA-256 de `action:adresse`), envoyé dans `X-Amiin-Integrity` à l'inscription et à la
    connexion ;
  - hors Android, sans numéro de projet (`AMIIN_CLOUD_PROJECT_NUMBER`) ou en cas d'échec,
    aucun jeton n'est envoyé.
- **Serveur** (`integrity.py`) :
  - le jeton est déchiffré par l'API Google (compte de service, `google-auth`) ;
  - vérifications : paquet, empreinte, jeton de moins de 5 minutes, app reconnue par Play
    (`PLAY_RECOGNIZED`), appareil intègre (`MEETS_DEVICE_INTEGRITY`).
- **Modes** (`INTEGRITY_MODE`) :
  - `off` (défaut) ;
  - `report` : vérifie et journalise sans bloquer ;
  - `enforce` : refuse l'inscription ou la connexion (403, en-tête `X-Amiin-Error: integrity_required`).
- **Exceptions** : les adresses `ADMIN_EMAILS` ne sont jamais bloquées. Si Google est
  injoignable, on laisse passer : une panne de notre côté ne doit pas bloquer les utilisateurs.
- **Vérification seulement à l'inscription et à la connexion**, pas à chaque message : le quota
  gratuit de Google (environ 10 000 vérifications par jour) suffit. Le résultat est enregistré
  sur la session (`refresh_tokens.integrity`) et `GET /v1/auth/sessions` indique `verified`.

### Tests
- `tests/test_integrity.py` (12 tests) :
  - empreinte identique à celle de l'app ;
  - verdict valide ;
  - paquet, app ou appareil refusés ;
  - jeton d'une autre adresse ou d'une autre action ;
  - jeton périmé ;
  - modes off, report et enforce, exception admin, panne de Google ;
  - inscription et connexion en `enforce` contre PostgreSQL.
- **87 tests serveur passent.**
- `flutter analyze` (Flutter 3.38.10) : aucun problème sur le code modifié. Un « getter
  récursif » de `user_scope.dart` a été réécrit en boucle. `flutter test` : 22/22.

---

## 2026-11-29 — Passage à la session locale (VS Code)

- **Corrigé** : en local, avec un simple fichier `.env`, le serveur refusait de démarrer
  (« JWT_SECRET_KEY manquante »). `auth.py`, importé avant le `load_dotenv()` d'`amiin_api.py`,
  lisait ses variables trop tôt. Ce défaut existait avant cette branche, sans effet sur Render.
  `auth.py` charge maintenant lui-même le `.env`. 87 tests passent.
- **Nouveau** : `docs/SESSION_LOCALE.md`, les consignes pour la session de code locale.
  Elles couvrent : récupération et vérification de l'environnement, clé de signature, tests de
  bout en bout avec les vraies clés (campagne réduite et qualité de Haiku 5.5), APK sur le
  téléphone via `adb reverse`, mise en production, Play Integrity et décisions ouvertes.

---

## 2026-11-29 — Session locale, étape 1 : récupération et vérification de l'environnement (Windows 10)

### Récupération
- Branche `ccr-3074fd75-c0o8hp` récupérée (dernier commit `cecbc84`). Le premier `git fetch` a été
  coupé par le réseau ; il est passé en ne demandant que la branche, en HTTP/1.1.
- Fichiers locaux non committés (`annuaire_enrichi.json` modifié, scripts et notes non suivis) :
  intacts. Ils ne doivent pas entrer dans les commits de la PR.

### Python et tests serveur
- Le Python 3.12 déclaré sur `C:` n'existe plus. Utilisé : Python 3.12.8
  (`D:\Program Files\Python\Python312`), nouvel environnement `D:\projet\venv_amiin312`, hors du
  dépôt. `amiin_env` (Python 3.10) n'a pas été touché.
- **Incident corrigé** : les fichiers `pip.ini` du PC imposent `target = D:/pip/packages`. La
  première installation est donc allée dans ce dossier partagé. Les 32 entrées ajoutées ont été
  déplacées dans `D:\Temp\amiin_pip_annulation_2026-11-29` (supprimable) ; aucun fichier plus
  ancien n'avait été réécrit. Pour installer dans un environnement virtuel, définir
  `PIP_CONFIG_FILE=nul`. Les `pip.ini` ne sont pas modifiés.
- `pip check` : aucune dépendance cassée.
- `pytest` sans base : 66 réussis, 21 ignorés.
- `pytest` avec base : **87/87 réussis**. Base jetable créée avec les binaires PostgreSQL 12.4
  fournis avec Odoo (dossier `D:\Temp\amiin_pg_test`, port 55432, rôle `amiin_test`, écoute locale
  seulement), arrêtée après les tests. Le serveur et les données d'Odoo ne sont pas touchés.
  PostgreSQL 12 demande `CREATE EXTENSION pgcrypto` (pour `gen_random_uuid()`), intégré à partir
  de la version 13.
- Tests lancés avec de fausses clés et le réseau externe bloqué : aucun crédit consommé.

### Flutter
- Version installée : **Flutter 3.44.6** (Dart 3.12.2), et non 3.38.10. Ses seuils de version
  acceptent Gradle 8.14, AGP 8.11.1 et Kotlin 2.2.20 du projet : pas de mise à jour de Gradle
  prévue. La compilation de l'APK reste à vérifier (étape 4).
- `flutter pub get` : réussi, aucun fichier suivi modifié.
- `flutter analyze` : **aucune erreur** ; 3 avertissements (API « expérimentale » dans
  `cloud_tts_service.dart`) et 7 remarques de style. La commande sort donc avec le code 1.
- `flutter test` : **22/22**. Les icônes de `assets/` ne sont pas modifiées.
- SDK Android 36, build-tools 36.0.0, NDK 28.2.13676358 et `adb` présents sur `D:`.

### À noter pour la suite
- `.env` présent à la racine (ignoré par git) avec les clés Anthropic, Jina, Qdrant, Groq et OWM.
  Il n'a pas `JWT_SECRET_KEY`, `DATABASE_URL` ni `BREVO_API_KEY` (étape 3).
- `android/key.properties` absent (étape 2).
- `*.jks` et `*.keystore` ne sont ignorés que sous `amiin_app_flutter/android/`, pas à la racine
  du dépôt. La clé doit de toute façon rester hors du dépôt.
- `C:` n'a que 2,8 Go libres.

---

## 2026-11-29 — Session locale, étape 2 : clé de signature Android

- Identifiant d'application `dj.amiin.app` **confirmé** par le propriétaire.
- Clé d'upload générée par le propriétaire (alias `upload`), hors du dépôt :
  `D:\projet\cles_amiin\upload-keystore.jks`.
- `amiin_app_flutter/android/key.properties` créé par le propriétaire. Vérifié : ignoré par git
  (`android/.gitignore`), non suivi, sans BOM, les quatre propriétés présentes. Les mots de passe
  n'ont pas été affichés.
- **Pas encore vérifié** : que le mot de passe ouvre bien la clé. Ce sera le cas à la première
  compilation signée (étape 4).
- **À faire** : sauvegarder le `.jks` et le mot de passe hors du PC (voir la liste en haut).

---

## 2026-11-29 — Session locale, étape 3 (préparation) : campagne réelle prête à lancer

- `tests/simulation/run_campaign.py` : `--fake-log` devient facultatif ; nouvelle option
  `--save-replies`, qui enregistre dans `results.json` chaque question, les réponses d'Amiin et
  les appels d'outils. `README.md` de la simulation complété.
- Essai gratuit sous Windows (faux Claude, réseau externe bloqué, base jetable `amiin_sim`,
  quota 0,005 $) : 3 comptes, tous les contrôles réussis, 22 à 24 messages par compte avant
  blocage, 2/2 comptes recréés toujours bloqués, aucune erreur serveur.
- `aiosmtpd` installé dans `D:\projet\venv_amiin312` (serveur d'e-mails local).
- Qdrant : le serveur ne fait que lire (`search`, `scroll`, `get_collection`).
- **Aucun crédit consommé.** La campagne réelle et le démarrage du serveur avec les vraies clés
  attendent l'accord du propriétaire. L'envoi réel par Brevo attend `BREVO_API_KEY` et
  `SMTP_FROM` dans `.env`.

---

## 2026-11-29 — Session locale, étape 3 : campagne réelle réduite (Haiku 5.5)

Accord du propriétaire. Rapport complet : `docs/RAPPORT_CAMPAGNE_2026-11-29.md`.

- Santé du serveur : `ok`, 3 548 documents dans Qdrant, modèle `claude-haiku-5-5`.
- 8 comptes (5 fr, 3 en), quota 0,005 $ : **144 vérifications sur 145**, aucune erreur serveur.
  Seul échec : une démarche non suivie (événement d'agenda créé à la place).
- Coût : **0,0421 $** (tarif codé dans `usage.py`) ; 0,068 centime par message en français, 0,063 en
  anglais, soit environ 8 messages pour 0,005 $. La simulation prévoyait 0,024 centime.
- Cache lu : 67 % du texte envoyé, sur 81 requêtes sur 82.
- **Défaut à corriger** : l'historique envoyé au serveur ne contient pas les actions exécutées ;
  Amiin les nie ensuite ou les refait (6 comptes sur 8, en partie amplifié par le script de test).
- **Constat de sécurité** : en cas d'échec d'envoi, le code de vérification apparaît dans le
  journal (objet de l'e-mail).
- Comptes de test supprimés. Les bases jetables (`amiin_e2e`, `amiin_sim`, `amiin_brevo`) restent à
  effacer à la fin de l'étape ; PostgreSQL est arrêté.

### Envoi par Brevo : à refaire
- Essai vers l'adresse du propriétaire : Brevo répond 400 « valid sender email required ».
- Cause : `SMTP_FROM` contient une clé SMTP Brevo au lieu de `Amiin <adresse validée>`.
  `BREVO_API_KEY` est bien une clé API v3.
- **Second essai à 11:52, après correction de `SMTP_FROM` : accepté par Brevo (201).** Réception à
  confirmer par le propriétaire. Sortie ajoutée au rapport.

### Analyse du coût et du cache (à la demande du propriétaire, sans dépense)
- Écart avec la simulation : surtout les documents de Qdrant (environ 70 % de l'écart), absents
  de la simulation ; le cache de la partie fixe fonctionne (81 requêtes sur 82).
- Pistes : pas de recherche ni de reformulation pour les commandes ; durée de cache d'une heure
  selon le trafic réel. Détail dans le rapport. **Aucune modification du serveur pour l'instant.**

---

## 2026-11-29 — Session locale, étape 3 (suite) : e-mail reçu, décisions et correction des deux défauts

### Brevo
- **E-mail de vérification bien reçu** (confirmé par le propriétaire). Envoi réel validé.

### Décisions du propriétaire
- Trafic réel difficile à prévoir pendant les tests : **cache de 5 minutes, recherche de documents
  et reformulation laissés en l'état**. À réexaminer avec des données d'usage (rapport).

### Corrigé : Amiin oubliait ou refaisait les actions
- **App** (`chat_controller.dart`) : l'historique joint les actions exécutées (pas celles en échec,
  en attente ou refusées) ; la passe de suivi renvoie aussi les actions, cumulées sur les passes ;
  une action identique n'est exécutée qu'une fois.
- **Serveur** (`amiin_api.py`) : champ `history[].actions` (10 au plus), rendu en appel d'outil
  suivi de son résultat ; actions inconnues ignorées ; textes limités à 300 caractères.
- **Tests de simulation** : `run_campaign.py` imite l'app ; `fake_anthropic.py` ne prend plus des
  résultats passés suivis d'une question pour une passe de suivi.
- Limite : les actions en échec sont retenues en mémoire seulement.

### Corrigé : code de vérification dans les journaux
- `auth.py` : l'échec d'envoi ne journalise plus l'objet de l'e-mail.
- Test `test_mot_de_passe_oublie_sans_smtp_503` rendu indépendant du `.env` (il échouait depuis
  l'ajout des réglages Brevo et tentait alors de joindre la base par défaut).

### Vérifications
- **95/95 tests serveur** ; `flutter test` **27/27** ; `flutter analyze` sans erreur ni nouvelle
  remarque.
- Essai gratuit (faux Claude), 3 comptes : tous les contrôles réussis.
- Format des messages accepté par l'API réelle (`count_tokens`, gratuit) ; témoin mal formé refusé.
- **Reste à faire** : petite campagne réelle de contrôle (accord à demander, environ 0,04 $).

---

## 2026-11-29 — Session locale, étape 3 : seconde campagne réelle (après correction)

Accord du propriétaire. 8 comptes, quota 0,005 $.
- 143/145 vérifications (deux démarches non suivies), aucune erreur serveur.
- Démentis ou actions refaites : **1 compte sur 8** (6 avant) ; plus aucune action non demandée ni
  démarche lancée deux fois.
- Coût : 0,0429 $, 0,068 centime par message (0,066 avant). Dépense réelle du jour pour les deux
  campagnes : environ 0,085 $ (tarif codé dans `usage.py`).
- **Cas restant** : les consultations (notes, agenda, fiches) ne sont pas dans l'historique ;
  Amiin peut croire avoir inventé ce qu'il avait lu. Correction proposée, pas encore faite.
- Comptes de test supprimés ; bases `amiin_e2e`, `amiin_sim` et `amiin_brevo` effacées. La base
  `amiin_test` (tests unitaires) est conservée. PostgreSQL arrêté.

### Corrigé ensuite : trace des consultations
- L'app enregistre avec chaque message les consultations (`get_notes`, `get_events`,
  `get_demarche_detail`) et les joint à l'historique ; la bulle n'affiche que les actions.
- Le serveur les signale à Claude comme des consultations dont le contenu n'est pas conservé.
- `run_campaign.py` imite ce comportement.
- 96/96 tests serveur, `flutter test` 28/28, `flutter analyze` sans erreur, essai gratuit réussi.
  Pas rejoué avec le vrai modèle (à observer sur le téléphone).
- **Étape 3 close.**

---

## 2026-11-29 — Session locale, étape 4 (en cours) : APK pour le téléphone

- Téléphone Xiaomi 2312DRA50I, Android 13, arm64. L'ancienne app `com.example.amiin_app_flutter`
  ne contenait rien à garder (confirmé) : désinstallée. Les autres applications ne sont pas touchées.
- Anciens APK copiés dans `D:\projet\apk_archives` avant `flutter clean`.
- `AMIIN_API_URL=http://127.0.0.1:8000/v1 tool/build_release.sh apk` avec Flutter 3.44.6 et
  Gradle 8.14 : **réussi** en 69 minutes (première compilation, réseau lent, mémoire presque pleine).
  APK de 60,6 Mo. La clé d'upload et son mot de passe fonctionnent.
- Vérifié dans l'APK : `dj.amiin.app` 1.1.0 (code 2), SDK cible 36, signature autre que la clé de
  débogage, `allowBackup=false`, `fullBackupContent=false`, `dataExtractionRules` présent,
  `USE_EXACT_ALARM` absent, R8 actif. Symboles dans `symbols/1.1.0+2/` (à archiver).
- Première installation par `adb` refusée par le téléphone (`INSTALL_FAILED_USER_RESTRICTED`,
  réglage « Installer via USB » de Xiaomi), puis appareil passé hors ligne : à reprendre.
- Serveur local démarré (vraies clés, base `amiin_phone`, envoi par Brevo, quota 0,005 $, admin
  `…+admin`) : santé `ok`. Accord du propriétaire pour les essais.
- **Liaison résolue** : le téléphone fournissait aussi l'internet du PC (partage USB), et la liaison
  de débogage tombait pendant les gros transferts. PC passé en Wi-Fi ; APK copié dans les
  Téléchargements (empreinte vérifiée) et installé à la main.
- **Test 1 sur le téléphone** (compte A, adresse du propriétaire) : l'app se lance ; inscription,
  code reçu par e-mail, adresse vérifiée ; 2 messages de chat réussis (0,115 puis 0,050 centime,
  9,2 s puis 3,4 s), cache lu au second ; aucune erreur serveur. **Pas encore essayés** : mauvais
  code, « Renvoyer le code ».
- **Test 2** (compte A) : note créée puis relue sans doublon ni démenti, rappel d'agenda avec son
  icône, widget : tout passe.
- **Test 3** (compte admin) : mauvais code refusé, renvoi accepté, « Administrateur » et
  utilisation illimitée, données du compte A invisibles puis retrouvées au retour : tout passe.
  - Les e-mails vers l'adresse `+admin` ont été **remis 4 minutes après la demande** (journal
    Brevo). Un domaine propre à Amiin est souhaitable avant le lancement.
  - **Défaut** : Amiin confirme le suivi d'une démarche, mais elle n'apparaît pas dans « Mes
    démarches ». Cause lue dans le code : l'onglet, gardé en mémoire, ne recharge pas sa liste.
    Corrigé (`DemarchesService.userChanges`, `demarches_screen.dart`) ; `flutter analyze` sans
    erreur, 28/28. **À confirmer sur le téléphone** (nouvel APK).
- **Second APK** (même version, avec la correction) : compilé en 11 minutes, signature vérifiée.
  Ancienne app et ancien APK supprimés du téléphone ; nouveau copié par morceaux vérifiés
  (empreinte identique) dans les Téléchargements, puis installé à la main.
- **Confirmé sur le téléphone** : la démarche suivie par Amiin apparaît dans « Mes démarches »
  sans rafraîchir.
- **Test 4** (quota à 0,005 $) : compte A bloqué au chat et au micro, jauge pleine ; compte admin
  non bloqué. Les réglages de chaque compte restent séparés. **Tout passe.**
- **Appareils connectés** : un seul appareil réel pour l'instant. Vérifié côté serveur sur la base
  de test (`test_auth_db.py`, 4/4) : liste par appareil, session en cours marquée, fermeture à
  distance (l'autre appareil reçoit 401, sans délai de grâce), compte d'autrui intouchable,
  changement de mot de passe qui ferme les autres appareils. L'app appelle bien
  `/auth/sessions`. **Test physique à refaire avec un second appareil.**
- APK `amiin-1.1.0-test-refonte.apk` (28/11) supprimé des Téléchargements (accord du propriétaire).
- **Étape 4 close.**

---

## 2026-11-29 — Session locale, étape 5 (en cours) : mise en production

- Décisions du propriétaire : un seul administrateur (son adresse principale), quota de
  **0,02 $ par jour et par compte**, personne d'autre n'utilise l'ancienne app.
- Variables réglées sur Render par le propriétaire (`ADMIN_EMAILS`, `QUOTA_DAILY_USD`, Brevo).
  `JWT_SECRET_KEY` inchangée.
- PR #12 passée de brouillon à **prête** : fusionnable, sans conflit. **Fusion : décision du
  propriétaire.**
- PR #12 **fusionnée** dans `master` (accord du propriétaire, commit `e1e95e7`). Render a redéployé
  en une minute environ : `/v1/chat/health` répond `ok`, 3 548 extraits, modèle
  `claude-haiku-5-5`. Une connexion factice reçoit 401 : la base et ses migrations sont en place.
- Serveur local et PostgreSQL de test arrêtés. APK recompilé vers Render (10 minutes) : l'adresse
  du serveur local n'y figure plus. Archivé dans `D:\projet\apk_archives` avec les symboles
  `1.1.0+2`. App de test désinstallée, nouvel APK installé à la main.
- **Vérifié sur le téléphone** : compte du propriétaire « Administrateur » après vérification de
  l'adresse, chat fonctionnel. Journaux Render non consultés (`LOG_SECRET` reste chez le
  propriétaire).
- **Étape 5 close.**

---

## 2026-12-06 — Panne des voix Microsoft : Edge TTS bloqué (403)

### Symptôme
Signalé par le propriétaire : « les voix Microsoft ne fonctionnent plus » dans l'app.

### Cause — extérieure au projet
**Microsoft a durci l'authentification de son point d'entrée gratuit « read aloud ».** La version
épinglée `edge-tts==7.2.8` ne sait plus s'y connecter : `WSServerHandshakeError: 403` sur
`wss://speech.platform.bing.com/consumer/speech/synthesize/readaloud/edge/v1`, sur toutes les voix.

Trois hypothèses écartées avant de conclure :
- **Régression du déploiement du 05/12 ?** Non : `git diff e1e95e7..HEAD -- amiin_api.py` ne touche
  aucune ligne TTS.
- **Horloge décalée ?** Non : 1 seconde d'écart avec le serveur Microsoft (le jeton `Sec-MS-GEC`
  d'edge-tts est dérivé de l'heure, c'est une cause classique de 403).
- **Panne côté Amiin ?** Non : l'échec se reproduit en appelant `edge_tts` directement, hors du
  serveur.

### Correctif
`edge-tts` 7.2.8 → **7.4.2** dans `requirements.txt`. Vérifié sur **les 12 voix du catalogue**
(`_TTS_VOICES`), avec `_fix_tts_pronunciation` appliqué : 12/12 rendent de l'audio
(15 à 19 Ko par essai). Testé d'abord dans un environnement jetable, puis dans `amiin_env`.

Render réinstalle les dépendances à chaque déploiement : la fusion suffit à rétablir les voix.

La piste de diagnostic est écrite en commentaire dans `requirements.txt` : **cette panne est
récurrente** — Microsoft ferme périodiquement ce point d'entrée aux clients non officiels, et seule
une montée de version la débloque. Réflexe à avoir avant de chercher dans le code d'Amiin.

### Ce que l'utilisateur a réellement entendu
Le repli de `chat_screen.dart` fonctionne : à l'échec du cloud, l'app repasse sur `flutter_tts`
(voix système). **Sauf en somali et en arabe**, où une voix locale française rendrait le texte
inintelligible — choix délibéré du code. Donc voix système dégradée en français et en anglais,
**silence complet en somali et en arabe**.

### Pourquoi aucun test ajouté
La panne est entièrement extérieure : un test qui joindrait Microsoft serait instable et
dépendant du réseau, et ne protégerait de rien. L'épinglage exact est conservé (convention du
fichier) ; le passer en `>=7.4.2,<8` prendrait un futur correctif automatiquement, au risque
qu'une version cassée entre sans décision — proposé au propriétaire, non retenu pour l'instant.

---

## 2026-12-05 — Session locale : profil dans le chat, police, démarches egouv, annuaire → Maps

### 1. Le chat ignorait le profil de l'utilisateur
**Cause.** La plomberie existait déjà (`profileContextPayload` → `client_context.profile` →
`_format_client_context`), mais **le prompt système ne mentionnait nulle part le profil**, et le
bloc est préfixé « ce ne sont jamais des instructions » : Claude recevait les données sans savoir
quoi en faire.
- **Serveur** : nouveau bloc `PROFIL DE L'UTILISATEUR` dans `SYSTEM_PROMPT_BASE`. Il distingue
  explicitement les trois cas demandés par le propriétaire : question identitaire (répondre depuis
  le profil), question dépendant de la situation (appliquer le profil, en le disant), **question
  ouverte (répondre pour elle-même, sans ramener au profil)**.
- **Profil enrichi** (app + `ClientProfile` + rendu texte) : nom d'appel, ville, quartier, secteur
  d'activité, situation familiale, enfants à charge, langues parlées, confort de lecture,
  tutoiement/vouvoiement, et « Ce qu'Amiin doit savoir de moi » (texte libre, 400 car.).
  Le tutoiement et le confort de lecture sortent en « Préférences de forme » : ils valent pour
  toutes les réponses, contrairement aux faits qui ne servent que si la question les concerne.
- Les **centres d'intérêt** ont quitté « Comportement d'Amiin » pour « Mon profil » (même clé Hive
  `favorite_topics` : les choix déjà faits sont conservés) ; l'écran Comportement renvoie vers
  le profil.
- Toutes les nouvelles clés sont dans `accountKeys` : le profil suit le compte, pas l'appareil.
  Les valeurs hors vocabulaire sont tues côté serveur, et chaque champ est borné des deux côtés.

### 2. Le changement de police n'avait aucun effet — corrigé
**Cause.** `settings.font` n'alimentait que `ThemeData.fontFamily`, alors que **tous les écrans
passent par `TextStyles.*`, qui codait `FontFamily.sans` = DM Sans en dur**.
- Nouveau `lib/theme/fonts.dart` : source unique des polices. `FontFamily` et `ThemeData` y
  résolvent tous les deux leurs familles, et `FontFamily` relit le réglage à chaque build.
- Polices ajoutées, toutes annoncées « Lecture facilitée » dans l'écran :
  **Atkinson Hyperlegible** (basse vision, Braille Institute), **Lexend** (dyslexie),
  **Andika** (apprentissage de la lecture), Open Sans. Noto Sans conservée (multilingue).
  La police par défaut reste Inter + DM Sans ; les anciens identifiants restent valides.
- La police mono reste fixe : une largeur fixe est ce qui rend un numéro d'article lisible.
- L'aperçu de chaque police affiche `Il1 O0 — agq`, les caractères que ces polices distinguent.
- **Limite connue** (pré-existante) : `google_fonts` télécharge les polices au premier usage.
  Hors ligne au premier lancement, le choix retombe silencieusement sur la police système.
  Les embarquer dans les assets réglerait le cas, au prix d'environ 2 Mo d'APK — **non fait**.

### 3. Page Démarches : 46 → 478 fiches
- `tools/generer_demarches_app.py` fusionne les 46 fiches rédigées de l'ancien portail
  (conservées : explications et horaires) et les **432 démarches du catalogue officiel egouv**
  (PROC-1 à PROC-433, collecte du 02/12). Identifiants PROC décalés à 100 000 : aucune collision,
  et l'origine d'une fiche se lit dans son identifiant. Relance idempotente.
- Rien n'est inventé : chaque champ sort d'une rubrique de la page. Les étapes sont reconstituées
  à partir des seules rubriques (pièces → guichet ou dépôt en ligne → frais → retrait) ; le portail
  n'en publie aucune. Les cas particuliers des pièces (« Pour une personne de nationalité
  étrangère ») sont conservés. 362 des 432 fiches ont leurs pièces listées, 428 leur délai.
- Les étapes du JSON acceptent désormais un objet `{titre, description, lieu, conseil}` en plus
  d'une simple chaîne : le suivi par étape affiche le guichet.
- **4 catégories ajoutées** (Travail & Emploi, Numérique & Communication, Agriculture &
  Environnement, Sport & Jeunesse) : 108 fiches étaient sinon mal rangées. Les puces de filtre
  sont maintenant dérivées de l'enum — « Loisirs & Cultures » en était absente.
- **Bug trouvé et corrigé par les tests** : `label.contains('sport')` captait aussi
  « tranSPORT », ce qui vidait la catégorie Transport (43 fiches dans Sport au lieu de 27).
  Un test vérifie désormais les 15 libellés un par un.
- `_catalogVersion` passée à `2026-v5` : le catalogue en cache est rechargé au prochain démarrage.
- Les doublons entre les deux portails (15 fiches, listés dans `data_egouv/rapport_catalogue_app.md`)
  **ne sont pas dédupliqués** : à arbitrer à la main.

#### Coût du catalogue dans le prompt système — à décider
Mesuré au vrai compteur (`count_tokens`, gratuit) : **1 521 jetons avant, 18 429 après
(+16 908)**, sur le bloc mis en cache. L'estimation donnée au propriétaire avant la décision était
de 6 à 8 k : **elle était 2,5 fois trop basse**. Avec Haiku 5.5, cela ajoute 0,00017 $ par message
lu depuis le cache (+25 % sur les 0,00068 $/message mesurés le 29/11) et 0,0021 $ à chaque écriture
de cache.
Réglable sur Render **sans recompiler**, par `DEMARCHES_CATALOG_MODE` :
- `complet` (défaut, en place) — 478 démarches, titre + référence PROC + délai : 18 429 jetons
- `titres` — les 478 sans le délai : 14 777 jetons
- `redigees` — les 46 fiches rédigées seules : 1 521 jetons ; Amiin retrouve les autres par la
  recherche documentaire, où les 432 fiches PROC sont déjà indexées (lot du 02/12)

Le coût exact et les pièces ont été retirés de la ligne de catalogue : certaines fiches PROC
détaillent un barème entier. La consigne « n'invente jamais les pièces, le coût ou le guichet sans
avoir appelé `get_demarche_detail` » a été ajoutée.

### 4. Annuaire : une adresse ouvre Google Maps
- `lib/services/maps_launcher.dart` + `lib/widgets/maps_sheet.dart`. La carte « Adresse » d'une
  fiche de service est devenue cliquable et propose : **Itinéraire** (trajet depuis la position,
  via `maps/dir/?api=1`), **Voir sur Google Maps** (fiche du lieu : avis, horaires, photos, via
  `maps/search/?api=1`), **Copier l'adresse**.
- Google Maps URLs (`api=1`) : format officiel et stable, capté par l'app Maps si elle est
  installée, sinon ouvert dans le navigateur. Aucune clé d'API, et `origin` est volontairement
  omis — Maps part du GPS du téléphone, l'app ne transmet pas la position de l'utilisateur.
- 603 des 899 entrées de l'annuaire sont géolocalisées : l'itinéraire part des coordonnées quand
  elles existent (bon point d'arrivée même pour un lieu inconnu de Google), sinon d'une recherche
  « nom + quartier + ville + Djibouti ». La feuille le dit quand il n'y a pas de GPS.
- La fiche du lieu passe toujours par le **nom** : des coordonnées seules n'affichent qu'une
  épingle, sans les avis ni les horaires que le propriétaire voulait.
- `AndroidManifest.xml` : déclarations `<queries>` pour `https`, `geo`, `tel` et `mailto`.
  Sans elles, Android 11+ cache les applications et `canLaunchUrl` répond `false` même quand Maps
  est installé — ce qui concernait déjà les boutons téléphone, e-mail et site web existants.
- La liste de l'annuaire n'a **pas** été touchée : la carte entière ouvre déjà la fiche, un second
  point de tap sur l'adresse se déclencherait par erreur.

### Vérifications
- **88/88 tests serveur** (12 ajoutés : profil enrichi, valeurs hors vocabulaire, bornes, les
  trois modes de catalogue).
- **64/64 `flutter test`** (36 ajoutés : `fonts_test`, `profile_payload_test`,
  `demarches_catalog_test`, `maps_launcher_test`), `flutter analyze` sans erreur et sans nouvelle
  remarque (les 10 restantes sont antérieures).
- **Pas encore essayé sur le téléphone** : la police, le profil dans une vraie conversation, la
  page Démarches à 478 fiches et l'ouverture de Maps restent à voir sur l'appareil (nouvel APK).
- Aucun appel payant au modèle pendant la session ; seul `count_tokens`, qui est gratuit.

### APK 1.2.0+3 compilé et installé sur le téléphone
- **Version passée de 1.1.0+2 à 1.2.0+3.** Nécessaire : recompiler sous le même numéro aurait
  écrasé `symbols/1.1.0+2/`, les seuls symboles permettant de déchiffrer une trace de plantage du
  build actuellement en production.
- Compilation : 42,5 minutes, APK de 60,9 Mo (63 908 858 octets),
  empreinte `df9c1914b953bd3c52b89a3c5559c6f37f12994fe583217516601783c0706735`.
- Vérifié dans l'APK : `dj.amiin.app` 1.2.0 (code 3), SDK cible 36, signé par la clé d'upload
  (`CN=Gouled Nimaan, OU=Amiin`, SHA-256 `38b369…`) et non par la clé de débogage, catalogue des
  démarches de 940 731 octets présent, et les quatre déclarations `<queries>` (`https`, `geo`,
  `tel`, `mailto`) bien dans le manifeste fusionné.
- **Même incident que le 29/11** : le téléphone est passé hors ligne pendant le transfert
  (`device offline`), et six tentatives de reconnexion plus un redémarrage du serveur adb n'ont
  rien donné. Résolu par un débranchement/rebranchement du câble par le propriétaire ; la seconde
  tentative d'installation a réussi du premier coup.
- **Installé et lancé** : version 1.2.0 (code 3) confirmée par `dumpsys`, `MainActivity` au premier
  plan, aucune trace de plantage dans `logcat`.
- Archivé dans `D:\projet\apk_archives` : `amiin-1.2.0-3.apk` et `symbols-1.2.0+3`.
  `symbols/1.1.0+2/` est intact.
- `AMIIN_CLOUD_PROJECT_NUMBER` toujours absent du `.env` : Play Integrity part à `0` et l'app
  n'envoie pas d'attestation. Inchangé depuis le build du 29/11, **à régler avant publication**.

### Ce qui marche sur le téléphone, et ce qui attend un déploiement
L'APK pointe sur Render (`https://amiin.onrender.com/v1`), qui exécute encore `master`, c'est-à-dire
l'ancien serveur. Donc :
- **Actifs tout de suite** (côté app) : le changement de police, la page Démarches à 478 fiches,
  l'ouverture d'une adresse de l'annuaire dans Google Maps, et l'écran « Mon profil » enrichi.
- **En attente du déploiement** : la prise en compte du profil par le chat. La règle qui l'autorise
  vit dans `SYSTEM_PROMPT_BASE`, côté serveur, ainsi que les nouveaux champs de `ClientProfile`.
- **Aucune régression en attendant** : vérifié que les modèles Pydantic n'ont pas `extra="forbid"`,
  donc l'ancien serveur **ignore** les champs qu'il ne connaît pas (`nickname`, `city`, `district`,
  `family_status`, `children_count`, `sector`, `languages`, `reading_level`, `address_style`,
  `about`) au lieu de rejeter la requête. Les champs déjà connus (nom, âge, profession, situation,
  langue maternelle, centres d'intérêt) continuent de passer.
- Santé Render au moment du test : `ok`, 9 051 extraits, `claude-haiku-5-5`.

### Dépôt
- Commit `caaeabc` poussé sur `ccr-3074fd75-c0o8hp`. **Pas de PR ouverte** : à la décision du
  propriétaire, comme pour la PR #12.
- Laissés hors du commit car antérieurs à cette session et relevant du lot base de connaissances :
  `.gitignore`, `indexer_annuaire_qdrant.py`, `migrate_to_qdrant.py`.
- `tools/generer_demarches_app.py` est versionné mais dépend de `scraper_egouv.py` et de
  `data_egouv/raw/services.json`, qui ne le sont pas encore : il n'est pas rejouable depuis un
  clone propre en l'état.

---

### Campagne de mesure : catalogue, cache et profil (vrai modèle, 0,092 $)

Outillage : `tests/simulation/run_server_rag.py` (vrai serveur, VRAIE recherche Qdrant,
authentification et quota neutralisés), `run_cache_campaign.py`, `cache_campaign_lib.py`,
et 36 tests gratuits (`tests/test_cache_campaign.py`) qui valident la notation AVANT de dépenser.
Rapports : `docs/campagne_cache_2026-12-05.json`, `docs/campagne_cache_ttl.json`,
`docs/campagne_profil_v2.json`.

#### Le catalogue dans le prompt ne sert à rien — mesuré
| Mode | Fiches fidèles | Réponses utiles | Témoins | Coût/message | `get_demarche_detail` |
|---|---:|---:|---:|---:|---:|
| `complet` (18 429 jetons) | 20/20 | 16/20 | 4/4 | 0,000661 $ | **0** |
| `titres` (14 777) | 20/20 | 16/20 | 4/4 | 0,000704 $ | **0** |
| `redigees` (1 521) | 19/20 | 15/20 | 4/4 | **0,000477 $** | **0** |

- **Amiin n'a appelé `get_demarche_detail` aucune fois, dans aucun mode.** C'était la seule
  justification du catalogue dans le prompt : lui fournir les identifiants de l'outil. Il ne s'en
  sert pas.
- **Recherche documentaire seule** (volet A0, sans le modèle, quasi gratuit) : la fiche PROC visée
  remonte dans les **4 extraits réellement envoyés, 20 fois sur 20**, dont 13 au premier rang.
- Retirer 16 908 jetons coûte **une question sur vingt** et fait gagner **28 % par message**.
- 72 requêtes, 0 erreur. Témoins 4/4 dans les trois modes : le banc est valide.

#### Cache : le TTL d'une heure, et le partage entre utilisateurs
Bloc mis en cache (outils + prompt + catalogue) : **25 312 jetons** en `complet`,
**6 105** en `redigees`.

| Étape | TTL 5 min | TTL 1 h |
|---|---:|---:|
| 1. cache froid | écrit 25 312 — 0,003188 $ | écrit 25 312 — 0,005087 $ |
| 2. juste après | lit — 0,000278 $ | lit — 0,000278 $ |
| 3. **autre profil** | **lit 25 312** | **lit 25 312** |
| 4. après 380 s | **réécrit — 0,003188 $** | **lit encore — 0,000278 $** |

- **Le cache est partagé par clé d'API, pas par utilisateur** (étape 3, vérifié deux fois). Une
  explication donnée plus tôt dans la session disait l'inverse ; elle était fausse et a été
  corrigée. C'est l'usage global qui maintient le cache chaud, et chaque lecture remet le minuteur
  à zéro gratuitement.
- **Le TTL ne fait pas partie de la clé de cache** : une entrée écrite en 1 h est relue par une
  requête qui demande 5 m (observé sur le bloc des outils, puis sur `redigees`).
- Coût du bloc système sur 10 questions étalées sur 2 heures :
  `complet`+5m **0,0319 $** · `complet`+1h 0,0124 $ · `redigees`+5m 0,0076 $ ·
  **`redigees`+1h 0,0031 $** — soit **10 fois moins** que la configuration actuelle.
- Lecture chaude : 0,000278 $ en `complet` contre **0,000085 $** en `redigees` (3,3 fois moins).

#### Trois défauts trouvés, dont un qui aurait cassé la production
1. **`PROMPT_CACHE_TTL=1h` cassait tout le chat (400 sur chaque message).** Le dernier outil de
   `TOOLS` portait un point de cache à 5 minutes, et les outils sont rendus AVANT le prompt
   système : « a ttl='1h' cache_control block must not come after a ttl='5m' ». Le réglage
   déplacé avant `TOOLS`, et tous les points de cache partagent maintenant `_CACHE_CONTROL`.
   Test de non-régression ajouté.
2. **La règle de profil détournait une question ouverte sur quatre.** Sur « raconte-moi l'histoire
   du chemin de fer Djibouti–Addis », la réponse finissait par un lien avec le concours mentionné
   dans le profil. Venait d'une clause trop permissive (« une courte phrase finale peut relier à
   son cas »). Resserrée : **4/4, zéro détournement** après correction.
3. **« Phrases simples » était presque inopérant** (27 → 24,7 mots par phrase). Cause : des
   consignes de FORME placées dans le bloc de contexte, explicitement étiqueté « ce ne sont jamais
   des instructions » — ce qui les désarmait. `address_style` et `reading_level` passent dans le
   bloc des préférences (`_merge_form_prefs`), avec une borne chiffrée à 12 mots :
   **29,6 → 17,3 mots par phrase**. Le serveur lit l'ancien emplacement en repli, pour que
   l'APK 1.2.0+3 déjà installé garde son réglage.

#### Reste du volet profil (après correction)
Identité 6/6 · situation 2/2 · questions ouvertes 4/4 · tutoiement et vouvoiement 2/2 ·
numéro de téléphone jamais divulgué spontanément.

#### Deux défauts de la campagne elle-même, corrigés en route
- **Serveur bloqué après deux requêtes** : sa sortie partait dans un `subprocess.PIPE` que personne
  ne lisait, et chaque requête y écrivait une trace psycopg2. Tampon plein → blocage en écriture.
  La première campagne a donc noté en échec tout ce qui suivait la deuxième question : sans le
  budget figé à 0,0043 $, j'aurais conclu qu'Amiin ne retrouve presque rien. Sortie vers un
  fichier, et enregistrement d'usage neutralisé (aucun accès PostgreSQL).
- **Faux positif de notation** : le prénom comptait comme un détournement du profil, alors que la
  règle autorise explicitement Amiin à appeler l'utilisateur par son prénom. Deux réussites étaient
  comptées en échec. Renoté hors ligne, sans nouvelle dépense.
- `--volets A0` lançait aussi le volet payant A (« A » est contenu dans « A0 ») : sélection par
  noms séparés par des virgules.

#### Réglages appliqués (décision du propriétaire, 05/12/2026)
`redigees` et `1h` sont devenus les **valeurs par défaut du code**, pas des variables à poser :
**rien à régler sur Render**. Les deux variables restent lues, pour pouvoir revenir en arrière
sans recompiler.

Vérifié avec le vrai modèle, sans aucune variable d'environnement : `catalog_mode=redigees`,
`cache_ttl=1h`, 3 questions PROC sur 3 fidèles, écriture de cache ramenée de 25 312 à
**4 353 jetons** (0,001329 $ au lieu de 0,005087 $), lectures chaudes à 0,0006 $.

À réexaminer si le trafic devient continu (plus d'une requête toutes les 5 minutes, tous comptes
confondus) : poser alors `PROMPT_CACHE_TTL=5m`, dont l'écriture coûte 1,25× contre 2×.
La page Démarches de l'app affiche toujours les 478 fiches, et `get_demarche_detail` les sert
toutes : seul le prompt est allégé.

---

## 2026-11-30 → 2026-12-02 — Base de connaissances (Qdrant) : audit, restauration, 13 lots d'enrichissement

Détail complet, lot par lot : `ETAT_BASE_CONNAISSANCES.md` (état avant, ajouts, remplacements, tests, limites).

### Ce qui s'est passé
- **Audit du 30/11** : la base comptait 3 548 points au lieu de 5 212. Le 25/11, Qdrant avait été reconstruit depuis ChromaDB (figée en avril), ce qui a perdu les enrichissements du 29/08. `migrate_to_qdrant.py` refuse désormais de s'exécuter sans l'option `--confirmer-reconstruction-depuis-chromadb`.
- **Schéma unique** : `kb_schema.py` (`normalize_payload`). Toute la base a été mise au schéma (`tools/normaliser_base.py`).
- **Sauvegardes** : `tools/qdrant_backup.py backup|restore`, lancé avant chaque écriture. Les fichiers vont dans `_backups_qdrant/`, ignoré par git.
- **Annuaire v2.0** (899 entrées) restauré (`indexer_annuaire_qdrant.py`).

### Lots ajoutés, 30/11 → 02/12

| Lot | Script | Fiches |
|---|---|---:|
| Organes du gouvernement 2026 | `scraper_gouvernement.py` | 635 |
| CNSS (remplace 242 pages cnss.dj) | `scraper_cnss.py` | 351 |
| Réglementation des métiers | `indexer_reglementation_metiers.py` | 1 264 |
| Guichet unique | `scraper_guichet_unique.py` | 624 |
| Électricité de Djibouti | `scraper_edd.py` | 462 |
| ONEAD | `scraper_onead.py` | 162 |
| OVD + Code de l'environnement | `scraper_ovd.py` | 118 |
| Catalogue egouv.dj (433 démarches) | `scraper_egouv.py` | 432 |
| Sécurité, police, plainte, recours | `scraper_securite.py` | 622 |
| Affaires sociales, ADDS | `scraper_social.py` | 329 |
| Éducation | `scraper_education.py` | 196 |
| Transport routier | `scraper_transport.py` | 174 |

Les cinq derniers lots s'appuient sur le module commun `lot_commun.py`. L'ancien `scraper_transport_routier.py`, qui n'avait jamais été exécuté, est archivé dans `data_transport/`.

**Base : 3 548 → 9 051 points**, 100 % au schéma.

### Règles suivies
- Sources officielles : Journal officiel, sites publics, ou copies web.archive.org quand le site est hors service.
- Aucune donnée personnelle indexée.
- Actualités mises à part dans `data_*/actualites.jsonl`, pour une future collection séparée.

### Non versionné
Les dossiers `data_*/` (PDF et pages téléchargés, `chunks.jsonl`, rapports), `cnss/` et `guichet-unique/` restent hors de git : ils sont volumineux et contiennent des documents tiers.

---

## 2026-12-06 — Didacticiel de première connexion

**Quoi.** Un parcours guidé de 33 bulles, en sept chapitres, qui s'affiche par-dessus l'app :
Bienvenue (choix de la langue des réponses d'Amiin — français, anglais, arabe, somali —, puis « Non seulement » un expert de Djibouti, « mais pas que » un secrétaire IA) → Chat (question/réponse, exemples de
questions, micro, réglages vocaux dans Comportement d'Amiin, création à la voix) → Agenda & notes
(créer, modifier, supprimer un rendez-vous ; notes) → Démarches (recherche, structure d'une fiche,
démarrer, barre de complétion et rappels) → Annuaire (recherche, tri, itinéraire Google Maps) →
Amiin secrétaire (rendez-vous, notes et démarches gérés depuis le chat) → Compte & personnalisation
(profil, ton, type de réponse, apparence) → message « Bonne utilisation d'Amiin ! ».

Chaque bulle ouvre le vrai écran, met l'élément concerné en lumière (voile percé, halo pulsé,
doigt « touchez ici »), propose Passer / Suivant et une barre d'avancement. Les démonstrations
(conversation, dictée, modification d'un rendez-vous, itinéraire…) sont des animations : le
didacticiel ne crée ni ne modifie aucune donnée.

**Quand.** Une seule fois par compte, à l'arrivée sur l'accueil, pour tout compte qui ne l'a
jamais vu : compte neuf comme compte créé avant le didacticiel (préférence de compte
`tutorial_done`, posée quand on termine ou qu'on passe). Rejouable dans
Paramètres › Support › « Revoir le didacticiel ».

**Fichiers.** `lib/tutorial/` (contenu des étapes, contrôleur, superposition, mini-démonstrations),
ancres `TutorialAnchor` dans les écrans concernés, `test/tutorial_test.dart`. Aperçu :
`lib/dev/app_preview.dart` avec `?tutorial=1`.

**À vérifier sur téléphone.** Créer un compte → vérifier l'e-mail → le didacticiel démarre sur
l'accueil ; choisir « Soomaali » → le chat répond en somali ; « Passer » ne le relance plus ;
Paramètres › Support le rejoue. Avec un ancien compte : le didacticiel s'ouvre une fois après
la mise à jour.

---

## 2026-12-06 — Notifications : rappels fiables, ouverture au toucher, résumé du matin, conseil du jour

Suite au point sur les notifications. Tout reste local au téléphone, sans serveur de notifications.

### 1. Rendez-vous créés par Amiin : rappel par défaut
- Sans précision de l'utilisateur, un rendez-vous créé dans le chat a un rappel **30 min avant**
  (avant : aucun rappel).
- Serveur (`amiin_api.py`, outils `create_event` / `update_event`) : `reminder_minutes` est
  maintenant décrit (minutes avant le début, valeur de l'utilisateur si donnée, sinon 30 ;
  « la veille » = 1440). `location` est décrit aussi, car il apparaît dans le rappel.

### 2. Rappel d'étape de démarche maîtrisé
- Le bouton « Rappel » d'une étape enregistre la date **avec la démarche** (`reminderAt` dans
  `UserDemarcheStepStatus`) au lieu de programmer une notification « orpheline ».
- Conséquences : il respecte « Rappels de démarches » et le réglage général, il est annulé
  quand la démarche est supprimée, terminée ou l'étape validée, et il revient après un
  changement de compte.
- Le bouton affiche la date du rappel ; le toucher à nouveau propose « Modifier » ou « Retirer ».

### 3. Autorisation demandée au bon moment
- Plus de demande au démarrage. Une feuille « Ne manquez rien » explique ce qu'Amiin enverra.
  Elle apparaît une seule fois par téléphone, après le didacticiel, ou à l'accueil s'il a déjà
  été vu. Elle est suivie de la demande du système.
- Paramètres › Notifications : un bandeau « Notifications bloquées sur ce téléphone » apparaît
  quand l'autorisation est refusée. Son bouton « Autoriser » relance la demande, ou ouvre les
  réglages du téléphone si Android ne la propose plus. L'état est relu au retour dans l'app.
- Les alarmes exactes restent à part (reportées) : sans elles, Android peut décaler un rappel de
  quelques minutes.

### 4. Toucher une notification ouvre le bon écran
- Rendez-vous : le détail du rendez-vous. Démarche (rappel d'étape ou relance) : le suivi.
  Résumé du matin : l'agenda, ou les démarches. Conseil : l'écran dont il parle.
- Cela fonctionne app ouverte, en arrière-plan ou fermée ; dans ce dernier cas, l'accueil ouvre
  l'écran dès qu'il s'affiche.
- Les textes sont plus clairs : « Demain à 10:00 · Cabinet du Dr Ali », « Dans 30 min, à 10:00 »,
  « Jeudi 12 mars à 09:30 », au lieu de « Rappel dans 1440 min. ».

### 5. Sous-titres corrigés
- « Mises à jour démarches — Expiration de documents, étapes » devient « Rappels de démarches —
  Vos rappels d'étapes et une relance après 3 jours sans progrès ».
- La ligne Notifications des Paramètres devient « Rappels, résumé du matin, conseil du jour ».
  Il n'y a pas de « ne pas déranger » dans l'app.

### Nouveau : résumé du matin (7 h) et conseil du jour (17 h)
- **Résumé du matin** :
  - « Bonjour Hodan — 2 rendez-vous aujourd'hui », puis les rendez-vous (heure · titre, trois au
    plus, puis « + N autres ») et les démarches en cours.
  - Aucune notification les jours sans rien.
- **Conseil du jour** : 28 conseils en rotation (dictée, RDV en une phrase, annuaire « Proche »,
  itinéraire, ton, sources, codes du travail, de la famille et de la route…). Chacun ouvre
  l'écran concerné.
- Programmation : 7 jours de résumés et 14 jours de conseils sont programmés d'avance. Ils sont
  reprogrammés à chaque ouverture et à chaque changement d'agenda, de démarche, de réglage ou de
  compte. Sans ouverture pendant 2 semaines, ils s'arrêtent d'eux-mêmes.
- Les deux s'activent ou se coupent dans Paramètres › Notifications › Chaque jour. Ils sont
  actifs par défaut et passent par un canal Android à part, « Résumé du matin et conseil du
  jour », qui a une importance normale.

### Technique
- `notification_service.dart` :
  - deux canaux ;
  - une route attachée à chaque notification ;
  - `areEnabled`, `requestPermission` et `openSystemSettings`, via un canal natif dans
    `MainActivity.kt`.
- Nouveaux fichiers :
  - `notification_texts.dart` : textes et catalogue, fonctions pures testées ;
  - `daily_notifications.dart` ;
  - `widgets/notification_prompt.dart`.
- Les identifiants des rappels d'étapes sont les mêmes qu'avant, donc les rappels déjà
  programmés restent annulables.

### Tests
- `test/notifications_test.dart` (13 tests) couvre :
  - les textes des rappels ;
  - le résumé du matin (tri, limite, jours vides) ;
  - la rotation des conseils, et le fait que leurs écrans existent ;
  - la persistance du rappel d'étape ;
  - les réglages par défaut ;
  - le rappel de 30 min par défaut.
- `flutter analyze` ne signale rien de nouveau, et la suite complète passe.
- Tests Python non relancés ici : `anthropic` et `fastapi` ne sont pas installés dans cet
  environnement. La syntaxe de `amiin_api.py` a été vérifiée.

---

## 2026-12-07 — Somali et arabe sur Haiku 4.5 : le coût par message divisé par 4

### Pourquoi
Chiffrage du coût réel par usager demandé à partir des hypothèses du dossier de subvention
(`Amiin_Financement.pdf`, §9.3), mais en tenant compte de **80 % de messages vocaux** et des
réponses en **somali** et en **arabe** — trois paramètres absents du dossier.

Résultat du chiffrage (profil de tokens mesuré le 29/11 : 9 985 tokens envoyés dont 67 % lus
du cache, 222 tokens de réponse ; mix supposé FR 45 % / SO 35 % / AR 15 % / EN 5 %) :

| Langue | Modèle (avant) | Coût par message |
|---|---|---|
| Français, anglais | Haiku 5.5 | 0,00098 $ |
| Arabe | Haiku 4.5 | 0,00829 $ |
| Somali | **Sonnet 5** | **0,01985 $** |

- **Le vocal n'est pas le problème** : les 80 % de vocal n'ajoutent que 0,0003 $ par message
  (STT Groq à 0,111 $/h, et Edge TTS ne coûte rien en caisse). Soit 3 % du total.
- **Le somali portait 80 % du coût total** avec 35 % du trafic : Sonnet 5 coûte 20 fois
  Haiku 5.5 et son thinking adaptatif s'ajoute en sortie facturée.
- À 5 000 utilisateurs × 3 requêtes/jour, cela donnait **~3 900 $/mois**, là où le dossier
  annonce 112–450 $/mois et fixe à **800 $/mois le seuil déclenchant un changement de
  modèle**. Le seuil était donc franchi dès ~1 000 utilisateurs actifs.

Décision du propriétaire : passer le somali sur Haiku 4.5, comme l'arabe.

### Ce qui change
- `MODEL_CLAUDE_SO` : `claude-sonnet-5` → `claude-haiku-4-5-20251001`, et la constante devient
  réglable par la variable d'environnement **`CLAUDE_MODEL_SO`** (elle était codée en dur).
  Remettre Sonnet se fait donc sans redéployer : `CLAUDE_MODEL_SO=claude-sonnet-5`.
- `_sampling_kwargs` testait `model == MODEL_CLAUDE_SO` pour envoyer `effort: "low"`. Comme le
  somali n'est plus sur Sonnet, le test porte maintenant sur le **préfixe du modèle**
  (`claude-sonnet-5`) et non sur la langue : le somali tombe dans le cas général de Haiku 4.5
  (température acceptée, `effort` refusé), et la branche Sonnet reste correcte si on y revient.

### Effet attendu

| Mix central, 80 % vocal | Par message | 20 messages | 5 000 u. × 3/jour |
|---|---|---|---|
| Avant (SO = Sonnet 5) | 0,00868 $ | 0,174 $ (31 FDJ) | ~3 900 $/mois |
| **Après (SO = Haiku 4.5)** | **0,00447 $** | **0,089 $ (16 FDJ)** | **~2 014 $/mois** |

Coût par message divisé par ~1,9 ; le somali ne pèse plus que 65 % du coût au lieu de 80 %.
Pour descendre sous le seuil de 800 $/mois du dossier, il faudrait aussi passer l'arabe et le
somali sur Haiku 5.5 (~459 $/mois), au prix d'un somali calqué sur le français — non retenu.

### Contrepartie assumée
Haiku 4.5 reste meilleur en multilingue que Haiku 5.5 mais en dessous de Sonnet 5. La qualité
du somali va baisser. À surveiller sur les premiers retours d'usage réel.

### Fichiers touchés
- `amiin_api.py` : `MODEL_CLAUDE_SO`, son commentaire, `_sampling_kwargs`
- `usage.py` : en-tête (le surcoût du somali est désormais celui de Haiku 4.5, pas de Sonnet)
- `render.yaml` : `CLAUDE_MODEL_SO` documenté avec `CLAUDE_MODEL_AR`

### Tests
- `tests/test_usage.py` : 13 passés, 5 ignorés. `_model_for({"ai_language": "so"})` continue de
  renvoyer `MODEL_CLAUDE_SO` ; l'assertion sur `_sampling_kwargs("claude-haiku-4-5-20251001")`
  couvre désormais aussi le chemin du somali.
- Syntaxe de `amiin_api.py` et `usage.py` vérifiée, `render.yaml` relu par le parseur YAML.

### Reste à vérifier
- [ ] **Aucune mesure réelle n'existe en somali ni en arabe.** Les coûts AR et SO ci-dessus sont
      *modélisés* : profil de tokens mesuré en français, repricé aux tarifs réels, avec des
      facteurs estimés pour la tokenisation (arabe ×1,8 ; somali ×1,5) et le thinking de Sonnet
      (×1 de la sortie visible). Une campagne en somali et en arabe coûterait quelques dollars
      et remplacerait ces estimations par des chiffres réels.
- [ ] Qualité du somali rendu par Haiku 4.5 — à juger sur des réponses réelles.
- [ ] Le §9.3 du dossier de subvention (0,00025–0,001 $/requête, 112–450 $/mois) ne reflète
      ni le vocal ni le multilingue. À reprendre avant tout envoi du dossier.

---

## 2026-12-07 — Campagne de fidélité du somali : Haiku 4.5 est dominé, Haiku 5.5 suffit

### Pourquoi
L'entrée précédente passait le somali de Sonnet 5 à Haiku 4.5 sur un argument de coût seul,
en assumant une perte de qualité « à surveiller ». Elle notait aussi qu'aucune mesure réelle
n'existait en somali. Cette campagne la fournit. **Elle réfute l'arbitrage retenu** : Haiku 4.5
n'est pas un compromis entre Sonnet 5 et Haiku 5.5, il est moins bon que Haiku 5.5 sur tous
les axes mesurés *et* dix fois plus cher.

### Protocole
20 questions (`tests/simulation/questions_fidelite.json`), posées dans le vrai pipeline
(`run_server_rag.py` : Qdrant, Jina et Claude réels, RAG complet), historique vide à chaque
question, un serveur par modèle :

- somali sur **Haiku 5.5**, **Haiku 4.5** et **Sonnet 5** (20 questions chacun) ;
- français sur **Haiku 5.5**, **trois fois** (60 questions). Le 1er passage est la référence ;
  les 2e et 3e sont un **témoin** qui mesure le bruit de la méthode.

Notation (`noter_fidelite.py`) : chaque réponse somali est retraduite en français
littéralement, puis un juge note la fidélité des FAITS face à la référence française
(guichet, délai, pièces, montants), en ignorant le style. Notation absolue, volets mélangés,
aucun nom de modèle dans le prompt du juge. Le somali est en outre jugé sur le texte original.

**Le témoin français est la clé de lecture** : deux réponses du MÊME modèle à la MÊME
question en français ne se notent que **79/100**. 79 est donc le plafond atteignable, pas 100.

### Résultats

| Volet | Fidélité | % du plafond | Qualité du somali | Contradictions | Coût/message | Latence |
|---|---|---|---|---|---|---|
| FR Haiku 5.5 (témoin) | **79,0** | 100 % | — | 0,22/question | 0,000518 $ | 3,3 s |
| SO **Sonnet 5** | 53,4 | 68 % | 55,0 | 0,70/question | 0,014434 $ | 13,2 s |
| SO **Haiku 5.5** | 43,5 | 55 % | **60,8** | 0,80/question | **0,000560 $** | 5,7 s |
| SO **Haiku 4.5** | 41,2 | 52 % | 50,5 | 1,10/question | 0,005830 $ | 8,3 s |

Comparaisons appariées (même question, test de Wilcoxon) :

| Comparaison | Fidélité | p | Qualité du somali | p |
|---|---|---|---|---|
| Sonnet 5 − Haiku 4.5 | **+12,1** | **0,003** | +4,5 | 0,14 |
| Sonnet 5 − Haiku 5.5 | +9,7 | 0,069 | −4,7 | 0,16 |
| Haiku 5.5 − Haiku 4.5 | +2,5 | 0,22 | **+10,5** | **0,003** |

### Trois conclusions

**1. Haiku 4.5 est dominé par Haiku 5.5 pour le somali.** Fidélité équivalente (+2,5 pour
Haiku 5.5, non significatif), mais somali **significativement plus naturel** sur Haiku 5.5
(+10,5 ; p = 0,003), moins de contradictions (16 contre 22) et **dix fois moins cher**. Le
commentaire de `MODEL_CLAUDE_SO` supposait l'inverse : que Haiku produirait un somali calqué
sur le français, et qu'il fallait au moins Haiku 4.5. C'est faux pour Haiku 5.5.

**2. Sonnet 5 est réellement plus fidèle**, mais il coûte 26 fois Haiku 5.5, répond en 13,2 s
au lieu de 5,7 s, et son somali n'est **pas** jugé meilleur que celui de Haiku 5.5. Le gain est
sur le fond (+9,7, p = 0,069 — limite avec n = 20), pas sur la langue.

**3. Le gros du problème n'est pas le modèle, c'est la recherche documentaire.** Les trois
volets somali ne retrouvent que **40 %** des sources de la référence, là où deux passages
français en partagent **90 à 100 %**. Le handicap est identique pour les trois modèles, donc la
comparaison entre eux reste juste — mais il explique l'essentiel de l'écart avec le français.

### Diagnostic de la recherche (hypothèse réfutée, puis cause réelle)
Première hypothèse : `_rag_pipeline` cherche aussi avec l'embedding de la question BRUTE
(ligne « direct_embedding »), donc en somali ; ces résultats pollueraient le top-4.
Vérifié sur l'endpoint `/v1/campagne/recherche` (coût : 0,000066 $) :

- une question somali brute ne ramène que **2 %** des documents de la question française, et
  ramène du hors-sujet caractéristique (« Afars - Culture », « Somali - Dialectologie »,
  « Gadabuursi ») : l'embedding s'accroche à la langue et à l'ethnie, pas au sujet ;
- **mais** ces chunks ont des distances bien plus mauvaises (0,59 à 0,76 contre 0,21 à 0,46) :
  sur 24 examinés, **0** se classe devant le 4e bon document français. Le tri par distance
  protège le top-4. **L'hypothèse est donc fausse.**

Cause réelle : `EXPAND_PROMPT` traduit la question en 3 variantes françaises, et ces variantes
issues du somali s'écartent plus de la question française d'origine que ses propres variantes.
L'écart de sources vient de la **traduction de la requête**, pas de la fusion des résultats.
La recherche directe en somali, elle, ne nuit pas — mais elle ne sert à rien non plus.

### Exemple (Q13, « taux de l'impôt sur les salaires »)
La référence française dit prudemment ne pas connaître le taux exact et renvoie au Code
général des impôts. Haiku 4.5 en somali (fidélité 10/100) invente des taux précis
(« CNSS 8 % + 1,5 %, impôt progressif 0–35 % »), cite le Code du travail au lieu du Code des
impôts, et confond cotisations sociales et impôt. Haiku 5.5 (35/100) invente aussi des
tranches, mais sans chiffres faux. **Le risque n'est pas la langue, c'est l'invention
d'autorité quand la base ne contient pas la réponse.**

### Recommandation
Mettre le somali sur **Haiku 5.5** (`CLAUDE_MODEL_SO=claude-haiku-5-5`, ou retirer la
surcharge) : meilleure qualité de somali, fidélité égale, dix fois moins cher et 2,6 s plus
rapide que Haiku 4.5 — **aucune contrepartie mesurée**. Au mix de langues estimé, le coût
par message tombe à ~0,00102 $, soit ~459 $/mois à 5 000 utilisateurs : sous le seuil de
800 $/mois du plan de financement, qui redevient tenable.

Sonnet 5 reste l'option « qualité » si le somali devient un argument commercial, mais
26 fois le prix pour +9,7 points de fidélité, et 13 s de latence : à ne retenir que mesuré
contre le gain d'usage réel. **Décision laissée au propriétaire : le code reste sur
Haiku 4.5 tant qu'il n'a pas tranché.**

### Ce qui change dans le code
- `tests/simulation/questions_fidelite.json` : les 20 questions, en somali et en français.
- `tests/simulation/run_fidelite_langue.py` : un volet = une langue + un modèle. Vérifie sur
  `/v1/campagne/config` que le modèle **réellement chargé** est celui attendu avant de
  dépenser quoi que ce soit ; historique vide par question ; plafond en dollars ; garde les
  usages bruts pour rechiffrer sans rappeler l'API.
- `tests/simulation/noter_fidelite.py` : retraduction, juge, témoin français, synthèse.
- `tests/simulation/run_server_rag.py` : `/v1/campagne/config` expose maintenant `model_so`,
  `model_ar` et `model_expand`. Sans cela, un volet pouvait mesurer le mauvais modèle sans
  que rien ne le signale.
- `tests/simulation/cache_campaign_lib.py` : **correction d'un défaut de mesure.** `PRIX` ne
  contenait que Haiku 5.5 et `cout_usage` retombait silencieusement sur ce tarif pour tout
  autre modèle — le volet Sonnet 5 aurait été chiffré **vingt fois trop bas**. La table
  couvre les quatre modèles, la recherche se fait par préfixe (le somali tourne sur
  « claude-haiku-4-5-20251001 »), et un modèle inconnu prend désormais le tarif le plus
  **cher**, jamais le moins cher.
- `tests/test_cache_campaign.py` : 3 tests ajoutés — `PRIX` identique à `MODEL_PRICES` de
  `usage.py`, modèle inconnu facturé cher, nom de modèle daté reconnu. **39 tests passent.**

### Résultats conservés
`docs/campagne_fidelite_2026-12-07/` : les 6 volets (questions, réponses, sources, usages
bruts) et `notation.json` (retraductions, notes détaillées, synthèse).
Coût total de la campagne : **1,4480 $** (0,448 $ de pipeline, 1,000 $ de notation,
0,0001 $ de sondes).

### Limites
- **n = 20** : l'écart Sonnet 5 / Haiku 5.5 (p = 0,069) n'est pas établi au seuil de 5 %.
  Celui sur la qualité du somali entre Haiku 5.5 et Haiku 4.5 l'est (p = 0,003).
- **Le juge et le traducteur sont Sonnet 5**, qui est aussi l'un des candidats. Le jugement est
  aveugle au modèle, et Sonnet 5 est noté *moins* bon que Haiku 5.5 sur la qualité du somali
  — ce qui plaide contre un biais en sa faveur. Un juge humain somalophone reste préférable.
- Les 20 questions somalies sont de ma rédaction, pas d'usagers réels.
- L'arabe n'est pas testé. Mesuré à 0,00583 $/message sur Haiku 4.5 (identique au somali,
  même modèle), sa fidélité reste inconnue : même protocole à refaire, ~0,5 $.

### Reste à vérifier
- [ ] **Décider du modèle du somali** : Haiku 5.5 (recommandé) ou Sonnet 5. Le code est
      actuellement sur Haiku 4.5, que la mesure écarte.
- [ ] Reprendre le §9.3 du dossier de subvention : ni le vocal ni le multilingue n'y figurent.
- [ ] Améliorer la recherche pour les questions non françaises (40 % des sources seulement).
      Piste la moins coûteuse : faire porter la recherche directe sur la variante française
      plutôt que sur la question brute, qui ne contribue jamais au top-4.
- [ ] Même campagne en arabe.
- [ ] Faire relire quelques réponses somalies par un locuteur natif : le juge automatique
      note la qualité du somali à 50-61/100 pour les trois modèles, ce qui mérite un avis humain.

---

## 2026-12-07 — Somali sur Haiku 5.5 : la mesure appliquée

### Pourquoi
Suite directe de la campagne de fidélité ci-dessus. Décision du propriétaire après lecture
des résultats : mettre le somali sur Haiku 5.5.

Les deux entrées du jour ont donc changé `MODEL_CLAUDE_SO` deux fois. Le détour par Haiku 4.5
venait d'un raisonnement de coût posé sur une supposition de qualité **non vérifiée** (celle
du commentaire d'origine : « Haiku produit un somali calqué sur le français »). La mesure a
tranché : la supposition était vraie de Haiku 4.5, fausse de Haiku 5.5.

### Ce qui change
- `MODEL_CLAUDE_SO` : `claude-haiku-4-5-20251001` → **`claude-haiku-5-5`** (variable
  `CLAUDE_MODEL_SO` toujours réglable sur Render).
- Son commentaire ne porte plus une supposition mais les chiffres de la campagne, avec le
  chemin des résultats et la contrepartie de Sonnet 5 si on y revient.
- `_sampling_kwargs` : le somali suit désormais la branche `claude-haiku-5` (thinking coupé,
  effort bas, pas de température). C'est exactement le chemin sous lequel il a été mesuré —
  le volet « SO Haiku 5.5 » tournait avec `CLAUDE_MODEL_SO=claude-haiku-5-5`, donc les
  résultats décrivent la configuration qui part en production, pas une approximation.
- L'**arabe reste sur Haiku 4.5** : il n'a pas été mesuré. Les commentaires le disent
  explicitement, au lieu du « tant que Haiku 5.5 n'y a pas été évalué » sans suite.
- `usage.py` : le somali ne coûte plus que 7 % de plus que le français
  (0,000560 $ contre 0,000518 $ par message, mesuré).
- `render.yaml` : `CLAUDE_MODEL_SO` et `CLAUDE_MODEL_AR` documentés séparément, avec leurs
  valeurs par défaut distinctes.

### Effet sur le coût

| Mix central, 80 % vocal | Par message | 20 messages | 5 000 u. × 3/jour |
|---|---|---|---|
| SO = Sonnet 5 (avant ce jour) | 0,00868 $ | 0,174 $ (31 FDJ) | ~3 900 $/mois |
| SO = Haiku 4.5 (étape intermédiaire) | 0,00447 $ | 0,089 $ (16 FDJ) | ~2 014 $/mois |
| **SO = Haiku 5.5 (retenu)** | **0,00102 $** | **0,020 $ (3,6 FDJ)** | **~459 $/mois** |

Le coût par message est divisé par **8,5** par rapport à Sonnet 5, et repasse **sous le seuil
de 800 $/mois** inscrit au §9.3 du dossier de subvention — sans la perte de qualité que
l'étape Haiku 4.5 faisait craindre, puisque la mesure donne Haiku 5.5 **meilleur** en somali
que Haiku 4.5. Il ne reste que l'arabe au tarif ×10, soit 15 % du trafic estimé.

### Garde-fou
`test_somali_sur_haiku_5_5` dans `tests/test_usage.py` verrouille les trois faits que la
campagne a établis : `MODEL_CLAUDE_SO == "claude-haiku-5-5"`, le somali prend le même chemin
d'échantillonnage que le français, et l'arabe reste sur Haiku 4.5. Un retour silencieux vers
Haiku 4.5 ou Sonnet 5 — par édition du code, pas par la variable Render, qui reste le levier
prévu — fait désormais échouer les tests au lieu de passer inaperçu.

### Tests
`tests/test_usage.py` et `tests/test_cache_campaign.py` : **53 passés, 5 ignorés**.
Syntaxe de `amiin_api.py` et `usage.py` vérifiée, `render.yaml` relu par le parseur YAML.

### Reste à vérifier
- [ ] **Mise en service** : `CLAUDE_MODEL_SO` n'a pas besoin d'être créée sur Render, le
      défaut du code suffit. En revanche, **si une variable `CLAUDE_MODEL_SO` a été ajoutée
      à la main entre-temps, elle écrase ce défaut** : vérifier qu'elle est absente ou
      qu'elle vaut `claude-haiku-5-5`.
- [ ] Qualité du somali en production sur les premiers usages réels. Le juge automatique
      note les trois modèles entre 50 et 61/100 sur la naturalité du somali : même le meilleur
      n'est pas excellent, un avis de locuteur natif reste à prendre.
- [ ] Campagne de fidélité en **arabe** (~0,5 $) : c'est la dernière langue qui paie le
      tarif ×10 sur une supposition, exactement la situation que le somali vient de quitter.
- [ ] Recherche documentaire des questions non françaises (40 % des sources seulement) —
      c'est désormais le premier poste de perte de qualité, devant le choix du modèle.

---

## 2026-12-09 — Saisie du chat bornée, notes de réunion, mise en page des notes, thème Lacté

Cinq corrections signalées à l'usage.

### 1. Barre de saisie du chat : scroll et longueur bornée

Le champ était en `maxLines: null` : un texte long faisait grandir la pilule sans limite,
le micro et le bouton d'envoi sortaient de l'écran et le message devenait impossible à
envoyer. Le champ est désormais borné à **5 lignes** (`_inputMaxLines`), puis il défile sur
lui-même comme dans WhatsApp, en gardant le curseur visible ; `scrollPadding` laisse 120 px
au-dessus du clavier pour que la ligne en cours ne passe jamais dessous.

Longueur : la limite de 1 000 caractères du champ existait déjà mais coupait en silence.
Elle est maintenant nommée (`_maxInputChars`), le compteur apparaît à partir de 800, et un
collage trop long **prévient** l'utilisateur (`_TruncationNotifier`, un avertissement toutes
les trois secondes au plus). `_sanitizeOutgoing` applique le plafond une seconde fois à
l'envoi — la dictée et les questions suggérées ne passent pas par les formateurs du champ —
et réduit les lignes vides en série, qui servent à noyer une consigne au milieu d'un bloc
collé.

Côté serveur, `MAX_MESSAGE_CHARS` passe de **4 000 à 2 000** caractères : c'est la vraie
frontière, celle qui vaut aussi pour un client modifié qui enlèverait la limite du champ.
2 000 laisse le double de la limite de l'app, donc de la marge à une dictée longue.

### 2. Thème Lacté : noir sur noir dans Mon profil

Dans Lacté, `ink` et `primary` sont le **même** noir (#1C1C1E) : un `TextStyles.screenTitle`
— qui fixe la couleur à `ink` — posé dans un `FilledButton` donnait un libellé noir sur un
bouton noir. C'était le cas du bouton « Enregistrer » de Réglages › Mon profil.

Les autres emplois ont été audités un par un : tous les `*AccentDark` servent de couleur de
**texte sur fond clair** (tags, pastilles, cartes de note), les boutons pleins du thème
passent `Colors.white` ou `onAccent`, les segments sélectionnés aussi. Le bouton du profil
était le seul cas. Pour éviter la récidive, `TextStyles.onAccent` est ajouté à
`typography.dart` : c'est le style à utiliser pour **tout** texte posé sur un fond accentué,
et son commentaire explique pourquoi les autres styles ne conviennent pas là.

### 3. Note de réunion (nouveau type de note, créé par le chat seul)

Nouvel outil **`create_meeting_note`** : Amiin produit un guide de préparation, pas un
récapitulatif. Il exige `subject` **et** `role` ; sans le rôle, le prompt lui impose de le
demander en une phrase plutôt que d'appeler l'outil — celui qui préside ne prépare pas la
même chose que celui qui rapporte. Le champ `content` suit un plan fixe :
`## Objet`, `## Ce qui est déjà fait`, `## Ce qui reste à faire`, `## Votre rôle`,
`## À préparer`, `## Questions à poser`, `## Repères utiles` — 2 à 4 puces par section,
300 mots au total. « Repères utiles » est la part base de connaissances (montants, délais,
articles) et disparaît plutôt que de se remplir de généralités. La réponse affichée dans le
chat, elle, reste de 3-4 phrases : la règle de style précise désormais qu'elle ne vaut que
pour le texte à l'écran, pas pour ce qu'Amiin écrit *dans* un outil.

Côté app : `AmiinNote` gagne `noteType`, `meetingSubject` et `meetingRole` (les notes
enregistrées avant aujourd'hui se relisent comme `standard`), `NoteKind` nomme les deux
natures, et l'écran de création manuelle ne propose pas « réunion » — seul le chat la crée.

### 4. Mise en page des notes

Le corps d'une note était affiché en `Text` brut : le markdown qu'Amiin écrit (titres de
section, puces, gras, références) s'affichait avec ses marqueurs, tout du même gris.
Nouveau `widgets/note_body.dart`, partagé par les trois endroits qui montrent une note :

- `noteMarkdownStyleSheet` — hiérarchie nette, sections en petites capitales turquoise,
  puces à l'accent, citations à filet gauche, mono pour les références, tableaux encadrés ;
- `NoteBody` — le corps rendu et sélectionnable, liens ouvrables ;
- `notePreview` — le markdown retiré pour les aperçus de carte (le libellé des liens est
  conservé, les blocs de code et les images sautent).

L'écran de détail gagne un bandeau de tête (pastille « NOTE DE RÉUNION » ou « RÉDIGÉE PAR
AMIIN », titre plus affirmé, rôle tenu, date, tags, filet de séparation). Les cartes de la
liste passent d'un pavé uniforme à une vignette par nature, un titre sur deux lignes, un
aperçu propre et une ligne de pied date + tags. La carte du chat dit « Note de réunion
prête » avec son icône.

### 5. e-gouv n'est plus cité

Les 432 fiches de démarches officielles sont indexées avec la source `egouv.dj`. Leur
**contenu reste utilisé** pour répondre, mais le nom n'apparaît plus : `_display_source` le
remplace par « Administration djiboutienne » dans `build_context` — donc avant d'atteindre
le modèle — et dans la liste de sources renvoyée à l'app. Le prompt interdit en plus de
citer « e-gouv », « egouv.dj » ou le portail, pour les extraits où le nom figure dans le
corps du texte, et demande d'attribuer l'information à l'administration qui délivre la
démarche. Le catalogue de l'app et les identifiants `egouv_…` sont inchangés.

### Ordre de déploiement — interrupteur `MEETING_NOTE_TOOL`

L'app n'envoie pas sa version : le serveur ne peut pas savoir s'il parle à un téléphone à
jour. Un APK d'avant aujourd'hui ne connaît pas `create_meeting_note` — son `switch`
l'ignore en silence : **aucune note créée**, et la bulle affiche le nom brut de l'outil.
D'où `MEETING_NOTE_TOOL` : à `off`, l'outil **et** son plan quittent la requête ; le point
de cache des outils est reposé sur le dernier outil restant. Par défaut : `on`.

Donc : si le serveur part plusieurs jours avant que l'APK n'arrive sur les téléphones,
mettre `MEETING_NOTE_TOOL=off` sur Render, puis la supprimer quand l'app est en place. Si
les deux partent ensemble, il n'y a rien à faire. Le masquage d'e-gouv et le plafond des
messages ne dépendent pas de ce réglage : ils s'appliquent toujours.

### Fichiers touchés

Backend : `amiin_api.py` (outil `create_meeting_note`, plan imposé, règle « SOURCES »,
`_SOURCE_ALIASES` / `_display_source`, `MAX_MESSAGE_CHARS`, `MEETING_NOTE_TOOL`),
`render.yaml`.
App : `screens/chat/chat_screen.dart`, `services/chat_controller.dart`,
`services/notes_service.dart`, `screens/notes/notes_screen.dart`,
`screens/notes/note_detail_screen.dart`, `widgets/note_body.dart` (nouveau),
`widgets/chat_note_card.dart`, `theme/typography.dart`,
`screens/settings/settings_profile_screen.dart`.
Tests : `tests/test_api.py` (4 ajouts), `amiin_app_flutter/test/notes_test.dart` (nouveau).

### Tests
Backend : **143 passés, 21 ignorés**. App : `flutter analyze` sans erreur (10 remarques
préexistantes), `flutter test` **96 passés**.

### Reste à vérifier
- [ ] Sur le téléphone : taper un long message dans le chat — le champ s'arrête à 5 lignes,
      le texte défile, le curseur reste visible, le bouton d'envoi reste atteignable ; coller
      un texte de plusieurs pages affiche l'avertissement.
- [ ] Thème Lacté : le bouton « Enregistrer » de Mon profil est lisible. Parcourir les autres
      écrans en Lacté au cas où un bouton aurait échappé à l'audit.
- [ ] Demander à Amiin de préparer une réunion : il doit demander le rôle s'il ne l'a pas,
      puis produire une note qui suit le plan, avec les sections rendues en petites capitales.
- [ ] Vérifier sur quelques réponses de démarches qu'« e-gouv » n'apparaît plus, ni dans le
      texte, ni dans les sources.

## 2026-12-09 — Comparaison Jina v3 / Voyage 4 sur une copie de la base

**Pourquoi** : Jina est jugé trop limité (quotas). Voyage 4 offre 200 M jetons gratuits par
modèle et des vecteurs compatibles dans toute la famille 4 (documents en `large`, questions
dans n'importe quel modèle 4).

**Ce qui a été fait** (production intacte : ni `amiin_api.py`, ni `djibouti_knowledge`) :
- `embeddings.py` : appels Jina et Voyage en un seul endroit. Clé Atlas → hôte
  `https://ai.mongodb.com/v1/embeddings` (défaut) ; `VOYAGE_API_URL` pour une clé de l'ancien
  tableau de bord Voyage.
- `tools/construire_collection_voyage.py` : copie `djibouti_knowledge_voyage4` (mêmes
  identifiants et payloads, vecteurs `voyage-4-large` en mode document, 1024 dims, cosinus,
  mêmes index). 9 051 fiches, **4 477 030 jetons**, 14 min, dans le quota gratuit.
  Manifeste : `docs/collection_djibouti_knowledge_voyage4.json`.
- `tests/rag_eval/score.py --embeddings voyage [--modele-question …]` : même pipeline de
  production, seul l'embedding change ; refuse un modèle sur la mauvaise collection et une
  collection sans index plein texte ; mesure la latence d'embedding.
- `tests/test_embeddings_voyage.py` : 15 tests hors réseau.
- Compte Atlas : moyen de paiement ajouté, collecte « Help Improve Voyage AI Models » sur Off.

**Résultats** (219 questions, sans reformulation, même jour) —
`tests/rag_eval/resultats/ab_2026-12-09_*.json` :

| Questions avec | Retenues | Pool 30 | Introuvables | Latence p50 / p95 (depuis le PC) |
|---|---:|---:|---:|---|
| Jina v3 (production) | 95,0 % | 95,4 % | 10 | 0,74 s / 1,22 s |
| **voyage-4-large** | **97,7 %** | **98,2 %** | **4** | 1,26 s / 2,05 s |
| voyage-4-lite | 93,2 % | 95,9 % | 9 | 1,22 s / 2,08 s |

- `voyage-4-large` contre Jina : 8 questions gagnées, 2 perdues (`onead-02`, `code-04`).
  `mal_ecrites` 77,8 → 100 %, `sujet_dans_le_titre` 83,3 → 100 %. Test de signe sur 10
  bascules : p ≈ 0,11, pas significatif au seuil de 5 % à lui seul.
- Avec Voyage, un seuil de pertinence apparaît (bonnes p95 0,600 < hors-sujet p05 0,631 →
  0,615), absent avec Jina. Seulement 16 distances hors-sujet : à confirmer.
- `voyage-4-lite` pour les questions : moins bon que Jina et pas plus rapide → écarté.
- Langues (8 questions so/ar) : 62,5 % pour Jina comme pour `large` sans reformulation.

**Reste à vérifier avant toute bascule** :
- [ ] Relevé `--reformulation` des deux bras (fidèle à la production).
- [ ] Latence mesurée depuis Render, pas depuis le PC (réseau Fortinet).
- [ ] Recalibrer le seuil annuaire `distance <= 1.4` (`amiin_api.py`) pour Voyage.
- [ ] Faire passer tous les scripts d'ingestion par `embeddings.py` avant de basculer, sinon
      des vecteurs Jina finiraient dans une collection Voyage.

## 2026-12-10 — Bascule vers Voyage 4 large, Jina gardé en sauvegarde

**Pourquoi** : la comparaison du 09/12 (ci-dessus) et la vérification avec reformulation
(ci-dessous) donnent Voyage au moins égal à Jina, nettement meilleur dans le pool ; surtout,
il ne restait que **1,8 M jetons** sur la clé Jina, ce qui interdisait tout nouveau lot
(le Journal officiel depuis l'indépendance en demande ~9 M).

### Vérifications faites avant la bascule
- **Relevé avec reformulation** (conditions de production, 219 questions) —
  `tests/rag_eval/resultats/ab_2026-12-09_{jina,voyage-4-large}_reform.json` :

  | | Retenues | Pool 30 | Rang moyen | Introuvables | Latence p50 / p95 (PC) |
  |---|---:|---:|---:|---:|---|
  | Jina v3 | 97,3 % | 95,4 % | 1,7 | 10 | 0,78 s / 1,07 s |
  | **voyage-4-large** | **97,7 %** | **98,2 %** | **1,5** | **4** | 1,20 s / 2,11 s |

  La reformulation comble l'essentiel de l'écart sur les fiches retenues (+0,4 point) ;
  le pool garde +2,8 points. 6 gagnées (`onead-07`, `onead-09`, `code-03`, `ann-07`,
  `titre-07`, `titre-11`), 5 perdues (`cnss-13`, `onead-02`, `trans-13`, `code-04`,
  `mal-03`) — dont deux, `onead-02` et `trans-13`, ramènent pourtant la bonne fiche
  (« Abonnement ONEAD », « Direction des Mines… ») : attentes trop étroites, à revoir.
  Langues so/ar : 100 % des deux côtés. **Le seuil de pertinence vu sans reformulation
  disparaît avec elle** (bonnes p95 0,600, hors-sujet p05 0,298) : il reste abandonné.
- **Ingestion** : tous les scripts qui écrivent dans la base passent par `embeddings.py`
  (`lot_commun.py`, les 7 `scraper_*.py` et `indexer_*.py` qui vectorisent, `tools/normaliser_base.py`,
  `tools/ajouter_titre_au_texte.py`) ; collection et modèle viennent de
  `embeddings.collection_active()` / `vectoriser()`. Plus aucun appel direct à `api.jina.ai`
  hors d'`embeddings.py`. Les sauvegardes avant écriture visent la collection active.
- **Seuil annuaire** : `distance <= 1.4` (aucun filtre réel) devient `ANNUAIRE_DISTANCE_MAX`,
  0,85 avec Voyage (1,4 conservé pour Jina). Mesuré sur 40 recherches réelles (dont somali et
  arabe) et 10 hors sujet (`tools/mesurer_seuil_annuaire.py`,
  `tests/rag_eval/resultats/seuil_annuaire_voyage_2026-12-10.json`) : pire résultat légitime
  0,836, donc 0,85 garde 100 % des résultats utiles et retire 19 % des résultats hors sujet.
  Aucun seuil ne sépare une recherche hors sujet d'une vraie (meilleurs résultats 0,641 contre
  0,743) : le seuil coupe la traîne, il ne détecte pas l'absence de réponse.
- **Latence depuis Render** : impossible à mesurer d'ici (pas d'accès au tableau de bord ni de
  clé Voyage sur Render). `/v1/chat/health` renvoie désormais `embed_provider`, `collection`
  et `embed_latency_ms` (p50/p95 des 200 derniers appels vus par le serveur) : la mesure se
  lit après le déploiement, sans rien ajouter.

### Ce qui change dans le code
- `embeddings.py` : `fournisseur_actif()` (Voyage dès que `VOYAGE_API_KEY` existe, sinon Jina ;
  `EMBEDDINGS_PROVIDER` force), `collection_active()` (voyage → `djibouti_knowledge_voyage4`,
  jina → `djibouti_knowledge` ; refuse une collection incompatible), `vectoriser()` (lots
  découpés ici, ordre garanti).
- `amiin_api.py` : `_embed_batch()` remplace `_jina_embed_batch()` (2 essais, 15 s), clé
  `embed_api_key`, `EMBED_PROVIDER` / `EMBED_MODEL` / `QDRANT_COLLECTION` lus d'`embeddings.py`,
  latences exposées par `/health`, seuil annuaire réglable.
- `usage.py` : tarif d'embedding selon le fournisseur (0,12 $/M Voyage, 0,05 $/M Jina ;
  `EMBED_USD_PER_MILLION` force). La colonne `jina_tokens` compte désormais les jetons
  d'embedding quel que soit le fournisseur.
- `Dockerfile` : copie `embeddings.py` (sans lui, l'API ne démarrerait pas sur Render).
- `render.yaml` : `VOYAGE_API_KEY` ajoutée, `EMBEDDINGS_PROVIDER` et `ANNUAIRE_DISTANCE_MAX`
  documentées.
- `tests/rag_eval/score.py` : impose le fournisseur du bras mesuré à l'API au lieu de remplacer
  sa fonction d'embedding.
- Nouveaux : `tools/synchroniser_sauvegarde_jina.py` (remet la collection Jina au niveau de la
  collection active), `tools/mesurer_seuil_annuaire.py`, 10 tests dans
  `tests/test_embeddings_voyage.py`. Suite complète : **280 passés, 21 ignorés**.
- Vérifié de bout en bout en local : `run_pipeline` répond juste avec Voyage
  (`voyage-4-large` sur `djibouti_knowledge_voyage4`, 9 051 fiches) **et** avec
  `EMBEDDINGS_PROVIDER=jina` (repli sur `djibouti_knowledge`).

### Sauvegardes
- `_backups_qdrant/djibouti_knowledge_2026-12-09_2336.jsonl.gz` : collection Jina complète
  (vecteurs + payloads), état d'avant bascule.
- `_backups_qdrant/djibouti_knowledge_voyage4_2026-12-09_2343.jsonl.gz` : collection Voyage,
  même contenu (9 051 fiches), avant tout ajout.
- La collection Jina `djibouti_knowledge` reste **intacte sur Qdrant** : `synchroniser_sauvegarde_jina.py`
  constate 0 écart le 10/12 à 0 h.

### Mise en production (à faire par toi — aucun accès Render ici)
1. Render → amiin → Environment : ajouter `VOYAGE_API_KEY` (la clé Atlas du `.env`).
   Garder `JINA_API_KEY`.
2. Déployer la branche qui contient ce travail.
3. Vérifier `GET /v1/chat/health` : `embed_provider: "voyage"`,
   `collection: "djibouti_knowledge_voyage4"`. Après quelques questions, lire
   `embed_latency_ms` (la mesure de latence depuis Render).

### Retour arrière
- **Immédiat, sans redéployer** : Render → `EMBEDDINGS_PROVIDER=jina`. L'API repart sur Jina
  et `djibouti_knowledge`, telle qu'avant la bascule.
- Si des fiches ont été ajoutées à la collection Voyage depuis la bascule, elles manquent à
  la sauvegarde Jina : `python tools/synchroniser_sauvegarde_jina.py` (constat) puis
  `--appliquer` (revectorise en Jina ce qui manque, retire ce qui a disparu). ⚠ Le fonds du
  Journal officiel (~9 M jetons, ci-dessous) dépasse le quota Jina restant : en cas de retour à
  Jina, l'API repartirait sans lui.
- Restaurer un fichier : `python tools/qdrant_backup.py restore <fichier> --collection <nom> --force`.

## 2026-12-10 — Journal officiel depuis l'indépendance indexé (collection Voyage)

**Quoi** : `tools/ingerer_journal_officiel.py` indexe la moisson du JO (`data_jo/textes.jsonl`)
depuis le 27/06/1977 dans `djibouti_knowledge_voyage4`, sous `theme=jo_fonds`.
**21 575 fiches** issues de **10 081 textes**, **9 695 586 jetons Voyage** (quota gratuit),
28 min. Base Voyage : 9 051 → **30 626 fiches**. Sauvegarde avant écriture :
`_backups_qdrant/djibouti_knowledge_voyage4_2026-12-09_2356.jsonl.gz`.
Journal d'ingestion : `data_jo/fonds_ingestion.log` ; rapport : `data_jo/fonds_rapport.json`.

**Sélection** (règles du journal RAG appliquées) :
- année = celle du **numéro** du texte, pas la date de parution (concordantes dans 69 % des cas
  seulement) ; numéro à deux chiffres → siècle le plus proche de la parution (« 45-… » = 1945) ;
  46 316 textes antérieurs à l'indépendance ou sans date exploitable ;
- écartés : 379 textes déjà en base par un lot thématique (même URL), 384 quasi vides
  (< 200 caractères), 1 054 actes individuels (carrière des agents, bourses, naturalisations,
  mises en mission, bureaux de vote : des noms de particuliers, aucune question d'usager),
  12 codes déjà en base dans leur version consolidée (Code du travail 2006, Code de la famille
  2002, Code minier 1994 et 2016, Code de la route 1980, loi de 1986 sur les sociétés
  commerciales remplacée par le Code de commerce…). Les lois qui **modifient** un code restent.
- répartition : 1977-79 1 320 textes, 1980-89 1 846, 1990-99 1 406, 2000-09 1 690,
  2010-19 2 045, 2020-26 1 911.

**Mesure, et correction indispensable** (219 questions, Voyage, reformulation) :

| Réglage | Retenues | Pool 30 | Places prises par le JO |
|---|---:|---:|---:|
| Avant le JO | 97,7 % | 98,2 % | — |
| JO à égalité | **94,1 %** | 97,3 % | 174 / 876 (20 %) |
| Pénalité 0,05 | 97,3 % | 97,7 % | 31 |
| **Pénalité 0,10 (retenue)** | **97,7 %** | 97,7 % | 1 |
| Pénalité 0,20 | 97,3 % | 97,7 % | 1 |

À égalité, le JO évinçait les fiches rédigées au profit de textes anciens (décrets
d'attributions de 2011 à 2021 devant celui de 2026, aménagement de 1997 du Code du travail de
1952, un arrêté 2026-105 sur une expropriation devant le décret 2026-105 des attributions).
`amiin_api._search_with_embedding` fait désormais deux recherches en un aller-retour
(`search_batch`) — fiches rédigées / fonds du JO — et ajoute `PENALITE_JO` (0,10 par défaut,
réglable sur Render) à la distance des fiches du JO. Contrôle sur 10 questions dont seul le JO
a la réponse (sûreté nucléaire, objets spatiaux, PPP, aviation civile, affaires maritimes,
système de paiement…) : le JO en sert **7** à 0,10 (9 à 0, 2 à 0,20), les 3 autres trouvent leur
réponse dans des fiches déjà en base. `PENALITE_JO=0` revient à la recherche d'avant.
Les deux pertes restantes à 0,10 (`edd-01`, `soc-03`) ne viennent pas du JO : non-déterminisme
de la reformulation Haiku (fiches retenues sans aucune fiche JO). Rapports :
`tests/rag_eval/resultats/ab_2026-12-10_*.json`. Test ajouté. Suite : **298 passés**.

**Retour arrière** : `python tools/ingerer_journal_officiel.py --retirer` retire les 21 575
fiches `jo_fonds` (aucune autre n'est touchée) ; ou `PENALITE_JO=5` les rend invisibles sans
rien effacer. Le fonds n'est **pas** dans la sauvegarde Jina (quota Jina insuffisant).

**Correctif du même jour** : la refonte 2008 du Code général des impôts (loi 42/AN/08, écrite
« Code Générale » au JO) avait échappé au filtre des codes déjà en base : ses **223 fiches**
ont été retirées (doublon d'une version ancienne du CGI consolidé), filtre corrigé et testé.
Fonds du JO : **21 352 fiches**, base Voyage : **30 403 fiches**.

**Textes périmés remarqués sur la base Voyage** (`tools/detecter_textes_perimes.py --ecrire`,
après sauvegarde `_backups_qdrant/djibouti_knowledge_voyage4_2026-12-10_*.jsonl.gz`) :
**120 textes, 697 fiches** (2,3 % de la base) contre 12 textes / 66 fiches avant le JO —
66 textes `modifie`, 43 `remplace_tacitement` (tarifs, prix des hydrocarbures, eau…),
11 `abroge`. Seuls `statut_juridique` et `perime_par` sont posés ; constat complet (identifiants
compris, pour défaire) : `tests/rag_eval/resultats/textes_perimes_2026-12-10_voyage_applique.json`.
Toujours à relire à la main : décret 78-065 (logements administratifs, 9 fiches) et décret
2008-0103 (CNDH, 8 fiches). La collection Jina garde ses 66 marques du 09/12.

**Reste à faire** :
- [ ] Les questions du jeu d'évaluation ne visent que des fiches rédigées : ajouter un lot de
      questions dont seul le JO a la réponse, pour suivre ce que le JO apporte.

## 2026-12-10 — 100 questions pratiques : le JO ne noie pas la base

`tests/rag_eval/questions_pratiques.json` : 100 questions d'usager (électricité, eau, CNSS, état
civil, justice, social, santé, véhicules, foncier, entreprise, éducation…), fiches attendues
toujours rédigées, jamais le JO. Même pipeline que la production (Voyage, reformulation) :

| Réglage | Retenues | Pool 30 | Places JO (sur 400) | Questions touchées |
|---|---:|---:|---:|---:|
| JO invisible (`PENALITE_JO=5`) | 97 % | 100 % | 0 | 0 |
| **Production (`0,10`)** | **98 %** | 100 % | **3** | **1** |
| JO à égalité (`0`) | 94 % | 100 % | 56 | 29 |

En production, le JO ne fait perdre aucune question et en fait gagner une (`prat-091`, crédit
jeunes). Sans pénalité, il en ferait perdre 4 (kWh, NNI, autorisation de travail, étude
d'impact) : la pénalité est indispensable. Deux ratés communs aux trois réglages viennent
d'attendus trop étroits, pas du JO (`prat-055` reçoit le Code de la route réglementaire,
`prat-070` une fiche « Immatriculation au RC » sans thème).
Commande : `python tests/rag_eval/score.py --questions tests/rag_eval/questions_pratiques.json
--reformulation --embeddings voyage --penalite-jo 0.10`.

**Questions courtes** (`prat-101` à `prat-200`, lot `pratique_court` : mots-clés, familier, sans
verbe), deux passages par réglage pour mesurer le bruit de la reformulation :

| Réglage | Passage 1 | Passage 2 | Ratées où une fiche JO est retenue |
|---|---:|---:|---|
| JO invisible (`5`) | 97 % | 95 % | — |
| **Production (`0,10`)** | 90 % | **95 %** | `prat-132` seulement |
| JO à égalité (`0`) | 88 % | — | 47 questions touchées, 82 places |

Le bruit de la reformulation Haiku sur les questions courtes atteint ±5 points d'un passage à
l'autre : l'écart du premier passage (90 %) n'est pas dû au JO (6 des 7 pertes sans aucune fiche
JO). Au second passage, production = JO invisible. Seule `prat-132` (« NNI ? ») voit le JO
retenu, et la bonne fiche y est quand même en tête (fiche e-gouv sans thème : attendu à revoir).
Faiblesses de la base révélées, indépendantes du JO : « EDD chiffres clés », « crédit jeunes »,
« prêt fded », « contrôle technique » trop court pour être reformulé utilement.

## 2026-12-10 — Niveaux de source, plafond du JO, mention d'origine

Décidé plutôt qu'un cloisonnement en collections séparées (même double recherche, même fusion,
sauvegardes et index doublés, recherche par référence exacte cassée). Dans `amiin_api.py` :
- `niveau_source()` : 1 fiche rédigée, 2 texte en vigueur (`loi_article`, `reglementation`),
  3 fonds du JO **ou tout texte marqué `abroge` / `remplace_tacitement`**, où qu'il soit indexé.
  `PENALITE_JO` (0,10) s'applique au niveau 3, `PENALITE_NIVEAU_2` (0) au niveau 2. Le côté
  hors JO de la recherche prend 4 fiches de plus pour remplacer les textes pénalisés.
- `selectionner_finales()` : au plus `MAX_FICHES_NIVEAU_3` (2) fiches de niveau 3 parmi les 4
  envoyées à Claude, sauf s'il n'y a pas d'autre candidate (question à laquelle seul le JO
  répond). La recherche par référence exacte peut ajouter une fiche au-delà, comme voulu.
- `_mention_origine()` : chaque fiche du JO arrive chez Claude avec « Journal officiel, texte
  d'origine de AAAA tel que paru : il a pu être modifié ou abrogé depuis… ».
- `score.py` passe par `selectionner_finales` comme la production. 5 tests ; suite 304 passés.

| Jeu | Avant | Après | Fiches JO retenues |
|---|---:|---:|---|
| 219 questions | 97,7 % | **98,2 %** | 4 questions (1 avant) |
| 100 pratiques | 98 % | 97 % | aucune ratée à cause du JO |
| 100 courtes | 90 / 95 % | 94 % | 1 ratée avec JO (`prat-132`, attendu à revoir) |

219 : gagnées `edd-01` (le vieil arrêté de tarifs, abrogé, est maintenant pénalisé), `soc-03` ;
perdue `cnss-13`. Écarts sur les pratiques dans le bruit de la reformulation (±5 points mesurés).
JO seul : sert toujours 7 questions sur 10.
Limite vue : `prat-032` (carte électorale) garde 3 fiches JO, la règle de remplissage s'étant
appliquée faute d'autre candidate dans les 6 ; la fiche e-gouv reste en tête.

## 2026-12-10 — Thèmes manquants posés, Code minier 2016, Code des marchés publics complet

Outil : `tools/completer_themes_et_codes.py` (constat par défaut, `--appliquer`). Sauvegarde
avant écriture : `_backups_qdrant/djibouti_knowledge_voyage4_2026-12-10_1014.jsonl.gz`
(30 403 fiches). Trace complète, identifiants compris, pour défaire :
`docs/audit_base_2026-12-10/themes_et_codes_applique.json`.

- **2 783 fiches sans thème → 40 thèmes**, selon la source : un thème par code (`code_civil`,
  `code_commerce`, `code_procedure_civile`, `code_general_impots`, `code_route`,
  `code_penal`…), `annuaire_vie_pratique`, `justice_site`, `tourisme_guide`,
  `banque_centrale`, `presidence`, `encyclopedie_<catégorie>` ; les pages egouv.dj rejoignent
  les thèmes egouv de leur catégorie (la fiche « Obtention du NNI » devient
  `egouv_etat_civil_identite`). Seul `theme` est posé.
- **Code minier** : la base servait celui de **1994** (loi 66/AN/94), abrogé par l'article 95 du
  Code minier de **2016** (loi 138/AN/16), absent. Le code 2016 est indexé depuis la moisson du
  JO (35 fiches, `theme=code_minier`, niveau 2) ; les 25 fiches de 1994 sont marquées
  `abroge`, `perime_par=138/AN/16` (niveau 3, pénalisées, signalées à Claude).
- **Code des marchés publics** (loi 53/AN/09) : les 28 fiches indexées étaient tronquées
  (articles 1, 2, 28, 29 absents ; 70 000 caractères sur 99 000). Remplacées par le texte
  complet du JO (51 fiches, `theme=code_marches_publics`).
- **Pétrolier, investissements, zones franches, pêches** (11 à 18 fiches, signalés par
  l'inventaire) : vérifiés contre le JO, **complets** — fiches longues, rien à faire.
- 50 361 jetons Voyage. Base Voyage : **30 461 fiches**. Collection Jina non modifiée.

**Mesure après coup** (même pipeline que la production) : 219 questions **98,2 % → 99,1 %**
(gagnées `cnss-13`, `trans-13`, aucune perdue) ; 200 pratiques 95,5 % → 94,0 % (rédigées
97 %, courtes 91 %), pool 99 % inchangé. Aucune perte ne vient des nouveaux codes ; une seule
vient des thèmes : `prat-097` attendait des fiches « sans thème » devenues
`annuaire_vie_pratique` — attendu corrigé. Les autres sont le bruit de la reformulation sur
les questions courtes (±5 points mesurés), et quatre ratées d'avant passent (`prat-055`,
`prat-114`, `prat-132` grâce au thème posé sur la fiche NNI, `prat-171`).
Rapports : `tests/rag_eval/resultats/themes_codes_2026-12-10_*.json`.

## 2026-12-10 — Surveillance de la base portée par le serveur, et deux erreurs de `render.yaml`

**Quoi** : `surveillance.py` — un minuteur dans le `lifespan` de l'API lance toutes les 24 h
quatre contrôles d'intégrité sur la base de connaissances, et alerte par e-mail. Endpoints
`GET /v1/admin/surveillance` (état ; `?verifier=1` relance, `?envoyer=1` autorise l'e-mail)
et `POST /v1/admin/surveillance/reference`, tous deux derrière `LOG_SECRET`.

**Pourquoi côté serveur** : `tools/surveiller_base.py` fait le même travail depuis le PC, mais
il ne surveille la base que quand ce PC est allumé — et il n'a jamais été armé, aucune tâche
planifiée ne l'appelait. Le serveur Render tourne en permanence : l'instance est payante
(0,5 CPU / 512 Mo, 0,0097 $/h) et ne se met donc jamais en veille. Les deux coexistent.

**Les quatre contrôles**, parce que compter les fiches ne suffit pas :

1. **Nombre de fiches** contre une référence. C'est le signal de l'incident du 25/11/2026,
   découvert cinq jours trop tard. La référence vit dans PostgreSQL (table
   `surveillance_base`) : le disque de Render est effacé à chaque déploiement, un fichier n'y
   survivrait pas. Elle est tenue **par collection**, de sorte qu'un changement de fournisseur
   ouvre une référence neuve au lieu d'annoncer la disparition de 21 000 fiches. Elle monte
   toute seule quand la base grandit ; après une suppression voulue, la relever à la main.
2. **Cohérence** fournisseur / collection / dimension des vecteurs. Un décalage ici est
   silencieux : la recherche rend des résultats faux sans lever la moindre erreur.
3. **Question témoin** : « Comment obtenir un extrait d'acte de naissance ? » doit ramener
   `PROC-10` d'egouv.dj dans les 5 premiers. Le compte peut être juste pendant que la
   recherche est cassée ; c'est le seul contrôle qui teste la chaîne entière (embedding,
   Qdrant, payload). Choisi après mesure : la fiche sort en tête à 0,690 contre 0,671 à la
   suivante, c'est une fiche rédigée et non un texte du JO, et « PROC-10 » ne désigne qu'elle.
4. **Stockage PostgreSQL** : l'autoscaling est désactivé sur `amiin-db` (10 % de 1 Go), et une
   base pleine cesse d'accepter les écritures, donc les inscriptions.

**Deux défauts trouvés par les tests avant livraison.** `derniere_alerte` était inscrite
*avant* la décision d'envoyer : le mécanisme anti-spam supprimait la toute première alerte,
c'est-à-dire précisément celle qui compte. Et une référence illisible s'affichait comme une
baisse de fiches, ce qui aurait envoyé chercher un incident inexistant ; le message distingue
maintenant « la base n'est PAS en cause, c'est la surveillance qui est aveugle ».

**Vérifié contre la production** (sans envoi d'e-mail) : témoin en rang 1, cohérence
voyage/1024 bonne, 30 461 fiches comptées. 27 tests ; suite **337 passés**.

**`render.yaml` décrivait un service qui n'existe pas**, sur deux points. `name: amiin-api`
alors que le service s'appelle `amiin` (`amiin-api.onrender.com` renvoie un 404 Render), et
`plan: free` alors que l'instance est payante. Une synchronisation du Blueprint aurait créé un
second service gratuit aux variables vides au lieu de mettre à jour celui-ci. Corrigé, avec
les trois consignes qui renvoyaient au mauvais onglet (`JOURNAL.md` ×2, `docs/SESSION_LOCALE.md`).

**Hébergement relevé au passage** : espace de travail Render **Hobby**, qui est à 0 $/mois —
c'est le *type d'instance* qui est payant, pas le plan de l'espace. `amiin-db` est payante
aussi, créée il y a 6 mois, donc hors du piège de l'expiration à 30 jours des Postgres
gratuits. Novembre : 2,49 $ en tout, dont 135,2 heures d'instance seulement.

**À faire de ton côté** :
- [ ] Poser `SURVEILLANCE_EMAIL` dans Render → amiin → Environment, puis déployer.
- [ ] Après une suppression voulue de fiches, relever la référence :
      `curl -X POST -H "X-Log-Secret: $LOG_SECRET" "https://amiin.onrender.com/v1/admin/surveillance/reference?note=..."`

**Reste à faire** :
- [ ] `tools/surveillance_base.json` garde une référence périmée (`djibouti_knowledge`,
      9 051 fiches) : à refixer ou à retirer, maintenant que le serveur s'en charge.
- [ ] `.gitignore` ne protège que `data_jo/` : les autres `data_*/` (302 Mo pour
      `data_guichet`, 206 Mo pour `data_social`…) ne sont pas ignorés, donc un `git add -A`
      les embarquerait.
