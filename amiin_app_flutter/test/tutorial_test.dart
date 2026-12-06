// Didacticiel de première connexion : déclenchement unique, navigation
// Suivant / Passer, et cohérence des étapes avec les écrans.

import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:hive/hive.dart';

import 'package:amiin_app_flutter/services/settings_service.dart';
import 'package:amiin_app_flutter/tutorial/tutorial_controller.dart';
import 'package:amiin_app_flutter/tutorial/tutorial_steps.dart';

const _steps = [
  TutorialStep(chapter: TutorialChapter.welcome, title: 'A', body: 'a'),
  TutorialStep(chapter: TutorialChapter.chat, title: 'B', body: 'b'),
  TutorialStep(chapter: TutorialChapter.finish, title: 'C', body: 'c'),
];

/// Laisse l'étape s'installer (changement d'écran simulé).
Future<void> _settle() =>
    Future<void>.delayed(const Duration(milliseconds: 250));

void main() {
  setUpAll(() async {
    await Hive.close();
    final dir = await Directory.systemTemp.createTemp('amiin_tutorial_');
    Hive.init(dir.path);
    await settingsService.init();
    await settingsService.openAccount('test');
  });

  setUp(() => settingsService.tutorialPending = false);

  test('le didacticiel est une préférence du compte, pas de l\'appareil', () {
    expect(SettingsService.accountKeys, contains('tutorial_pending'));
  });

  test('ne démarre seul que pour un compte tout juste créé', () async {
    final c = TutorialController(steps: _steps);
    c.maybeStartForNewAccount();
    expect(c.active, isFalse);

    settingsService.tutorialPending = true;
    c.maybeStartForNewAccount();
    expect(c.active, isTrue);
    expect(c.index, 0);
    await _settle();
    expect(c.settling, isFalse);
  });

  test(
    'Suivant avance, la barre progresse, la dernière étape termine',
    () async {
      settingsService.tutorialPending = true;
      final c = TutorialController(steps: _steps)..start();
      await _settle();
      expect(c.progress, closeTo(1 / 3, 1e-9));

      c.next();
      await _settle();
      expect(c.index, 1);
      expect(c.progress, closeTo(2 / 3, 1e-9));

      c.next();
      await _settle();
      expect(c.isLast, isTrue);

      c.next(); // « Commencer »
      expect(c.active, isFalse);
      expect(settingsService.tutorialPending, isFalse);
    },
  );

  test('Suivant est ignoré tant que l\'étape s\'installe', () async {
    final c = TutorialController(steps: _steps)..start();
    expect(c.settling, isTrue);
    c.next();
    expect(c.index, 0);
    await _settle();
    c.next();
    expect(c.index, 1);
  });

  test('Passer quitte le didacticiel et ne le relance plus', () async {
    settingsService.tutorialPending = true;
    final c = TutorialController(steps: _steps)..start();
    await _settle();
    c.skip();
    expect(c.active, isFalse);
    expect(settingsService.tutorialPending, isFalse);
    c.maybeStartForNewAccount();
    expect(c.active, isFalse);
  });

  test(
    'le didacticiel se rejoue depuis le début (Paramètres › Support)',
    () async {
      final c = TutorialController(steps: _steps)..start();
      await _settle();
      c.next();
      await _settle();
      c.skip();
      c.start();
      expect(c.active, isTrue);
      expect(c.index, 0);
    },
  );

  group('parcours réel', () {
    test(
      'commence par la présentation et finit par le message de bonne utilisation',
      () {
        expect(tutorialSteps.first.chapter, TutorialChapter.welcome);
        expect(tutorialSteps.last.chapter, TutorialChapter.finish);
        expect(tutorialSteps.last.title, contains('Bonne utilisation'));
      },
    );

    test('couvre les chapitres demandés, dans l\'ordre', () {
      final order = <TutorialChapter>[];
      for (final s in tutorialSteps) {
        if (order.isEmpty || order.last != s.chapter) order.add(s.chapter);
      }
      expect(order, TutorialChapter.values);
    });

    test('chaque élément visé existe bien dans l\'interface', () {
      final sources = Directory('lib')
          .listSync(recursive: true)
          .whereType<File>()
          .where(
            (f) => f.path.endsWith('.dart') && !f.path.contains('tutorial'),
          )
          .map((f) => f.readAsStringSync())
          .join('\n');
      for (final s in tutorialSteps) {
        final a = s.anchor;
        if (a == null) continue;
        // Les onglets sont ancrés par index ('nav.$i' dans la barre).
        if (a.startsWith('nav.')) {
          expect(sources, contains("id: 'nav.\$i'"));
          continue;
        }
        final ok =
            sources.contains("id: '$a'") || sources.contains("anchor: '$a'");
        expect(ok, isTrue, reason: 'ancre « $a » introuvable');
      }
    });
  });
}
