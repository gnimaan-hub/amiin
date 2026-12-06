// Notifications : textes des rappels, résumé du matin, conseils du jour,
// rappel d'étape de démarche persistant et réglages.

import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:hive/hive.dart';
import 'package:intl/date_symbol_data_local.dart';

import 'package:amiin_app_flutter/services/demarches_service.dart';
import 'package:amiin_app_flutter/services/notification_texts.dart';
import 'package:amiin_app_flutter/services/settings_service.dart';

void main() {
  setUpAll(() => initializeDateFormatting('fr_FR', null));

  group('rappel de rendez-vous', () {
    final start = DateTime(2026, 3, 12, 10, 0);

    test('la veille : « Demain à 10:00 · lieu »', () {
      expect(
        eventReminderBody(
          start: start,
          at: start.subtract(const Duration(days: 1)),
          location: 'Cabinet du Dr Ali',
        ),
        'Demain à 10:00 · Cabinet du Dr Ali',
      );
    });

    test('30 min avant, sans lieu', () {
      expect(
        eventReminderBody(start: start, at: start.subtract(const Duration(minutes: 30))),
        'Dans 30 min, à 10:00',
      );
    });

    test('le jour même, plus d\'une heure avant', () {
      expect(
        eventReminderBody(start: start, at: start.subtract(const Duration(hours: 2))),
        'Aujourd\'hui à 10:00',
      );
    });

    test('au début de l\'événement', () {
      expect(eventReminderBody(start: start, at: start, location: ' '), 'Maintenant');
    });

    test('plusieurs jours avant : jour et date en toutes lettres', () {
      final body = eventReminderBody(
          start: start, at: start.subtract(const Duration(days: 7)));
      expect(body, 'Jeudi 12 mars à 10:00');
      expect(body, isNot(contains('min')));
    });
  });

  group('résumé du matin', () {
    test('rien à dire : pas de notification', () {
      expect(morningBriefText(events: [], demarches: []), isNull);
    });

    test('rendez-vous triés, trois au plus, puis le reste', () {
      final day = DateTime(2026, 3, 12);
      final t = morningBriefText(
        name: 'Hodan',
        events: [
          for (final h in [15, 9, 11, 17, 8])
            BriefEvent(day.add(Duration(hours: h)), 'RDV $h h'),
        ],
        demarches: const [BriefDemarche('Passeport', 2, 5)],
      )!;
      expect(t.title, 'Bonjour Hodan — 5 rendez-vous aujourd\'hui');
      expect(t.body.split('\n'), [
        '08:00 · RDV 8 h',
        '09:00 · RDV 9 h',
        '11:00 · RDV 11 h',
        '+ 2 autres',
        'Démarche en cours : Passeport (étape 2/5)',
      ]);
    });

    test('démarches seules', () {
      final t = morningBriefText(events: [], demarches: const [
        BriefDemarche('A', 1, 3),
        BriefDemarche('B', 2, 4),
      ])!;
      expect(t.title, 'Bonjour — aucun rendez-vous aujourd\'hui');
      expect(t.body, '2 démarches en cours');
    });
  });

  group('conseil du jour', () {
    test('un conseil différent chaque jour, qui tourne sur le catalogue', () {
      final d = DateTime(2026, 12, 6);
      expect(tipForDay(d), isNot(same(tipForDay(d.add(const Duration(days: 1))))));
      expect(tipForDay(d), same(tipForDay(d.add(Duration(days: dailyTips.length)))));
      // Avant la date de référence aussi.
      expect(() => tipForDay(DateTime(2020)), returnsNormally);
    });

    test('chaque conseil ouvre un écran qui existe', () {
      final router = File('lib/navigation/app_router.dart').readAsStringSync();
      for (final tip in dailyTips) {
        final last = tip.route.split('/').last;
        expect(router, contains("'$last'"), reason: tip.route);
        expect(tip.body.length, lessThan(160), reason: tip.title);
      }
    });
  });

  group('rappel d\'étape de démarche', () {
    test('enregistré avec l\'étape, relu tel quel, effaçable', () {
      final st = UserDemarcheStepStatus(
          stepOrder: 2, reminderAt: '2026-03-12T09:00:00.000');
      final back = UserDemarcheStepStatus.fromJson(st.toJson());
      expect(back.reminderAt, '2026-03-12T09:00:00.000');
      // Valider l'étape garde la date (le rappel n'est simplement plus
      // programmé) ; « Retirer » l'efface.
      expect(back.copyWith(isDone: true).reminderAt, isNotNull);
      expect(back.copyWith(clearReminder: true).reminderAt, isNull);
      // Anciennes données sans la clé.
      expect(UserDemarcheStepStatus.fromJson({'stepOrder': 1}).reminderAt, isNull);
    });
  });

  group('réglages', () {
    setUpAll(() async {
      await Hive.close();
      final dir = await Directory.systemTemp.createTemp('amiin_notif_');
      Hive.init(dir.path);
      await settingsService.init();
    });

    test('résumé et conseil actifs par défaut, réglages de l\'appareil', () {
      expect(settingsService.notifMorningBrief, isTrue);
      expect(settingsService.notifDailyTip, isTrue);
      expect(settingsService.notifPermissionAsked, isFalse);
      for (final k in ['notif_morning_brief', 'notif_daily_tip', 'notif_permission_asked']) {
        expect(SettingsService.accountKeys, isNot(contains(k)));
      }
    });
  });

  test('le chat crée ses rendez-vous avec un rappel de 30 min par défaut', () {
    final src = File('lib/services/chat_controller.dart').readAsStringSync();
    expect(src, contains("(action.input['reminder_minutes'] as num?)?.toInt() ?? 30"));
  });
}
