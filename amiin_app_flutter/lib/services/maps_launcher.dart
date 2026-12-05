// ─── MapsLauncher ────────────────────────────────────────────────────────────
// Ouvre un lieu dans Google Maps : itinéraire, fiche du lieu (avis, horaires,
// photos) ou copie de l'adresse.
//
// On passe par les « Google Maps URLs » (api=1), le seul format officiellement
// stable et multiplateforme : sur Android/iOS le lien est capté par
// l'application Maps si elle est installée, sinon il s'ouvre dans le
// navigateur. Aucune clé d'API n'est nécessaire et rien n'est envoyé à Google
// avant que l'utilisateur ne tape.

import 'package:flutter/services.dart';
import 'package:url_launcher/url_launcher.dart';

class MapsPlace {
  /// Nom du lieu — ce qui donne la fiche Google (avis, horaires, photos).
  final String name;
  final String? street;
  final String? district;
  final String? city;
  final double? lat;
  final double? lng;

  const MapsPlace({
    required this.name,
    this.street,
    this.district,
    this.city,
    this.lat,
    this.lng,
  });

  bool get hasCoordinates => lat != null && lng != null;

  /// Adresse lisible, telle qu'affichée et telle que copiée.
  String get addressLine => [street, district, city]
      .map((p) => (p ?? '').trim())
      .where((p) => p.isNotEmpty)
      .join(', ');

  /// Requête texte pour Google : nom + adresse + pays, afin de ne pas tomber
  /// sur un homonyme à l'autre bout du monde.
  String get searchQuery {
    final parts = <String>[
      name.trim(),
      ...[street, district, city]
          .map((p) => (p ?? '').trim())
          .where((p) => p.isNotEmpty && !name.toLowerCase().contains(p.toLowerCase())),
      'Djibouti',
    ];
    return parts.where((p) => p.isNotEmpty).join(', ');
  }

  /// Destination d'un itinéraire : les coordonnées quand on les a (elles
  /// mènent au bon point même pour un lieu non référencé par Google),
  /// sinon la recherche texte.
  String get _destination =>
      hasCoordinates ? '$lat,$lng' : searchQuery;
}

enum MapsLaunchResult { ok, noAppFound, nothingToOpen }

class MapsLauncher {
  const MapsLauncher._();

  /// Itinéraire depuis la position actuelle de l'utilisateur.
  /// `origin` est volontairement omis : Maps part du GPS du téléphone, donc
  /// l'app n'a pas besoin de transmettre la position de l'utilisateur.
  static Future<MapsLaunchResult> directions(MapsPlace place) {
    if (!place.hasCoordinates && place.searchQuery.trim() == 'Djibouti') {
      return Future.value(MapsLaunchResult.nothingToOpen);
    }
    return _open(Uri.https('www.google.com', '/maps/dir/', {
      'api': '1',
      'destination': place._destination,
      'travelmode': 'driving',
    }));
  }

  /// Fiche du lieu dans Google Maps (avis, horaires, photos, téléphone).
  /// La recherche se fait par nom : c'est elle qui ouvre la fiche, alors que
  /// des coordonnées seules n'affichent qu'une épingle sans informations.
  static Future<MapsLaunchResult> place(MapsPlace place) {
    final query = place.searchQuery.trim();
    if (query.isEmpty || query == 'Djibouti') {
      if (!place.hasCoordinates) return Future.value(MapsLaunchResult.nothingToOpen);
    }
    return _open(Uri.https('www.google.com', '/maps/search/', {
      'api': '1',
      'query': query == 'Djibouti' ? '${place.lat},${place.lng}' : query,
    }));
  }

  /// Copie l'adresse dans le presse-papier (utile pour un taxi, un SMS…).
  static Future<void> copyAddress(MapsPlace place) {
    final text = place.addressLine.isEmpty
        ? place.searchQuery
        : '${place.name} — ${place.addressLine}';
    return Clipboard.setData(ClipboardData(text: text));
  }

  static Future<MapsLaunchResult> _open(Uri uri) async {
    // externalApplication : laisse Android/iOS donner la main à l'app Maps
    // plutôt que d'ouvrir une vue web intégrée.
    final ok = await launchUrl(uri, mode: LaunchMode.externalApplication);
    return ok ? MapsLaunchResult.ok : MapsLaunchResult.noAppFound;
  }
}
