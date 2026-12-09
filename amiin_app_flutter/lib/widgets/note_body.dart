// ─── Rendu du corps d'une note ───────────────────────────────────────────────
// Les notes qu'Amiin rédige sont du markdown (titres de section, puces, gras,
// références d'articles). Elles étaient affichées en Text brut : un seul bloc
// gris, titres et puces compris, illisible. Ce fichier tient le rendu à un
// seul endroit — l'écran de détail et la carte d'aperçu s'en servent tous les
// deux, et une note écrite à la main en texte simple y reste correcte.

import 'package:flutter/material.dart';
import 'package:flutter_markdown/flutter_markdown.dart';
import 'package:url_launcher/url_launcher.dart';

import '../theme/spacing.dart';
import '../theme/themes.dart';
import '../theme/typography.dart';

/// Feuille de style markdown d'une note : hiérarchie nette, interlignes
/// respirants, repères (sources, articles) en mono.
MarkdownStyleSheet noteMarkdownStyleSheet(BuildContext context,
    {double fontSize = 15}) {
  final ac = context.ac;
  return MarkdownStyleSheet(
    p: TextStyles.body(context).copyWith(fontSize: fontSize, height: 1.6),
    pPadding: const EdgeInsets.only(bottom: 2),

    // Titre de premier niveau : rare dans une note, traité comme un titre
    // d'écran pour qu'un `# Titre` collé depuis ailleurs reste lisible.
    h1: TextStyles.displayTitle(context).copyWith(fontSize: 20),
    h1Padding: const EdgeInsets.only(top: Spacing.lg, bottom: Spacing.xs),

    // Les sections d'une note (## Objet, ## À préparer…) : petites capitales
    // à l'accent secrétariat, précédées d'air. C'est ce qui donne à la note
    // une mise en page au lieu d'un pavé.
    h2: TextStyles.cardTitle(context).copyWith(
      fontSize: 11,
      color: ac.secretariatAccentDark,
      letterSpacing: 1.1,
      fontFamily: FontFamily.geoBold,
    ),
    h2Padding: const EdgeInsets.only(top: Spacing.lg, bottom: Spacing.xs),

    h3: TextStyles.cardTitle(context).copyWith(
        fontSize: fontSize, fontFamily: FontFamily.geoBold),
    h3Padding: const EdgeInsets.only(top: Spacing.md, bottom: 2),
    h4: TextStyles.cardTitle(context)
        .copyWith(fontSize: fontSize - 1, fontFamily: FontFamily.geoBold),
    h4Padding: const EdgeInsets.only(top: Spacing.sm, bottom: 2),
    h5: TextStyles.cardTitle(context).copyWith(fontSize: fontSize - 1),
    h6: TextStyles.cardTitle(context).copyWith(fontSize: fontSize - 2),

    strong: TextStyles.body(context).copyWith(
        fontSize: fontSize, height: 1.6, fontFamily: FontFamily.sansBold),
    em: TextStyles.body(context)
        .copyWith(fontSize: fontSize, height: 1.6, fontStyle: FontStyle.italic),
    a: TextStyles.body(context).copyWith(
      fontSize: fontSize,
      color: ac.secretariatAccent,
      decoration: TextDecoration.underline,
      decorationColor: ac.secretariatAccent.withValues(alpha: 0.4),
    ),

    listBullet: TextStyles.body(context).copyWith(
        fontSize: fontSize, height: 1.6, color: ac.secretariatAccent),
    listBulletPadding: const EdgeInsets.only(right: Spacing.sm, top: 1),
    listIndent: 20,
    blockSpacing: Spacing.sm,

    // Référence citée : filet d'accent à gauche, comme dans les réponses.
    blockquote: TextStyles.body(context)
        .copyWith(fontSize: fontSize - 1, height: 1.5, color: ac.midTone),
    blockquotePadding: const EdgeInsets.fromLTRB(Spacing.md, 2, Spacing.sm, 2),
    blockquoteDecoration: BoxDecoration(
      border: Border(
        left: BorderSide(color: ac.secretariatAccent.withValues(alpha: 0.5), width: 2.5),
      ),
    ),

    code: TextStyle(
      fontFamily: FontFamily.mono,
      fontSize: fontSize - 3,
      color: ac.secretariatAccentDark,
      backgroundColor: ac.secretariatAccentLight,
    ),
    codeblockPadding: const EdgeInsets.all(Spacing.md),
    codeblockDecoration: BoxDecoration(
      color: ac.surface2,
      borderRadius: BorderRadius.circular(RadiusAmiin.md),
    ),

    tableHead: TextStyles.cardTitle(context)
        .copyWith(fontSize: fontSize - 2, fontFamily: FontFamily.geoBold),
    tableBody: TextStyles.body(context).copyWith(fontSize: fontSize - 2, height: 1.4),
    tableBorder: TableBorder.all(color: ac.border, width: 0.5),
    tableCellsPadding: const EdgeInsets.symmetric(horizontal: 8, vertical: 6),

    horizontalRuleDecoration: BoxDecoration(
      border: Border(top: BorderSide(color: ac.border, width: 0.5)),
    ),
  );
}

