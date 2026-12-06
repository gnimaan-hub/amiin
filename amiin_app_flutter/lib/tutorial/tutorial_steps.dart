// ─── Didacticiel ── Contenu des étapes ───────────────────────────────────────
// Le parcours guidé de première connexion, en sept chapitres :
//   Bienvenue → Chat → Agenda & notes → Démarches → Annuaire →
//   Amiin secrétaire (retour au chat) → Compte & personnalisation → Fin.
// Chaque étape ouvre l'écran concerné (route), met en lumière un élément
// (anchor, voir TutorialAnchor) et peut illustrer son propos par une
// mini-démonstration animée (illustration, voir tutorial_illustrations.dart).

import 'package:flutter/material.dart';

import '../services/annuaire_service.dart';
import '../services/demarches_service.dart';

/// Chapitres du didacticiel (pastille de la bulle, couleur d'accent).
enum TutorialChapter {
  welcome('Bienvenue', Icons.waving_hand_outlined, TutorialMode.brand),
  chat('Le chat', Icons.chat_bubble_outline_rounded, TutorialMode.secretariat),
  agenda(
    'Agenda & notes',
    Icons.calendar_today_outlined,
    TutorialMode.secretariat,
  ),
  demarches('Démarches', Icons.assignment_outlined, TutorialMode.info),
  annuaire('Annuaire', Icons.people_outline, TutorialMode.info),
  secretary(
    'Amiin secrétaire',
    Icons.auto_awesome_outlined,
    TutorialMode.secretariat,
  ),
  account(
    'Compte & personnalisation',
    Icons.tune_rounded,
    TutorialMode.secretariat,
  ),
  finish('Terminé', Icons.celebration_outlined, TutorialMode.brand);

  final String label;
  final IconData icon;
  final TutorialMode mode;
  const TutorialChapter(this.label, this.icon, this.mode);
}

/// Dualité de la charte : turquoise = secrétariat, ocre = information.
enum TutorialMode { brand, secretariat, info }

/// Mini-démonstrations animées affichées dans la bulle.
enum TutorialIllustration {
  welcome,
  pillars,
  chatAnswer,
  questionTypes,
  voice,
  voiceCreate,
  eventEdit,
  demarcheSteps,
  progressReminder,
  maps,
  chatEvents,
  chatNotes,
  chatDemarches,
  tone,
  celebration,
}

class TutorialStep {
  final TutorialChapter chapter;
  final String title;
  final String body;

  /// Écran à ouvrir avant l'étape (null : rester où l'on est).
  final String? route;

  /// Route calculée à la volée (fiche d'une démarche, d'un service…).
  /// Prioritaire sur [route] quand elle renvoie une valeur.
  final Future<String?> Function()? resolveRoute;

  /// Élément à mettre en lumière (null : bulle centrée, écran voilé).
  final String? anchor;

  /// Affiche l'indicateur « touchez ici » sur l'élément.
  final bool tap;

  final TutorialIllustration? illustration;

  const TutorialStep({
    required this.chapter,
    required this.title,
    required this.body,
    this.route,
    this.resolveRoute,
    this.anchor,
    this.tap = false,
    this.illustration,
  });
}

// ── Fiches réelles utilisées comme exemples ──────────────────────────────────

/// Une procédure du catalogue avec des étapes (le passeport de préférence).
Future<String?> _sampleDemarcheRoute() async {
  try {
    final catalog = await demarchesService.getCatalog(
      type: DemarcheType.procedure,
    );
    final withSteps = catalog.where((d) => d.steps.length >= 2).toList();
    if (withSteps.isEmpty) return null;
    final passeport = withSteps.where(
      (d) => d.title.toLowerCase().contains('passeport'),
    );
    final pick = passeport.isNotEmpty ? passeport.first : withSteps.first;
    return '/demarches/${pick.id}';
  } catch (_) {
    return null;
  }
}

/// Un service de l'annuaire localisé (pour l'itinéraire Google Maps).
Future<String?> _sampleServiceRoute() async {
  try {
    final data = await annuaireService.loadLocal();
    final located = data.entries
        .where((e) => e.address.coordinates != null)
        .toList();
    if (located.isEmpty) return null;
    final cnss = located.where((e) => e.name.contains('CNSS'));
    final admin = located.where((e) => e.category.startsWith('Administration'));
    final pick = cnss.isNotEmpty
        ? cnss.first
        : admin.isNotEmpty
        ? admin.first
        : located.first;
    return '/annuaire/${pick.id}';
  } catch (_) {
    return null;
  }
}

