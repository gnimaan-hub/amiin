// ─── Briques de l'écran « Mon profil » ───────────────────────────────────────
// Sélecteurs réutilisés par settings_profile_screen.dart.

import 'package:flutter/material.dart';
import '../../theme/themes.dart';
import '../../theme/spacing.dart';
import '../../theme/typography.dart';

/// Libellé de section en capitales.
class ProfileLabel extends StatelessWidget {
  const ProfileLabel(this.text, {super.key, this.hint});
  final String text;
  final String? hint;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.only(bottom: Spacing.xs),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(text,
                style: TextStyles.cardTitle(context).copyWith(
                    fontSize: 10,
                    color: context.ac.muted,
                    letterSpacing: 1.2,
                    fontFamily: FontFamily.geoBold)),
            if (hint != null)
              Padding(
                padding: const EdgeInsets.only(top: 2, bottom: 2),
                child: Text(hint!,
                    style: TextStyles.caption(context).copyWith(height: 1.35)),
              ),
          ],
        ),
      );
}

/// Champ texte au style de l'app.
class ProfileField extends StatelessWidget {
  const ProfileField({
    super.key,
    required this.controller,
    this.hint,
    this.keyboardType,
    this.maxLines = 1,
    this.maxLength,
  });

  final TextEditingController controller;
  final String? hint;
  final TextInputType? keyboardType;
  final int maxLines;
  final int? maxLength;

  @override
  Widget build(BuildContext context) {
    final ac = context.ac;
    OutlineInputBorder border(Color c) => OutlineInputBorder(
          borderRadius: BorderRadius.circular(RadiusAmiin.lg),
          borderSide: BorderSide(color: c),
        );
    return TextField(
      controller: controller,
      keyboardType: keyboardType,
      maxLines: maxLines,
      minLines: maxLines > 1 ? maxLines : null,
      maxLength: maxLength,
      decoration: InputDecoration(
        hintText: hint,
        filled: true,
        fillColor: ac.surface,
        hintStyle: TextStyles.bodyMuted(context),
        counterStyle: TextStyles.caption(context),
        border: border(ac.border),
        enabledBorder: border(ac.border),
        focusedBorder: border(Theme.of(context).colorScheme.primary),
        contentPadding: const EdgeInsets.symmetric(
            horizontal: Spacing.lg, vertical: 13),
      ),
      style: TextStyles.body(context).copyWith(fontSize: 15),
    );
  }
}

/// Puces à choix unique. Retaper la puce sélectionnée la désélectionne
/// (valeur vide), pour qu'un champ reste « non précisé ».
class ProfileChips extends StatelessWidget {
  const ProfileChips({
    super.key,
    required this.options,
    required this.value,
    required this.onChanged,
  });

  /// (valeur stockée, libellé affiché)
  final List<(String, String)> options;
  final String value;
  final ValueChanged<String> onChanged;

  @override
  Widget build(BuildContext context) {
    final primary = Theme.of(context).colorScheme.primary;
    return Wrap(
      spacing: Spacing.sm,
      runSpacing: Spacing.sm,
      children: options.map((opt) {
        final selected = opt.$1 == value;
        return GestureDetector(
          onTap: () => onChanged(selected ? '' : opt.$1),
          child: Container(
            padding: const EdgeInsets.symmetric(
                horizontal: Spacing.lg, vertical: 9),
            decoration: BoxDecoration(
              color: selected
                  ? primary.withValues(alpha: 0.1)
                  : context.ac.surface,
              borderRadius: BorderRadius.circular(RadiusAmiin.full),
              border: Border.all(
                color: selected ? primary : context.ac.border,
                width: selected ? 1.5 : 1,
              ),
            ),
            child: Text(opt.$2,
                style: TextStyles.cardTitle(context).copyWith(
                    fontSize: 13,
                    color: selected ? primary : context.ac.midTone)),
          ),
        );
      }).toList(),
    );
  }
}

/// Puces à choix multiple, avec ajout libre possible.
class ProfileMultiChips extends StatelessWidget {
  const ProfileMultiChips({
    super.key,
    required this.options,
    required this.selected,
    required this.onChanged,
    this.max = 10,
  });

  final List<String> options;
  final List<String> selected;
  final ValueChanged<List<String>> onChanged;
  final int max;

  @override
  Widget build(BuildContext context) {
    final primary = Theme.of(context).colorScheme.primary;
    // Les valeurs ajoutées à la main (ou venant d'une version précédente)
    // restent affichées même si elles ne sont pas dans la liste proposée.
    final all = [...options, ...selected.where((s) => !options.contains(s))];
    return Wrap(
      spacing: Spacing.xs,
      runSpacing: Spacing.xs,
      children: all.map((item) {
        final isSelected = selected.contains(item);
        return GestureDetector(
          onTap: () {
            final updated = List<String>.from(selected);
            if (isSelected) {
              updated.remove(item);
            } else {
              if (updated.length >= max) return;
              updated.add(item);
            }
            onChanged(updated);
          },
          child: Container(
            padding: const EdgeInsets.symmetric(
                horizontal: Spacing.md, vertical: 7),
            decoration: BoxDecoration(
              color: isSelected
                  ? primary.withValues(alpha: 0.12)
                  : context.ac.background,
              borderRadius: BorderRadius.circular(RadiusAmiin.full),
              border: Border.all(
                color: isSelected ? primary : context.ac.border,
                width: isSelected ? 1.5 : 1,
              ),
            ),
            child: Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                if (isSelected) ...[
                  Icon(Icons.check, size: 13, color: primary),
                  const SizedBox(width: 4),
                ],
                Text(item,
                    style: TextStyles.cardTitle(context).copyWith(
                        fontSize: 12,
                        color: isSelected ? primary : context.ac.midTone)),
              ],
            ),
          ),
        );
      }).toList(),
    );
  }
}

/// Sélecteur numérique borné (nombre d'enfants), avec état « non précisé ».
class ProfileCounter extends StatelessWidget {
  const ProfileCounter({
    super.key,
    required this.value,
    required this.onChanged,
    this.max = 15,
  });

  final int? value;
  final ValueChanged<int?> onChanged;
  final int max;

  @override
  Widget build(BuildContext context) {
    final primary = Theme.of(context).colorScheme.primary;
    final ac = context.ac;
    final v = value;
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: Spacing.md, vertical: 4),
      decoration: BoxDecoration(
        color: ac.surface,
        borderRadius: BorderRadius.circular(RadiusAmiin.lg),
        border: Border.all(color: ac.border),
      ),
      child: Row(
        children: [
          Expanded(
            child: Text(
              v == null ? 'Non précisé' : (v == 0 ? 'Aucun enfant' : '$v'),
              style: TextStyles.body(context).copyWith(
                  fontSize: 15, color: v == null ? ac.muted : ac.ink),
            ),
          ),
          IconButton(
            tooltip: 'Moins',
            icon: Icon(Icons.remove_circle_outline,
                size: 22, color: v == null || v == 0 ? ac.border : primary),
            onPressed: v == null
                ? null
                : () => onChanged(v == 0 ? null : v - 1),
          ),
          IconButton(
            tooltip: 'Plus',
            icon: Icon(Icons.add_circle_outline,
                size: 22, color: (v ?? -1) >= max ? ac.border : primary),
            onPressed: (v ?? -1) >= max ? null : () => onChanged((v ?? -1) + 1),
          ),
        ],
      ),
    );
  }
}
