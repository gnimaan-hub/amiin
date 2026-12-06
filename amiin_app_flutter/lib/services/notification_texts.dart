// ─── Textes des notifications ────────────────────────────────────────────────
// Fonctions pures (testées dans test/notifications_test.dart) : rappel de
// rendez-vous, résumé du matin et catalogue des conseils du jour.

import 'package:intl/intl.dart';

// ── Rappel de rendez-vous ────────────────────────────────────────────────────

/// Corps du rappel d'un rendez-vous commençant à [start], affiché à [at] :
/// « Demain à 10:00 · Cabinet du Dr Ali », « Dans 30 min · CNSS »,
/// « Maintenant », « Jeudi 12 mars à 09:30 ».
String eventReminderBody({
  required DateTime start,
  required DateTime at,
  String? location,
}) {
  final hour = DateFormat('HH:mm').format(start);
  final minutes = start.difference(at).inMinutes;
  final startDay = DateTime(start.year, start.month, start.day);
  final atDay = DateTime(at.year, at.month, at.day);
  final days = startDay.difference(atDay).inDays;

  final String when;
  if (minutes <= 0) {
    when = 'Maintenant';
  } else if (minutes < 60) {
    when = 'Dans $minutes min, à $hour';
  } else if (days == 0) {
    when = 'Aujourd\'hui à $hour';
  } else if (days == 1) {
    when = 'Demain à $hour';
  } else {
    final d = DateFormat('EEEE d MMMM', 'fr').format(start);
    when = '${d[0].toUpperCase()}${d.substring(1)} à $hour';
  }
  final place = location?.trim() ?? '';
  return place.isEmpty ? when : '$when · $place';
}

// ── Résumé du matin ──────────────────────────────────────────────────────────

class BriefEvent {
  final DateTime start;
  final String title;
  final bool allDay;
  const BriefEvent(this.start, this.title, {this.allDay = false});
}

class BriefDemarche {
  final String title;
  final int step;
  final int total;
  const BriefDemarche(this.title, this.step, this.total);
}

/// Titre et corps du résumé du matin, ou null quand il n'y a rien à dire
/// (aucun rendez-vous ni démarche en cours) : pas de notification vide.
({String title, String body})? morningBriefText({
  required List<BriefEvent> events,
  required List<BriefDemarche> demarches,
  String name = '',
}) {
  if (events.isEmpty && demarches.isEmpty) return null;
  final hello = name.trim().isEmpty ? 'Bonjour' : 'Bonjour ${name.trim()}';
  final n = events.length;
  final title = n == 0
      ? '$hello — aucun rendez-vous aujourd\'hui'
      : n == 1
          ? '$hello — 1 rendez-vous aujourd\'hui'
          : '$hello — $n rendez-vous aujourd\'hui';

  final lines = <String>[];
  final sorted = [...events]..sort((a, b) => a.start.compareTo(b.start));
  for (final e in sorted.take(3)) {
    final h = e.allDay ? 'Journée' : DateFormat('HH:mm').format(e.start);
    lines.add('$h · ${e.title}');
  }
  if (n > 3) lines.add('+ ${n - 3} autre${n - 3 > 1 ? 's' : ''}');

  if (demarches.length == 1) {
    final d = demarches.first;
    lines.add('Démarche en cours : ${d.title} (étape ${d.step}/${d.total})');
  } else if (demarches.length > 1) {
    lines.add('${demarches.length} démarches en cours');
  }
  return (title: title, body: lines.join('\n'));
}

// ── Conseil du jour ──────────────────────────────────────────────────────────

class DailyTip {
  final String title;
  final String body;

  /// Écran ouvert au toucher.
  final String route;
  const DailyTip(this.title, this.body, this.route);
}

