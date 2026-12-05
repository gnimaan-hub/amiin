// Réglage « Police principale » (Réglages › Texte & accessibilité).
//
// Le réglage était stocké mais sans effet : tous les écrans passent par
// TextStyles.*, qui codait DM Sans en dur. Ces tests verrouillent le fait que
// le choix de l'utilisateur descend jusqu'aux familles effectivement utilisées.

import 'dart:async';
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:hive/hive.dart';

import 'package:amiin_app_flutter/services/settings_service.dart';
import 'package:amiin_app_flutter/theme/fonts.dart';
import 'package:amiin_app_flutter/theme/themes.dart';
import 'package:amiin_app_flutter/theme/typography.dart';

/// Exécute [corps] dans une zone qui absorbe les échecs de chargement de police.
///
/// `GoogleFonts.x()` rend immédiatement le nom de famille — ce que ces tests
/// vérifient — mais lance en parallèle le téléchargement du fichier. Les tests
/// n'ont pas de réseau : ces téléchargements échouent et, sans gestionnaire,
/// remontent comme erreurs asynchrones non gérées qui font échouer le test.
/// Une zone dédiée les intercepte, comme google_fonts les journalise sans lever
/// sur un téléphone hors ligne.
Future<void> sansReseau(Future<void> Function() corps) {
  final fini = Completer<void>();
  runZonedGuarded(() async {
    try {
      await corps();
      if (!fini.isCompleted) fini.complete();
    } catch (e, pile) {
      if (!fini.isCompleted) fini.completeError(e, pile);
    }
  }, (erreur, pile) {
    // Échec de téléchargement d'une police : attendu ici. Une erreur d'une autre
    // nature n'est pas masquée — elle est déjà remontée par le try/catch.
  });
  return fini.future;
}

void main() {
  // google_fonts lit les assets du bundle avant toute tentative de
  // téléchargement : sans binding initialisé, chaque appel lève.
  TestWidgetsFlutterBinding.ensureInitialized();

  setUpAll(() async {
    await Hive.close();
    final dir = await Directory.systemTemp.createTemp('amiin_fonts_');
    Hive.init(dir.path);
    await settingsService.init();
  });

  tearDown(() => settingsService.font = AmiinFonts.defaultId);

  group('catalogue des polices', () {
    test("la police par défaut garde l'identité d'Amiin (Inter + DM Sans)",
        () => sansReseau(() async {
              final f = AmiinFonts.byId(AmiinFonts.defaultId);
              expect(f.ui(), contains('Inter'));
              expect(f.body(), contains('DMSans'));
            }));

    test('un identifiant inconnu retombe sur la police par défaut', () {
      // Réglage écrit par une version future, ou valeur corrompue.
      expect(AmiinFonts.byId('police-inexistante').id, AmiinFonts.defaultId);
      expect(AmiinFonts.byId(null).id, AmiinFonts.defaultId);
    });

    test('les anciens identifiants restent valides', () {
      // 'opensans' et 'noto' existaient avant le catalogue : un utilisateur qui
      // les avait choisis ne doit pas être ramené à la police par défaut.
      for (final id in ['dmsans', 'opensans', 'noto']) {
        expect(AmiinFonts.byId(id).id, id);
      }
    });

    test('au moins trois polices sont annoncées « lecture facilitée »', () {
      expect(AmiinFonts.all.where((f) => f.inclusive).length,
          greaterThanOrEqualTo(3));
    });

    test('chaque police déclare un identifiant, un libellé et des familles',
        () => sansReseau(() async {
              final ids = AmiinFonts.all.map((f) => f.id).toSet();
              expect(ids.length, AmiinFonts.all.length,
                  reason: 'identifiant en double');
              for (final f in AmiinFonts.all) {
                expect(f.label, isNotEmpty);
                expect(f.subtitle, isNotEmpty);
                expect(f.ui(), isNotEmpty);
                expect(f.body(), isNotEmpty);
              }
            }));

    test('les poids demandés donnent des familles distinctes',
        () => sansReseau(() async {
              // google_fonts charge une famille par variante : sans cela, le gras
              // des titres serait synthétisé par le moteur au lieu d'être la
              // vraie coupe dessinée.
              final f = AmiinFonts.byId('lexend');
              expect(f.ui(FontWeight.w400), isNot(f.ui(FontWeight.w700)));
            }));
  });

  group('le réglage atteint les styles de texte', () {
    test('TextStyles suit la police choisie', () => sansReseau(() async {
          settingsService.font = 'atkinson';
          expect(FontFamily.sans, contains('AtkinsonHyperlegible'));
          expect(FontFamily.geoBold, contains('AtkinsonHyperlegible'));

          settingsService.font = 'lexend';
          expect(FontFamily.sans, contains('Lexend'));

          settingsService.font = AmiinFonts.defaultId;
          expect(FontFamily.sans, contains('DMSans'));
          expect(FontFamily.geo, contains('Inter'));
        }));

    test('la police mono ne change pas avec le réglage',
        () => sansReseau(() async {
              // Les références légales ont besoin d'une largeur fixe, quelle que
              // soit la police d'interface.
              final avant = FontFamily.mono;
              settingsService.font = 'andika';
              expect(FontFamily.mono, avant);
            }));

    test('le ThemeData suit aussi le réglage', () => sansReseau(() async {
          final theme =
              AmiinThemes.forVariant(AmiinThemeVariant.terre, 'atkinson');
          expect(theme.textTheme.bodyMedium!.fontFamily,
              contains('AtkinsonHyperlegible'));
          expect(theme.textTheme.titleLarge!.fontFamily,
              contains('AtkinsonHyperlegible'));
        }));

    test('changer de police notifie les widgets', () {
      var notifications = 0;
      void ecouteur() => notifications++;
      settingsService.addListener(ecouteur);
      settingsService.font = 'noto';
      settingsService.removeListener(ecouteur);
      expect(notifications, greaterThan(0));
    });
  });
}
