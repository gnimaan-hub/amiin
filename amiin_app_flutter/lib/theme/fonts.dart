// ─── Amiin Design Tokens ── Catalogue des polices ───────────────────────────
// Source unique de vérité du réglage « Police principale »
// (Réglages › Texte & accessibilité). `FontFamily` (typography.dart) et le
// `ThemeData` (themes.dart) résolvent tous les deux leurs familles ici, pour
// que le choix de l'utilisateur s'applique PARTOUT et pas seulement aux
// widgets Material qui lisent le textTheme.
//
// Chaque police déclare deux familles :
//   `ui`   — titres, labels, navigation (ex-FontFamily.geo*)
//   `body` — corps de texte et réponses d'Amiin (ex-FontFamily.sans*)
// Elles peuvent être identiques : pour les polices d'accessibilité, une seule
// famille sur tout l'écran est préférable (moins de variations de formes).

import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';

/// Signature des fabriques `GoogleFonts.xxx()` dont on ne garde que le poids.
typedef FamilyResolver = TextStyle Function({FontWeight? fontWeight});

class AmiinFont {
  final String id;
  final String label;
  final String subtitle;

  /// `true` quand la police est conçue pour les troubles de la lecture ou
  /// de la vision : l'écran de réglages l'annonce avec un badge.
  final bool inclusive;

  final FamilyResolver _ui;
  final FamilyResolver _body;

  const AmiinFont({
    required this.id,
    required this.label,
    required this.subtitle,
    required FamilyResolver ui,
    required FamilyResolver body,
    this.inclusive = false,
  })  : _ui = ui,
        _body = body;

  /// Nom de famille Flutter pour les titres / l'interface.
  String ui([FontWeight weight = FontWeight.w400]) =>
      _ui(fontWeight: weight).fontFamily ?? '';

  /// Nom de famille Flutter pour le corps de texte.
  String body([FontWeight weight = FontWeight.w400]) =>
      _body(fontWeight: weight).fontFamily ?? '';
}

class AmiinFonts {
  /// Police par défaut d'Amiin : Inter pour l'interface, DM Sans pour le corps.
  static const String defaultId = 'dmsans';

  static final List<AmiinFont> all = [
    AmiinFont(
      id: 'dmsans',
      label: 'Amiin',
      subtitle: 'Inter + DM Sans — l\'identité d\'Amiin',
      ui: GoogleFonts.inter,
      body: GoogleFonts.dmSans,
    ),
    AmiinFont(
      id: 'atkinson',
      label: 'Atkinson Hyperlegible',
      subtitle: 'Basse vision — lettres impossibles à confondre '
          '(conçue par le Braille Institute)',
      ui: GoogleFonts.atkinsonHyperlegible,
      body: GoogleFonts.atkinsonHyperlegible,
      inclusive: true,
    ),
    AmiinFont(
      id: 'lexend',
      label: 'Lexend',
      subtitle: 'Dyslexie — formes très ouvertes, lecture plus fluide',
      ui: GoogleFonts.lexend,
      body: GoogleFonts.lexend,
      inclusive: true,
    ),
    AmiinFont(
      id: 'andika',
      label: 'Andika',
      subtitle: 'Apprentissage de la lecture — un a, un g et un l distincts',
      ui: GoogleFonts.andika,
      body: GoogleFonts.andika,
      inclusive: true,
    ),
    AmiinFont(
      id: 'opensans',
      label: 'Open Sans',
      subtitle: 'Espacement généreux, très grande lisibilité à petite taille',
      ui: GoogleFonts.openSans,
      body: GoogleFonts.openSans,
      inclusive: true,
    ),
    AmiinFont(
      id: 'noto',
      label: 'Noto Sans',
      subtitle: 'Multilingue — couvre l\'arabe, le somali et l\'afar',
      ui: GoogleFonts.notoSans,
      body: GoogleFonts.notoSans,
    ),
  ];

  static final Map<String, AmiinFont> _byId = {for (final f in all) f.id: f};

  /// Police correspondant à l'identifiant stocké dans les réglages ; retombe
  /// sur la police par défaut pour un identifiant inconnu (ancienne version
  /// de l'app, réglage effacé…).
  static AmiinFont byId(String? id) => _byId[id] ?? _byId[defaultId]!;
}
