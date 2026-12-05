// ─── SettingsTextScreen ── Taille, police et animations ──────────────────────

import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../../theme/fonts.dart';
import '../../theme/spacing.dart';
import '../../theme/typography.dart';
import '../../theme/themes.dart';
import '../../services/settings_service.dart';
import '../../widgets/header.dart';
import '../../widgets/card.dart';
import 'settings_widgets.dart';

class SettingsTextScreen extends StatelessWidget {
  const SettingsTextScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final settings = context.watch<SettingsService>();
    final ac = context.ac;

    return Scaffold(
      backgroundColor: Theme.of(context).scaffoldBackgroundColor,
      body: SafeArea(
        child: Column(
          children: [
            const AmiinHeader(title: 'Texte & accessibilité', back: true),
            Expanded(
              child: SingleChildScrollView(
                padding: const EdgeInsets.all(Spacing.xl),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const SizedBox(height: Spacing.sm),

                    // ── Taille du texte ───────────────────────────────────
                    const SettingsSection('Taille du texte'),
                    AmiinCard(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Row(
                            children: [
                              Text('A', style: TextStyles.caption(context)),
                              Expanded(
                                child: Slider(
                                  value: settings.textScale,
                                  min: 0.8,
                                  max: 1.4,
                                  divisions: 6,
                                  onChanged: (v) =>
                                      settingsService.textScale = (v * 10).round() / 10,
                                ),
                              ),
                              Text('A', style: TextStyles.body(context).copyWith(fontSize: 22)),
                            ],
                          ),
                          Center(
                            child: Text(
                              _textScaleLabel(settings.textScale),
                              style: TextStyles.cardTitle(context).copyWith(fontSize: 12, color: Theme.of(context).colorScheme.primary),
                            ),
                          ),
                          const SizedBox(height: Spacing.sm),
                          Container(
                            width: double.infinity,
                            padding: const EdgeInsets.all(Spacing.md),
                            decoration: BoxDecoration(
                              color: ac.background,
                              borderRadius: BorderRadius.circular(RadiusAmiin.md),
                            ),
                            child: Text(
                              'Aperçu : Amiin vous aide avec vos démarches administratives à Djibouti.',
                              style: TextStyles.body(context),
                            ),
                          ),
                        ],
                      ),
                    ),

                    // ── Police principale ─────────────────────────────────
                    const SettingsSection('Police principale'),
                    AmiinCard(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            "S’applique à toute l’application. Les polices "
                            "marquées « Lecture facilitée » sont dessinées "
                            "pour la basse vision ou les troubles de la lecture.",
                            style: TextStyles.bodyMuted(context).copyWith(fontSize: 13, height: 1.4),
                          ),
                          const SizedBox(height: Spacing.xs),
                          for (final f in AmiinFonts.all)
                            _FontOption(font: f, current: settings.font),
                        ],
                      ),
                    ),

                    // ── Animations ────────────────────────────────────────
                    const SettingsSection('Animations'),
                    SettingCard(children: [
                      _AnimOption(
                        label: 'Complètes',
                        subtitle: 'Transitions et effets visuels',
                        value: 'full',
                        current: settings.animations == 'full' ? 'full' : 'reduced',
                      ),
                      _AnimOption(
                        label: 'Réduites',
                        subtitle: 'Écrans sans glissement ni effets de mouvement (accessibilité)',
                        value: 'reduced',
                        current: settings.animations == 'full' ? 'full' : 'reduced',
                      ),
                    ]),

                    const SizedBox(height: Spacing.xxxl),
                  ],
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }

  String _textScaleLabel(double v) {
    if (v <= 0.85) return 'Très petit';
    if (v <= 0.95) return 'Petit';
    if (v <= 1.05) return 'Normal';
    if (v <= 1.15) return 'Grand';
    if (v <= 1.25) return 'Très grand';
    return 'Très grand +';
  }
}

// ── Option police ─────────────────────────────────────────────────────────────

class _FontOption extends StatelessWidget {
  final AmiinFont font;
  final String current;
  const _FontOption({required this.font, required this.current});

  @override
  Widget build(BuildContext context) {
    final selected = font.id == current;
    final primary = Theme.of(context).colorScheme.primary;
    final ac = context.ac;

    return InkWell(
      onTap: () => settingsService.font = font.id,
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: 12),
        child: Row(
          children: [
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                mainAxisSize: MainAxisSize.min,
                children: [
                  Row(
                    children: [
                      // Aperçu : le nom de la police est écrit dans la police.
                      Text(font.label, style: TextStyle(
                        fontFamily: font.ui(FontWeight.w600),
                        fontSize: 16,
                        color: ac.ink,
                        fontWeight: FontWeight.w600,
                      )),
                      if (font.inclusive) ...[
                        const SizedBox(width: Spacing.sm),
                        Container(
                          padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                          decoration: BoxDecoration(
                            color: primary.withValues(alpha: 0.12),
                            borderRadius: BorderRadius.circular(4),
                          ),
                          child: Text('Lecture facilitée', style: TextStyles.caption(context)
                              .copyWith(fontSize: 10, color: primary, fontWeight: FontWeight.w600)),
                        ),
                      ],
                    ],
                  ),
                  const SizedBox(height: 2),
                  Text(font.subtitle, style: TextStyles.caption(context)),
                  const SizedBox(height: 4),
                  // Caractères que les polices inclusives distinguent justement :
                  // I majuscule, l minuscule, 1, 0, O, a, g.
                  Text('Il1 O0 — agq « Djibouti »', style: TextStyle(
                    fontFamily: font.body(),
                    fontSize: 14,
                    color: ac.midTone,
                  )),
                ],
              ),
            ),
            const SizedBox(width: Spacing.md),
            if (selected)
              Icon(Icons.check_circle, color: primary, size: 22)
            else
              Icon(Icons.circle_outlined, color: ac.border, size: 22),
          ],
        ),
      ),
    );
  }
}

// ── Option animations ─────────────────────────────────────────────────────────

class _AnimOption extends StatelessWidget {
  final String label;
  final String subtitle;
  final String value;
  final String current;
  const _AnimOption({
    required this.label,
    required this.subtitle,
    required this.value,
    required this.current,
  });

  @override
  Widget build(BuildContext context) {
    final selected = value == current;
    final primary = Theme.of(context).colorScheme.primary;
    final ac = context.ac;

    return InkWell(
      onTap: () => settingsService.animations = value,
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: Spacing.lg, vertical: 13),
        child: Row(
          children: [
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                mainAxisSize: MainAxisSize.min,
                children: [
                  Text(label, style: TextStyles.body(context).copyWith(fontSize: 15)),
                  Text(subtitle, style: TextStyles.caption(context)),
                ],
              ),
            ),
            if (selected)
              Icon(Icons.check_circle, color: primary, size: 20)
            else
              Icon(Icons.circle_outlined, color: ac.border, size: 20),
          ],
        ),
      ),
    );
  }
}

