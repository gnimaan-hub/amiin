// Profil utilisateur envoyé à Amiin (Réglages › Mon profil).
//
// Le chat ignorait le profil : la plomberie existait, mais rien ne garantissait
// que chaque champ saisi arrivait dans `client_context.profile`. Ces tests
// vérifient le contenu et les bornes du payload, alignées sur ClientProfile
// (amiin_api.py) — au-delà, le serveur rejetterait la requête entière.

import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:hive/hive.dart';

import 'package:amiin_app_flutter/services/settings_service.dart';
import 'package:amiin_app_flutter/services/user_scope.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  setUp(() async {
    await Hive.close();
    final dir = await Directory.systemTemp.createTemp('amiin_profil_');
    Hive.init(dir.path);
    userScope.ensureReady = () async {};
    await settingsService.init();
    await settingsService.openAccount('compte-test');
    await settingsService.clearAll();
  });

  test('un profil vierge ne transmet que des champs vides', () {
    final p = settingsService.profileContextPayload;
    expect(p['display_name'], '');
    expect(p.containsKey('birth_year'), isFalse);
    expect(p.containsKey('children_count'), isFalse);
    expect(p['languages'], isEmpty);
    expect(p['favorite_topics'], isEmpty);
    // Les deux réglages à valeur par défaut explicite partent quand même :
    // le serveur en déduit le vouvoiement et la lecture standard.
    expect(p['address_style'], 'vous');
    expect(p['reading_level'], 'standard');
  });

  test('chaque champ saisi arrive dans le payload', () {
    settingsService
      ..profileFirstname = 'Fatouma'
      ..profileLastname = 'Omar'
      ..profileNickname = 'Fatou'
      ..profileBirthYear = 1992
      ..profileProfession = 'institutrice'
      ..profileEmployment = 'employee'
      ..profileSector = 'public'
      ..profileCity = 'Djibouti-ville'
      ..profileDistrict = 'Balbala'
      ..profileFamily = 'married'
      ..profileChildren = 3
      ..profileNativeLanguage = 'Somali'
      ..profileLanguages = ['Somali', 'Français']
      ..profileReadingLevel = 'easy'
      ..profileAddressStyle = 'tu'
      ..profileAbout = 'Je prépare un concours.'
      ..profilePhone = '+253 77 00 00 00'
      ..favoriteTopics = ['Éducation & formation'];

    final p = settingsService.profileContextPayload;
    expect(p['display_name'], 'Fatouma Omar');
    expect(p['nickname'], 'Fatou');
    expect(p['birth_year'], 1992);
    expect(p['profession'], 'institutrice');
    expect(p['employment'], 'employee');
    expect(p['sector'], 'public');
    expect(p['city'], 'Djibouti-ville');
    expect(p['district'], 'Balbala');
    expect(p['family_status'], 'married');
    expect(p['children_count'], 3);
    expect(p['native_language'], 'Somali');
    expect(p['languages'], ['Somali', 'Français']);
    expect(p['reading_level'], 'easy');
    expect(p['address_style'], 'tu');
    expect(p['about'], 'Je prépare un concours.');
    expect(p['phone'], '+253 77 00 00 00');
    expect(p['favorite_topics'], ['Éducation & formation']);
  });

  test('zéro enfant est transmis, « non précisé » ne l\'est pas', () {
    settingsService.profileChildren = 0;
    expect(settingsService.profileContextPayload['children_count'], 0);
    settingsService.profileChildren = null;
    expect(settingsService.profileContextPayload.containsKey('children_count'),
        isFalse);
  });

  test('les champs trop longs sont coupés aux bornes du serveur', () {
    settingsService
      ..profileAbout = 'x' * 900
      ..profileNickname = 'y' * 90
      ..profileCity = 'z' * 90
      ..profileProfession = 'p' * 200
      ..profileLanguages = List.generate(12, (i) => 'langue$i')
      ..favoriteTopics = List.generate(20, (i) => 'sujet$i');

    final p = settingsService.profileContextPayload;
    expect((p['about'] as String).length, 400);
    expect((p['nickname'] as String).length, 40);
    expect((p['city'] as String).length, 60);
    expect((p['profession'] as String).length, 80);
    expect((p['languages'] as List).length, 6);
    expect((p['favorite_topics'] as List).length, 10);
  });

  test('une année de naissance aberrante n\'est pas transmise', () {
    // Le serveur refuse hors [1900, 2100] et rejetterait toute la requête.
    settingsService.profileBirthYear = 1800;
    expect(settingsService.profileContextPayload.containsKey('birth_year'),
        isFalse);
    settingsService.profileBirthYear = 1992;
    expect(settingsService.profileContextPayload['birth_year'], 1992);
  });

  test('le profil appartient au compte, pas à l\'appareil', () async {
    settingsService.profileFirstname = 'Fatouma';
    settingsService.profileCity = 'Balbala';
    await settingsService.openAccount('autre-compte');
    expect(settingsService.profileFirstname, '');
    expect(settingsService.profileCity, '');
    await settingsService.openAccount('compte-test');
    expect(settingsService.profileFirstname, 'Fatouma');
    expect(settingsService.profileCity, 'Balbala');
  });

  test('tous les nouveaux champs sont déclarés comme clés de compte', () {
    // Une clé oubliée dans accountKeys serait stockée sur l'appareil et
    // partagée entre les comptes du même téléphone.
    const nouvelles = [
      'profile_nickname', 'profile_city', 'profile_district', 'profile_family',
      'profile_children', 'profile_sector', 'profile_languages',
      'profile_reading_level', 'profile_address_style', 'profile_about',
    ];
    for (final k in nouvelles) {
      expect(SettingsService.accountKeys, contains(k), reason: k);
    }
  });

  test('les centres d\'intérêt restent la même clé qu\'avant le déplacement',
      () {
    // Ils ont quitté « Comportement d'Amiin » pour « Mon profil » : la clé
    // Hive ne change pas, les choix déjà faits sont conservés.
    expect(SettingsService.accountKeys, contains('favorite_topics'));
    settingsService.favoriteTopics = ['Santé'];
    expect(settingsService.favoriteTopics, ['Santé']);
  });
}