// ── Le parcours ──────────────────────────────────────────────────────────────

final List<TutorialStep> tutorialSteps = [
  // ── Bienvenue ──────────────────────────────────────────────────────────────
  const TutorialStep(
    chapter: TutorialChapter.welcome,
    route: '/home',
    title: 'Bienvenue sur Amiin',
    body:
        'Amiin est né pour soulager le quotidien de chaque Djiboutien. '
        'En quelques minutes, découvrons ensemble comment il peut vous faire '
        'gagner du temps, chaque jour.',
    illustration: TutorialIllustration.welcome,
  ),
  const TutorialStep(
    chapter: TutorialChapter.welcome,
    title: 'Deux rôles, une seule application',
    body:
        'D\'abord un expert de Djibouti, qui dispose de toutes les '
        'informations utiles : démarches, droit, services. Ensuite un '
        'secrétaire IA, qui prend en charge vos tâches d\'organisation : '
        'rendez-vous, notes et suivi de vos démarches.',
    illustration: TutorialIllustration.pillars,
  ),

  // ── 1. Le chat ─────────────────────────────────────────────────────────────
  const TutorialStep(
    chapter: TutorialChapter.chat,
    route: '/home',
    anchor: 'nav.1',
    tap: true,
    title: 'Le chat, cœur d\'Amiin',
    body:
        'Touchez l\'onglet « Amiin » pour discuter avec votre assistant. '
        'C\'est ici que tout commence.',
  ),
  const TutorialStep(
    chapter: TutorialChapter.chat,
    route: '/chat',
    anchor: 'chat.input',
    title: 'Posez votre question',
    body:
        'Écrivez comme vous parleriez à un ami bien informé, puis touchez '
        'la flèche. Amiin répond à partir des textes et sites officiels '
        'de Djibouti.',
    illustration: TutorialIllustration.chatAnswer,
  ),
  const TutorialStep(
    chapter: TutorialChapter.chat,
    anchor: 'chat.input',
    title: 'Toutes sortes de questions',
    body:
        'Démarches, droit, adresses, vie pratique : voici quelques '
        'exemples à essayer dès maintenant.',
    illustration: TutorialIllustration.questionTypes,
  ),
  const TutorialStep(
    chapter: TutorialChapter.chat,
    anchor: 'chat.mic',
    tap: true,
    title: 'Parlez plutôt qu\'écrire',
    body:
        'Touchez le micro et posez votre question à voix haute, puis '
        'touchez-le de nouveau pour terminer. Sous chaque réponse, '
        'l\'icône haut-parleur vous la lit.',
    illustration: TutorialIllustration.voice,
  ),
  const TutorialStep(
    chapter: TutorialChapter.chat,
    route: '/settings/assistant',
    anchor: 'assistant.voiceMode',
    title: 'Réglez la voix d\'Amiin',
    body:
        'Dans Paramètres › Comportement d\'Amiin, choisissez le mode '
        'vocal : aucun, lecture automatique des réponses, ou '
        'conversationnel — Amiin vous répond à voix haute quand vous '
        'lui parlez.',
  ),
  const TutorialStep(
    chapter: TutorialChapter.chat,
    anchor: 'assistant.voices',
    title: 'Vitesse et timbre',
    body:
        'Ajustez la vitesse de lecture. Juste en dessous, choisissez une '
        'voix naturelle : française, anglaise, arabe ou somalie.',
  ),
  const TutorialStep(
    chapter: TutorialChapter.chat,
    route: '/chat',
    anchor: 'chat.mic',
    tap: true,
    title: 'Créez à la voix',
    body:
        'Dictez simplement : « Ajoute un rendez-vous chez le dentiste '
        'jeudi à 10 h ». Amiin comprend et l\'inscrit dans votre agenda, '
        'sans rien taper.',
    illustration: TutorialIllustration.voiceCreate,
  ),

  // ── 2. Agenda & notes ──────────────────────────────────────────────────────
  const TutorialStep(
    chapter: TutorialChapter.agenda,
    route: '/agenda',
    anchor: 'nav.2',
    title: 'Votre agenda',
    body:
        'L\'onglet Agenda réunit tous vos rendez-vous, en vue mois ou '
        'semaine. La pastille indique ceux du jour.',
  ),
  const TutorialStep(
    chapter: TutorialChapter.agenda,
    anchor: 'agenda.create',
    tap: true,
    title: 'Créer un rendez-vous',
    body:
        'Touchez + (ou « Créer » sous le jour choisi) pour ajouter un '
        'rendez-vous.',
  ),
  const TutorialStep(
    chapter: TutorialChapter.agenda,
    route: '/agenda/create',
    anchor: 'event.details',
    title: 'Décrivez-le',
    body:
        'Un titre suffit — « Rendez-vous DGPN », par exemple. Ajoutez '
        'si besoin une description et le lieu.',
  ),
  const TutorialStep(
    chapter: TutorialChapter.agenda,
    anchor: 'event.when',
    title: 'Date, catégorie et rappel',
    body:
        'Réglez le début et la fin, choisissez une catégorie et le moment '
        'où Amiin doit vous prévenir. Touchez « Enregistrer » : c\'est fait.',
  ),
  const TutorialStep(
    chapter: TutorialChapter.agenda,
    route: '/agenda',
    anchor: 'agenda.day',
    title: 'Modifier ou supprimer',
    body:
        'Touchez un rendez-vous pour l\'ouvrir : le crayon le modifie, la '
        'corbeille le supprime. Plus rapide : glissez-le vers la gauche.',
    illustration: TutorialIllustration.eventEdit,
  ),
  const TutorialStep(
    chapter: TutorialChapter.agenda,
    route: '/notes',
    anchor: 'notes.create',
    tap: true,
    title: 'Et vos notes',
    body:
        'Dans l\'onglet Notes, touchez + pour garder une idée, une liste '
        'ou une information utile. La recherche et les étiquettes vous les '
        'font retrouver en un instant.',
  ),

  // ── 3. Démarches ───────────────────────────────────────────────────────────
  const TutorialStep(
    chapter: TutorialChapter.demarches,
    route: '/demarches',
    anchor: 'nav.5',
    title: 'Les démarches, enfin claires',
    body:
        'Amiin rassemble les démarches officielles de Djibouti : identité, '
        'famille, santé, travail, entreprise, véhicule…',
  ),
  const TutorialStep(
    chapter: TutorialChapter.demarches,
    anchor: 'demarches.search',
    title: 'Trouvez la vôtre',
    body:
        'Cherchez par mot-clé — passeport, carte grise, CNSS — ou '
        'filtrez par catégorie.',
  ),
  TutorialStep(
    chapter: TutorialChapter.demarches,
    resolveRoute: _sampleDemarcheRoute,
    anchor: 'demarche.steps',
    title: 'Comment une démarche est construite',
    body:
        'Chaque fiche détaille les conditions, les pièces à fournir, le '
        'coût, le délai, l\'organisme compétent et surtout les étapes, '
        'dans l\'ordre.',
    illustration: TutorialIllustration.demarcheSteps,
  ),
  const TutorialStep(
    chapter: TutorialChapter.demarches,
    anchor: 'demarche.start',
    tap: true,
    title: 'Démarrez-la',
    body:
        'Touchez « Démarrer cette procédure » : Amiin crée votre suivi '
        'personnel, étape par étape.',
  ),
  const TutorialStep(
    chapter: TutorialChapter.demarches,
    route: '/demarches',
    anchor: 'demarches.mine',
    tap: true,
    title: 'Suivez votre avancement',
    body:
        'Retrouvez-la dans « Mes démarches ». Cochez chaque étape '
        'terminée : la barre de complétion avance, et une notification vous '
        'rappelle l\'étape suivante au bon moment.',
    illustration: TutorialIllustration.progressReminder,
  ),

  // ── 4. Annuaire ────────────────────────────────────────────────────────────
  const TutorialStep(
    chapter: TutorialChapter.annuaire,
    route: '/annuaire',
    anchor: 'nav.4',
    title: 'L\'annuaire de Djibouti',
    body:
        'Administrations, santé, commerces, banques, restaurants… les '
        'services utiles du pays, classés par catégorie.',
  ),
  const TutorialStep(
    chapter: TutorialChapter.annuaire,
    anchor: 'annuaire.search',
    title: 'Recherche et tri',
    body:
        'Tapez un nom ou un besoin. Dans une catégorie, filtrez par '
        'sous-catégorie et par quartier. « Proche » trie les résultats par '
        'distance autour de vous.',
  ),
  TutorialStep(
    chapter: TutorialChapter.annuaire,
    resolveRoute: _sampleServiceRoute,
    anchor: 'service.address',
    tap: true,
    title: 'L\'itinéraire en un geste',
    body:
        'Sur la fiche d\'un service, touchez l\'adresse : Google Maps '
        's\'ouvre avec l\'itinéraire jusqu\'à la porte.',
    illustration: TutorialIllustration.maps,
  ),

  // ── 5. Amiin secrétaire ────────────────────────────────────────────────────
  const TutorialStep(
    chapter: TutorialChapter.secretary,
    route: '/chat',
    anchor: 'chat.input',
    title: 'Vos rendez-vous, en une phrase',
    body:
        'Créez, déplacez ou annulez un rendez-vous directement dans le '
        'chat, à l\'écrit comme à la voix.',
    illustration: TutorialIllustration.chatEvents,
  ),
  const TutorialStep(
    chapter: TutorialChapter.secretary,
    anchor: 'chat.input',
    title: 'Vos notes, sans effort',
    body:
        'Demandez à Amiin de noter, de compléter ou de retrouver une note : '
        'il s\'en occupe.',
    illustration: TutorialIllustration.chatNotes,
  ),
  const TutorialStep(
    chapter: TutorialChapter.secretary,
    anchor: 'chat.input',
    title: 'Vos démarches, accompagnées',
    body:
        'Amiin lance le suivi d\'une démarche pour vous et vous dit où '
        'vous en êtes, à tout moment.',
    illustration: TutorialIllustration.chatDemarches,
  ),

  // ── 6. Compte & personnalisation ───────────────────────────────────────────
  const TutorialStep(
    chapter: TutorialChapter.account,
    route: '/home',
    anchor: 'home.settings',
    tap: true,
    title: 'Vos paramètres',
    body:
        'L\'icône en haut de l\'accueil ouvre les paramètres : compte, '
        'comportement d\'Amiin, apparence, notifications…',
  ),
  const TutorialStep(
    chapter: TutorialChapter.account,
    route: '/settings',
    anchor: 'settings.profile',
    tap: true,
    title: 'Votre profil',
    body: 'Tout en haut, votre profil : touchez-le pour le compléter.',
  ),
  const TutorialStep(
    chapter: TutorialChapter.account,
    route: '/settings/profile',
    anchor: 'profile.identity',
    title: 'Faites-vous connaître',
    body:
        'Prénom, façon de vous appeler, tutoiement ou vouvoiement, ville, '
        'quartier, situation familiale et professionnelle : Amiin s\'en sert '
        'pour personnaliser ses réponses. Tout est facultatif.',
  ),
  const TutorialStep(
    chapter: TutorialChapter.account,
    route: '/settings/assistant',
    anchor: 'assistant.tone',
    title: 'Le ton d\'Amiin',
    body:
        'Formel, neutre ou décontracté : choisissez comment Amiin vous '
        'parle.',
    illustration: TutorialIllustration.tone,
  ),
  const TutorialStep(
    chapter: TutorialChapter.account,
    anchor: 'assistant.style',
    title: 'Type de réponse',
    body:
        'Réponses concises ou détaillées, vulgarisées ou expertes : '
        'adaptez Amiin à votre usage. Plus bas, gérez sa mémoire et vos '
        'centres d\'intérêt.',
  ),
  const TutorialStep(
    chapter: TutorialChapter.account,
    route: '/settings',
    anchor: 'settings.appearance',
    title: 'Apparence et confort',
    body:
        'Thème Sel d\'Assal, Encre de Nuit ou Lacté, taille du texte, '
        'police, animations : Amiin s\'adapte à vos yeux.',
  ),
  const TutorialStep(
    chapter: TutorialChapter.account,
    anchor: 'settings.tutorial',
    title: 'Revoir ce didacticiel',
    body:
        'Besoin d\'un rappel ? Ce didacticiel reste disponible ici, dans '
        'Paramètres › Support.',
  ),

  // ── Fin ────────────────────────────────────────────────────────────────────
  const TutorialStep(
    chapter: TutorialChapter.finish,
    route: '/home',
    title: 'Bonne utilisation d\'Amiin !',
    body:
        'Vous voilà prêt. Amiin est à vos côtés pour simplifier vos '
        'démarches et organiser votre quotidien. Une question ? '
        'Demandez-lui, tout simplement.',
    illustration: TutorialIllustration.celebration,
  ),
];