/// Catalogue des conseils : fonctions d'Amiin et réflexes utiles. Uniquement
/// des affirmations vérifiables dans l'app — pas de chiffres ni de règles
/// administratives qui pourraient changer.
const dailyTips = <DailyTip>[
  DailyTip('Un rendez-vous en une phrase',
      'Dites à Amiin « Rendez-vous à la CNSS lundi à 9 h » : il l\'inscrit dans votre agenda, avec un rappel.',
      '/chat'),
  DailyTip('Préparez vos papiers',
      'Avant de vous déplacer, demandez à Amiin la liste des pièces à fournir : vous éviterez un second voyage.',
      '/chat'),
  DailyTip('Parlez à Amiin',
      'Touchez le micro dans le chat et posez votre question à voix haute, sans rien taper.',
      '/chat'),
  DailyTip('Suivez vos démarches',
      'Démarrez le suivi d\'une démarche : Amiin vous rappelle l\'étape suivante au bon moment.',
      '/demarches'),
  DailyTip('Le service le plus proche',
      'Dans l\'Annuaire, le bouton « Proche » classe les services par distance autour de vous.',
      '/annuaire'),
  DailyTip('L\'itinéraire en un geste',
      'Touchez l\'adresse d\'un service de l\'Annuaire : Google Maps s\'ouvre avec l\'itinéraire.',
      '/annuaire'),
  DailyTip('Notez à la voix',
      'Dites « Note : appeler Hassan demain » à Amiin pour garder une idée sans rien écrire.',
      '/chat'),
  DailyTip('Le guichet près de chez vous',
      'Indiquez votre quartier dans votre profil : Amiin vous propose alors les services les plus proches.',
      '/settings/profile'),
  DailyTip('Le ton qui vous va',
      'Formel, neutre ou décontracté : choisissez le ton d\'Amiin dans Paramètres › Comportement d\'Amiin.',
      '/settings/assistant'),
  DailyTip('Écoutez les réponses',
      'Touchez le haut-parleur sous une réponse pour l\'écouter, ou activez la lecture automatique.',
      '/settings/assistant'),
  DailyTip('Vos droits au travail',
      'Congés, contrat, licenciement : posez la question à Amiin, il s\'appuie sur le Code du travail.',
      '/chat'),
  DailyTip('Mariage, naissance, divorce',
      'Demandez à Amiin ce que prévoit le Code de la famille et quelles démarches faire.',
      '/chat'),
  DailyTip('Votre semaine d\'un coup d\'œil',
      'Demandez à Amiin « Qu\'est-ce que j\'ai cette semaine ? » pour un point rapide sur votre agenda.',
      '/chat'),
  DailyTip('Cochez vos documents',
      'Dans le suivi d\'une démarche, cochez les pièces déjà réunies : vous voyez ce qu\'il reste à trouver.',
      '/demarches'),
  DailyTip('Pressé ?',
      'Choisissez des réponses concises dans Paramètres › Comportement d\'Amiin.',
      '/settings/assistant'),
  DailyTip('Lire plus confortablement',
      'Agrandissez le texte ou changez de police dans Paramètres › Texte & accessibilité.',
      '/settings/text'),
  DailyTip('Le thème du soir',
      'Le soir, passez au thème Encre de Nuit dans Paramètres › Thème & couleurs.',
      '/settings/appearance'),
  DailyTip('Prévenu la veille',
      'Pour un rendez-vous important, choisissez le rappel « 1 jour avant » : le temps de préparer vos papiers.',
      '/agenda'),
  DailyTip('Créer son entreprise',
      'Demandez à Amiin les étapes pour créer votre entreprise et les pièces à présenter.',
      '/chat'),
  DailyTip('D\'où vient la réponse ?',
      'Activez « Afficher les sources » dans Paramètres › Confidentialité & données pour voir les textes cités.',
      '/settings/privacy'),
  DailyTip('Code de la route',
      'Permis, carte grise, infractions : Amiin connaît le Code de la route djiboutien.',
      '/chat'),
  DailyTip('Pour un proche',
      'Vous pouvez demander pour quelqu\'un d\'autre : « Ma mère doit refaire sa carte d\'identité, que faut-il ? »',
      '/chat'),
  DailyTip('Une autre langue',
      'Amiin répond en français, en anglais, en arabe ou en somali : Paramètres › Langue & région.',
      '/settings/language'),
  DailyTip('Santé',
      'Pharmacie, hôpital, clinique : ouvrez la catégorie Santé de l\'Annuaire.',
      '/annuaire'),
  DailyTip('CNSS',
      'Immatriculation, prestations, retraite : demandez à Amiin comment faire auprès de la CNSS.',
      '/chat'),
  DailyTip('Retrouvez une note',
      'Les étiquettes et la recherche de l\'onglet Notes retrouvent une note en un instant.',
      '/notes'),
  DailyTip('Modifier sans chercher',
      'Dites « Décale mon rendez-vous de lundi à 11 h » : Amiin le déplace et met le rappel à jour.',
      '/chat'),
  DailyTip('Où en êtes-vous ?',
      'Demandez « Où j\'en suis de ma démarche ? » : Amiin vous rappelle l\'étape en cours.',
      '/chat'),
];

/// Conseil du jour [day] : tourne dans le catalogue, un par jour, dans le
/// même ordre pour tout le monde.
DailyTip tipForDay(DateTime day) {
  final n = DateTime.utc(day.year, day.month, day.day)
          .difference(DateTime.utc(2026, 1, 1))
          .inDays %
      dailyTips.length;
  return dailyTips[n < 0 ? n + dailyTips.length : n];
}