/// Corps d'une note, rendu en markdown et sélectionnable.
class NoteBody extends StatelessWidget {
  final String content;
  final double fontSize;

  const NoteBody({super.key, required this.content, this.fontSize = 15});

  @override
  Widget build(BuildContext context) {
    return MarkdownBody(
      data: content,
      selectable: true,
      styleSheet: noteMarkdownStyleSheet(context, fontSize: fontSize),
      onTapLink: (text, href, title) {
        if (href == null || href.isEmpty) return;
        final uri = Uri.tryParse(href);
        if (uri != null) launchUrl(uri, mode: LaunchMode.externalApplication);
      },
    );
  }
}

/// Aperçu en texte simple pour les cartes de liste : le markdown y serait du
/// bruit (`## `, `- `, `**`), on ne garde que les mots.
String notePreview(String content) {
  var text = content;
  // Blocs de code et images : remplacés par rien, ils n'aperçoivent rien.
  text = text.replaceAll(RegExp(r'```[\s\S]*?```'), ' ');
  text = text.replaceAll(RegExp(r'!\[[^\]]*\]\([^)]*\)'), ' ');
  // Liens : on garde le libellé.
  text = text.replaceAllMapped(
      RegExp(r'\[([^\]]*)\]\([^)]*\)'), (m) => m.group(1) ?? '');
  // Marqueurs de début de ligne : titres, puces, citations, listes numérotées.
  text = text.replaceAll(RegExp(r'^\s{0,3}#{1,6}\s*', multiLine: true), '');
  text = text.replaceAll(RegExp(r'^\s*[-*+]\s+', multiLine: true), '• ');
  text = text.replaceAll(RegExp(r'^\s*\d+[.)]\s+', multiLine: true), '');
  text = text.replaceAll(RegExp(r'^\s*>\s?', multiLine: true), '');
  text = text.replaceAll(RegExp(r'^\s*([-*_]\s*){3,}$', multiLine: true), '');
  // Emphases et code en ligne.
  text = text.replaceAll(RegExp(r'[*_]{1,3}'), '');
  text = text.replaceAll('`', '');
  // Lignes vides en série → séparateur unique, entre deux blocs de texte
  // seulement : sur un contenu vide ou déjà nettoyé, un « · » orphelin ferait
  // un aperçu qui ne dit rien.
  text = text.trim();
  text = text.replaceAll(RegExp(r'\n{2,}'), ' · ');
  text = text.replaceAll('\n', ' ');
  text = text.replaceAll(RegExp(r'\s{2,}'), ' ').trim();
  text = text.replaceAll(RegExp(r'(\s*·\s*){2,}'), ' · ');
  return text.replaceAll(RegExp(r'^(\s*·\s*)+|(\s*·\s*)+$'), '').trim();
}
