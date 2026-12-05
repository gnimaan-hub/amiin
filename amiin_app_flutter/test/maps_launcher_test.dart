// Ouverture d'une adresse de l'annuaire dans Google Maps.
//
// Le but de ces tests est la construction des URL : une destination mal formée
// envoie l'utilisateur à l'autre bout du monde, ou n'ouvre rien. Le lancement
// lui-même (url_launcher) n'est pas testable hors appareil.

import 'package:flutter_test/flutter_test.dart';

import 'package:amiin_app_flutter/services/maps_launcher.dart';

void main() {
  const avecGps = MapsPlace(
    name: 'Signatures Restaurant',
    street: 'Heron',
    district: 'Port',
    city: 'Djibouti-ville',
    lat: 11.6093619,
    lng: 43.1468966,
  );

  const sansGps = MapsPlace(
    name: 'Préfecture de Djibouti',
    street: '',
    district: 'Centre-ville',
    city: 'Djibouti-ville',
  );

  const vide = MapsPlace(name: '');

  group('adresse affichée et copiée', () {
    test('les parties vides ne laissent pas de virgules orphelines', () {
      expect(sansGps.addressLine, 'Centre-ville, Djibouti-ville');
      expect(avecGps.addressLine, 'Heron, Port, Djibouti-ville');
      expect(vide.addressLine, '');
    });
  });

  group('requête de recherche', () {
    test('le nom est suivi de l\'adresse et du pays', () {
      // Sans « Djibouti », Maps propose volontiers un homonyme ailleurs.
      expect(sansGps.searchQuery,
          'Préfecture de Djibouti, Centre-ville, Djibouti-ville, Djibouti');
    });

    test('une partie déjà contenue dans le nom n\'est pas répétée', () {
      const s = MapsPlace(
          name: 'Mairie de Balbala', district: 'Balbala', city: 'Djibouti-ville');
      expect(s.searchQuery, 'Mairie de Balbala, Djibouti-ville, Djibouti');
    });

    test('un lieu sans nom ni adresse ne donne que le pays', () {
      expect(vide.searchQuery, 'Djibouti');
    });
  });

  group('coordonnées', () {
    test('hasCoordinates distingue les deux cas', () {
      expect(avecGps.hasCoordinates, isTrue);
      expect(sansGps.hasCoordinates, isFalse);
    });
  });

  group('rien à ouvrir', () {
    test('un lieu sans nom, sans adresse et sans GPS est refusé', () async {
      // 603 des 899 entrées de l'annuaire sont géolocalisées ; les autres
      // doivent au moins avoir un nom, sinon on n'ouvre pas Maps sur « Djibouti ».
      expect(await MapsLauncher.directions(vide), MapsLaunchResult.nothingToOpen);
    });
  });
}
