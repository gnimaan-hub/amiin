// ─── Notifications quotidiennes ──────────────────────────────────────────────
//   • Résumé du matin (7 h) : rendez-vous du jour et démarches en cours. Pas
//     de notification les jours où il n'y a rien à dire.
//   • Conseil du jour (17 h) : une astuce, qui ouvre l'écran concerné.
//
// Les notifications sont programmées à l'avance sur le téléphone (7 jours de
// résumés, 14 jours de conseils) et reprogrammées à chaque ouverture de
// l'app, à chaque changement d'agenda, de démarche, de réglage ou de compte :
// le résumé reflète donc toujours l'agenda tel qu'il est. Si l'app n'est pas
// ouverte pendant deux semaines, les conseils s'arrêtent d'eux-mêmes.

import 'dart:async';

import 'package:flutter/foundation.dart';

import 'agenda_service.dart';
import 'demarches_service.dart';
import 'notification_service.dart';
import 'notification_texts.dart';
import 'settings_service.dart';
import 'user_scope.dart';

class DailyNotifications {
  DailyNotifications._();

  static const briefHour = 7;
  static const tipHour = 17;
  static const briefDays = 7;
  static const tipDays = 14;

  bool _started = false;
  Timer? _debounce;
  Future<void> _queue = Future.value();

  static String briefId(DateTime day) => 'morning_brief_${_ymd(day)}';
  static String tipId(DateTime day) => 'daily_tip_${_ymd(day)}';

  static String _ymd(DateTime d) =>
      '${d.year}-${d.month.toString().padLeft(2, '0')}-${d.day.toString().padLeft(2, '0')}';

  /// Branche la reprogrammation automatique et programme une première fois.
  /// Appelé par l'accueil (idempotent).
  void start() {
    if (_started) return;
    _started = true;
    for (final l in _sources) {
      l.addListener(_schedule);
    }
    unawaited(reschedule());
  }

  List<Listenable> get _sources => [
        agendaService.listenable,
        demarchesService.userChanges,
        settingsService,
        userScope,
      ];

  void _schedule() {
    _debounce?.cancel();
    _debounce = Timer(const Duration(seconds: 2), () => unawaited(reschedule()));
  }

  /// Annule puis reprogramme résumés et conseils (exécutions en file).
  Future<void> reschedule() {
    final run = _queue.then((_) => _reschedule());
    _queue = run.catchError((Object e) => debugPrint('Notifications quotidiennes : $e'));
    return run;
  }

  Future<void> _reschedule() async {
    final now = DateTime.now();
    final today = DateTime(now.year, now.month, now.day);

    // Annule la fenêtre entière (hier compris), quel que soit le réglage.
    for (var i = -1; i <= tipDays; i++) {
      final day = today.add(Duration(days: i));
      await notificationService.cancelReminder(briefId(day));
      await notificationService.cancelReminder(tipId(day));
    }

    if (!settingsService.notifMaster || userScope.isGuest) return;

    if (settingsService.notifMorningBrief) {
      final demarches = (await demarchesService.getUserDemarches())
          .where((ud) => ud.status == DemarcheStatus.enCours)
          .map((ud) => BriefDemarche(ud.demarche.title, ud.currentStep, ud.totalSteps))
          .toList();
      final name = settingsService.profileNickname.isNotEmpty
          ? settingsService.profileNickname
          : settingsService.profileFirstname;

      for (var i = 0; i < briefDays; i++) {
        final day = today.add(Duration(days: i));
        final at = day.add(const Duration(hours: briefHour));
        if (!at.isAfter(now)) continue;
        final end = day.add(const Duration(hours: 23, minutes: 59, seconds: 59));
        final events = (await agendaService.getEvents(
                day.toIso8601String(), end.toIso8601String()))
            .map((e) {
          final start = DateTime.parse(e.startDate);
          return BriefEvent(start, e.title, allDay: start.isBefore(day));
        }).toList();
        final text = morningBriefText(events: events, demarches: demarches, name: name);
        if (text == null) continue;
        await notificationService.scheduleReminder(
          id: briefId(day),
          title: text.title,
          body: text.body,
          scheduledAt: at,
          route: events.isNotEmpty ? '/agenda' : '/demarches',
          channel: NotificationChannel.daily,
        );
      }
    }

    if (settingsService.notifDailyTip) {
      for (var i = 0; i < tipDays; i++) {
        final day = today.add(Duration(days: i));
        final at = day.add(const Duration(hours: tipHour));
        if (!at.isAfter(now)) continue;
        final tip = tipForDay(day);
        await notificationService.scheduleReminder(
          id: tipId(day),
          title: 'Conseil du jour · ${tip.title}',
          body: tip.body,
          scheduledAt: at,
          route: tip.route,
          channel: NotificationChannel.daily,
        );
      }
    }
  }
}

final dailyNotifications = DailyNotifications._();
