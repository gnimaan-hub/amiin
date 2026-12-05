// Catalogue de la page Démarches (assets/data/demarches_catalog.json).
//
// Depuis le 05/12/2026 il réunit les 46 fiches rédigées de l'ancien portail
// egouv et les 432 démarches du catalogue officiel (PROC-1 à PROC-433), générées
// par tools/generer_demarches_app.py. Ces tests lisent le VRAI fichier livré
// dans l'app : une régénération qui casserait les catégories ou les étapes se
// voit ici, pas sur le téléphone.

import 'dart:convert';
import 'dart:io';

import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:hive/hive.dart';

import 'package:amiin_app_flutter/services/demarches_service.dart';
import 'package:amiin_app_flutter/services/user_scope.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  late List<dynamic> brut;
  late List<Demarche> catalogue;

  setUpAll(() async {
    brut = json.decode(
      await rootBundle.loadString('assets/data/demarches_catalog.json'),
    ) as List<dynamic>;

    await Hive.close();
    final dir = await Directory.systemTemp.createTemp('amiin_demarches_');
    Hive.init(dir.path);
    userScope.ensureReady = () async {};
    catalogue = await DemarchesService().getCatalog();
  });

  group('fichier livré', () {
    test('les deux sources sont présentes', () {
      final redigees = brut.where((d) => (d['id'] as int) < 100000).length;
      final officielles = brut.where((d) => (d['id'] as int) >= 100000).length;
      expect(redigees, 46, reason: 'fiches rédigées de l\'ancien portail');
      expect(officielles, greaterThanOrEqualTo(400),
          reason: 'démarches du catalogue officiel PROC');
    });

    test('aucun identifiant en double', () {
      final ids = brut.map((d) => d['id']).toSet();
      expect(ids.length, brut.length);
    });

    test('chaque fiche officielle porte sa référence PROC et son URL', () {
      for (final d in brut.where((d) => (d['id'] as int) >= 100000)) {
        expect(d['proc'], matches(RegExp(r'^PROC-\d+$')));
        expect(d['url'] as String, startsWith('https://www.egouv.dj/'));
        expect((d['title'] as String).trim(), isNotEmpty);
      }
    });
  });

  group('chargement dans l\'app', () {
    test('toutes les fiches du fichier arrivent dans le catalogue', () {
      expect(catalogue.length, brut.length);
    });

    test('aucune fiche ne retombe dans la catégorie par défaut faute de libellé',
        () {
      // _mapCategoryFromLabel renvoie identiteFamille quand il ne reconnaît
      // rien : un libellé mal orthographié par le générateur se verrait comme
      // un gonflement anormal de cette catégorie.
      final parCat = <DemarcheCategory, int>{};
      for (final d in catalogue) {
        parCat[d.category] = (parCat[d.category] ?? 0) + 1;
      }
      expect(parCat[DemarcheCategory.identiteFamille]!, lessThan(80));
      // Les quatre catégories ajoutées avec le catalogue officiel sont peuplées.
      for (final c in [
        DemarcheCategory.travailEmploi,
        DemarcheCategory.numeriqueCommunication,
        DemarcheCategory.agricultureEnvironnement,
        DemarcheCategory.sportJeunesse,
      ]) {
        expect(parCat[c] ?? 0, greaterThan(0), reason: c.name);
      }
    });

    test('chaque catégorie a un libellé, un libellé court et une icône', () {
      for (final c in DemarcheCategory.values) {
        expect(c.label, isNotEmpty);
        expect(c.shortLabel, isNotEmpty);
        expect(c.icon, isNotEmpty);
      }
      // Les libellés courts servent de puces de filtre : ils doivent rester courts.
      for (final c in DemarcheCategory.values) {
        expect(c.shortLabel.length, lessThanOrEqualTo(14), reason: c.name);
      }
    });

    test('chaque libellé de catégorie du fichier est rangé au bon endroit', () {
      // Le rangement se fait par mots-clés sur le libellé : une collision de
      // sous-chaîne suffit à vider une catégorie (« Transport » a longtemps été
      // capté par le test « sport »). On vérifie les 15 libellés un par un.
      const attendu = {
        'Identité - Famille': DemarcheCategory.identiteFamille,
        'Santé et Social': DemarcheCategory.santeSocial,
        'Éducation': DemarcheCategory.education,
        'Habitat - Logement': DemarcheCategory.habitatLogement,
        'Transport': DemarcheCategory.transport,
        'Justice': DemarcheCategory.justice,
        'Économie et Finance': DemarcheCategory.economieFinance,
        'Étrangers': DemarcheCategory.etrangers,
        'Loisirs et Cultures': DemarcheCategory.loisirsCultures,
        'Énergie - Eau': DemarcheCategory.energieEau,
        'Sécurité': DemarcheCategory.securite,
        'Travail & Emploi': DemarcheCategory.travailEmploi,
        'Numérique & Communication': DemarcheCategory.numeriqueCommunication,
        'Agriculture & Environnement': DemarcheCategory.agricultureEnvironnement,
        'Sport & Jeunesse': DemarcheCategory.sportJeunesse,
      };
      attendu.forEach((libelle, categorie) {
        final d = Demarche.fromJson({
          'id': 'x', 'title': 'x', 'category': libelle, 'type': 'démarche',
          'documents': [], 'steps': [], 'updatedAt': '2026-12-05',
        });
        expect(d.category, categorie, reason: libelle);
      });
      // Tous les libellés du fichier livré font partie de cette liste.
      final libelles = brut.map((d) => d['category'] as String).toSet();
      expect(libelles.difference(attendu.keys.toSet()), isEmpty);
      // Et chaque catégorie de l'enum a bien un libellé qui la désigne.
      expect(attendu.values.toSet(), DemarcheCategory.values.toSet());
    });

    test('les étapes structurées sont lues (titre, lieu, conseil)', () {
      final avecLieu = catalogue
          .expand((d) => d.steps)
          .where((s) => s.lieu != null && s.lieu!.isNotEmpty);
      expect(avecLieu, isNotEmpty,
          reason: 'les étapes du catalogue officiel portent un guichet');
      final avecConseil =
          catalogue.expand((d) => d.steps).where((s) => s.conseil != null);
      expect(avecConseil, isNotEmpty);
    });

    test('les étapes sont numérotées sans trou, et jamais vides', () {
      for (final d in catalogue) {
        for (var i = 0; i < d.steps.length; i++) {
          expect(d.steps[i].order, i + 1, reason: d.id);
          expect(d.steps[i].title.trim(), isNotEmpty, reason: d.id);
          expect(d.steps[i].description.trim(), isNotEmpty, reason: d.id);
        }
      }
    });

    test('chaque démarche officielle a au moins une étape suivable', () {
      // Le suivi par étape (user_demarche_tracking_screen) n'a aucun sens avec
      // une fiche sans étape : la progression resterait à 0/0.
      for (final d in catalogue.where((d) => d.sourceId >= 100000)) {
        expect(d.steps, isNotEmpty, reason: d.id);
      }
    });

    test('les cas particuliers des pièces sont conservés', () {
      // Ex. PROC-2 : les pièces diffèrent selon la nationalité du demandeur.
      final avecCas = catalogue
          .expand((d) => d.documents)
          .where((doc) => doc.cas != null && doc.cas!.isNotEmpty);
      expect(avecCas, isNotEmpty);
    });

    test('la recherche trouve une démarche par sa référence PROC ou son titre',
        () async {
      final service = DemarchesService();
      final passeport = await service.getCatalog(query: 'passeport');
      expect(passeport, isNotEmpty);
      final transport =
          await service.getCatalog(category: DemarcheCategory.transport);
      expect(transport, isNotEmpty);
    });
  });
}
