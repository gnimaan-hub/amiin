// ─── Didacticiel ── Mini-démonstrations ──────────────────────────────────────
// Petites scènes animées, dans la charte d'Amiin, qui montrent ce que fait
// une fonctionnalité sans rien modifier dans les données de l'utilisateur :
// exemples de questions, modification d'un rendez-vous, barre de complétion
// d'une démarche, itinéraire… (seul le choix de la langue agit réellement). Elles bouclent doucement et se
// figent sur leur état final quand les animations sont réduites.

import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../services/settings_service.dart';
import '../theme/themes.dart';
import '../theme/typography.dart';
import '../widgets/amiin_logo.dart';
import 'tutorial_steps.dart';

class TutorialIllustrationView extends StatelessWidget {
  final TutorialIllustration kind;
  final Color accent;

  const TutorialIllustrationView({
    super.key,
    required this.kind,
    required this.accent,
  });

  @override
  Widget build(BuildContext context) {
    final ac = context.ac;
    return switch (kind) {
      TutorialIllustration.language => const _LanguagePicker(),
      TutorialIllustration.roleExpert => const _Role(expert: true),
      TutorialIllustration.roleSecretary => const _Role(expert: false),
      TutorialIllustration.questionTypes => const _QuestionTypes(),
      TutorialIllustration.eventEdit => const _EventEdit(),
      TutorialIllustration.demarcheSteps => const _DemarcheSteps(),
      TutorialIllustration.progressReminder => const _ProgressReminder(),
      TutorialIllustration.maps => const _Maps(),
      TutorialIllustration.tone => const _Tone(),
      TutorialIllustration.celebration => const _Celebration(),
    }.withFrame(context, ac, accent, kind);
  }
}

extension on Widget {
  /// Cadre commun : panneau légèrement teinté, coins arrondis.
  Widget withFrame(
    BuildContext context,
    AmiinThemeColors ac,
    Color accent,
    TutorialIllustration kind,
  ) {
    final bare =
        kind == TutorialIllustration.language ||
        kind == TutorialIllustration.celebration;
    if (bare) return this;
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: ac.page,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: ac.border.withValues(alpha: 0.7)),
      ),
      child: this,
    );
  }
}

// ── Boucle d'animation commune ───────────────────────────────────────────────

mixin _Loop<T extends StatefulWidget>
    on State<T>, SingleTickerProviderStateMixin<T> {
  late final AnimationController loop;
  Duration get period;
  bool get repeat => true;

  @override
  void initState() {
    super.initState();
    loop = AnimationController(vsync: this, duration: period);
  }

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (MediaQuery.of(context).disableAnimations) {
      loop.value = 1;
      loop.stop();
    } else if (!loop.isAnimating && (repeat || loop.value < 1)) {
      repeat ? loop.repeat() : loop.forward();
    }
  }

  @override
  void dispose() {
    loop.dispose();
    super.dispose();
  }

  /// Progression 0→1 d'une phase [a, b] de la boucle.
  double phase(double a, double b, [Curve curve = Curves.easeOutCubic]) =>
      curve.transform(((loop.value - a) / (b - a)).clamp(0.0, 1.0));
}

// ── Bienvenue : logo et ondes ────────────────────────────────────────────────

// ── Langue des réponses d'Amiin ──────────────────────────────────────────────
// Seul élément interactif d'une bulle : le choix est appliqué tout de suite
// au réglage « langue des réponses » (Réglages › Langue & région), donc au
// chat et à la voix d'Amiin.

class _LanguagePicker extends StatelessWidget {
  const _LanguagePicker();

  static const _langs = [
    ('fr', 'Français', 'Français'),
    ('en', 'English', 'Anglais'),
    ('ar', 'العربية', 'Arabe'),
    ('so', 'Soomaali', 'Somali'),
  ];

  @override
  Widget build(BuildContext context) {
    final ac = context.ac;
    return ListenableBuilder(
      listenable: settingsService,
      builder: (context, _) {
        final current = settingsService.aiLanguage;
        Widget tile(String code, String native, String fr) {
          final selected = current == code;
          return Expanded(
            child: Semantics(
              button: true,
              selected: selected,
              label: 'Réponses en $fr',
              child: GestureDetector(
                onTap: () {
                  if (selected) return;
                  HapticFeedback.selectionClick();
                  settingsService.aiLanguage = code;
                },
                child: AnimatedContainer(
                  duration: const Duration(milliseconds: 220),
                  curve: Curves.easeOutCubic,
                  padding: const EdgeInsets.symmetric(
                    horizontal: 12,
                    vertical: 10,
                  ),
                  decoration: BoxDecoration(
                    color: selected ? ac.secretariatAccent : ac.page,
                    borderRadius: BorderRadius.circular(14),
                    border: Border.all(
                      color: selected
                          ? ac.secretariatAccent
                          : ac.border.withValues(alpha: 0.9),
                    ),
                    boxShadow: selected
                        ? [
                            BoxShadow(
                              color: ac.secretariatAccent.withValues(
                                alpha: 0.3,
                              ),
                              blurRadius: 12,
                              offset: const Offset(0, 4),
                              spreadRadius: -4,
                            ),
                          ]
                        : const [],
                  ),
                  child: Row(
                    children: [
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              native,
                              style: TextStyle(
                                fontFamily: FontFamily.geoBold,
                                fontSize: 14.5,
                                color: selected ? ac.onAccent : ac.ink,
                              ),
                            ),
                            Text(
                              fr,
                              style: TextStyle(
                                fontFamily: FontFamily.sans,
                                fontSize: 11,
                                color: selected
                                    ? ac.onAccent.withValues(alpha: 0.8)
                                    : ac.muted,
                              ),
                            ),
                          ],
                        ),
                      ),
                      AnimatedScale(
                        scale: selected ? 1 : 0,
                        duration: const Duration(milliseconds: 220),
                        curve: Curves.easeOutBack,
                        child: Icon(
                          Icons.check_circle_rounded,
                          size: 18,
                          color: ac.onAccent,
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            ),
          );
        }

        return Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Row(
              children: [
                tile(_langs[0].$1, _langs[0].$2, _langs[0].$3),
                const SizedBox(width: 8),
                tile(_langs[1].$1, _langs[1].$2, _langs[1].$3),
              ],
            ),
            const SizedBox(height: 8),
            Row(
              children: [
                tile(_langs[2].$1, _langs[2].$2, _langs[2].$3),
                const SizedBox(width: 8),
                tile(_langs[3].$1, _langs[3].$2, _langs[3].$3),
              ],
            ),
            const SizedBox(height: 8),
            Text(
              'Modifiable à tout moment dans Paramètres › Langue & région.',
              style: TextStyles.caption(context).copyWith(fontSize: 11),
            ),
          ],
        );
      },
    );
  }
}

// ── Un des deux rôles d'Amiin ────────────────────────────────────────────────

class _Role extends StatefulWidget {
  final bool expert;
  const _Role({required this.expert});
  @override
  State<_Role> createState() => _RoleState();
}

class _RoleState extends State<_Role>
    with SingleTickerProviderStateMixin, _Loop {
  @override
  Duration get period => const Duration(milliseconds: 1100);
  @override
  bool get repeat => false;

  @override
  Widget build(BuildContext context) {
    final ac = context.ac;
    final expert = widget.expert;
    final color = expert ? ac.infoAccent : ac.secretariatAccent;
    final bg = expert ? ac.infoAccentLight : ac.secretariatAccentLight;
    final text = expert ? ac.infoAccentDark : ac.secretariatAccentDark;
    final items = expert
        ? const [
            (Icons.assignment_outlined, 'Démarches administratives'),
            (Icons.gavel_rounded, 'Droit djiboutien'),
            (Icons.place_outlined, 'Services publics et privés'),
          ]
        : const [
            (Icons.event_outlined, 'Rendez-vous et rappels'),
            (Icons.sticky_note_2_outlined, 'Notes'),
            (Icons.checklist_rounded, 'Suivi de vos démarches'),
          ];
    return AnimatedBuilder(
      animation: loop,
      builder: (context, _) {
        final head = phase(0, 0.4);
        return Container(
          padding: const EdgeInsets.all(12),
          decoration: BoxDecoration(
            color: bg,
            borderRadius: BorderRadius.circular(14),
          ),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Opacity(
                opacity: head,
                child: Row(
                  children: [
                    Transform.scale(
                      scale: 0.7 + 0.3 * head,
                      child: Container(
                        width: 32,
                        height: 32,
                        decoration: BoxDecoration(
                          color: color,
                          borderRadius: BorderRadius.circular(10),
                        ),
                        child: Icon(
                          expert
                              ? Icons.menu_book_rounded
                              : Icons.event_note_rounded,
                          size: 18,
                          color: ac.onAccent,
                        ),
                      ),
                    ),
                    const SizedBox(width: 10),
                    Text(
                      expert ? 'Expert de Djibouti' : 'Secrétaire IA',
                      style: TextStyle(
                        fontFamily: FontFamily.geoBold,
                        fontSize: 14,
                        color: text,
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 8),
              for (final (i, (icon, label)) in items.indexed)
                Builder(
                  builder: (context) {
                    final t = phase(0.25 + i * 0.18, 0.6 + i * 0.18);
                    return Opacity(
                      opacity: t,
                      child: Transform.translate(
                        offset: Offset(10 * (1 - t), 0),
                        child: Padding(
                          padding: const EdgeInsets.only(top: 6),
                          child: Row(
                            children: [
                              Icon(icon, size: 15, color: color),
                              const SizedBox(width: 8),
                              Text(
                                label,
                                style: TextStyle(
                                  fontFamily: FontFamily.sans,
                                  fontSize: 12.5,
                                  color: text,
                                ),
                              ),
                            ],
                          ),
                        ),
                      ),
                    );
                  },
                ),
            ],
          ),
        );
      },
    );
  }
}

// ── Bulle de réponse d'Amiin (démonstration du ton) ──────────────────────────

class _Msg {
  final String text;
  const _Msg.amiin(this.text);
}

class _AmiinBubble extends StatelessWidget {
  final _Msg m;
  const _AmiinBubble(this.m);

  @override
  Widget build(BuildContext context) {
    final ac = context.ac;
    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Container(
          width: 22,
          height: 22,
          margin: const EdgeInsets.only(right: 6, top: 1),
          decoration: BoxDecoration(
            color: ac.secretariatAccentLight,
            shape: BoxShape.circle,
          ),
          alignment: Alignment.center,
          child: const AmiinLogo(size: 13, variant: AmiinLogoVariant.turquoise),
        ),
        Flexible(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Container(
                padding: const EdgeInsets.symmetric(
                  horizontal: 11,
                  vertical: 7,
                ),
                decoration: BoxDecoration(
                  color: ac.surface,
                  border: Border.all(color: ac.border.withValues(alpha: 0.8)),
                  borderRadius: const BorderRadius.only(
                    topLeft: Radius.circular(4),
                    topRight: Radius.circular(14),
                    bottomLeft: Radius.circular(14),
                    bottomRight: Radius.circular(14),
                  ),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      m.text,
                      style: TextStyle(
                        fontFamily: FontFamily.sans,
                        fontSize: 12.5,
                        color: ac.ink,
                        height: 1.4,
                      ),
                    ),
                  ],
                ),
              ),
            ],
          ),
        ),
      ],
    );
  }
}

class _Pill extends StatelessWidget {
  final String label;
  final Color color;
  const _Pill(this.label, this.color);

  @override
  Widget build(BuildContext context) => Container(
    padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 1.5),
    decoration: BoxDecoration(
      color: color.withValues(alpha: 0.14),
      borderRadius: BorderRadius.circular(999),
    ),
    child: Text(
      label,
      style: TextStyle(
        fontFamily: FontFamily.geoBold,
        fontSize: 9,
        color: color,
      ),
    ),
  );
}

class _MiniProgress extends StatelessWidget {
  final double value;
  final Color color;
  const _MiniProgress({required this.value, required this.color});

  @override
  Widget build(BuildContext context) {
    final ac = context.ac;
    return Row(
      children: [
        Expanded(
          child: ClipRRect(
            borderRadius: BorderRadius.circular(3),
            child: SizedBox(
              height: 5,
              child: Stack(
                children: [
                  Container(color: ac.border.withValues(alpha: 0.6)),
                  FractionallySizedBox(
                    widthFactor: value.clamp(0.0, 1.0),
                    child: Container(color: color),
                  ),
                ],
              ),
            ),
          ),
        ),
        const SizedBox(width: 8),
        Text(
          '${(value * 100).round()} %',
          style: TextStyles.sourceRef(
            context,
          ).copyWith(fontSize: 9.5, color: ac.midTone),
        ),
      ],
    );
  }
}

class _QuestionTypes extends StatefulWidget {
  const _QuestionTypes();
  @override
  State<_QuestionTypes> createState() => _QuestionTypesState();
}

class _QuestionTypesState extends State<_QuestionTypes>
    with SingleTickerProviderStateMixin, _Loop {
  static const _examples = [
    (
      'Démarches',
      Icons.assignment_outlined,
      true,
      'Comment obtenir un extrait d\'acte de naissance ?',
    ),
    (
      'Droit',
      Icons.gavel_rounded,
      true,
      'Combien de jours de congés payés prévoit le Code du travail ?',
    ),
    (
      'Annuaire',
      Icons.place_outlined,
      true,
      'Où trouver une pharmacie à Balbala ?',
    ),
    (
      'Pratique',
      Icons.lightbulb_outline_rounded,
      true,
      'Quels sont les horaires d\'ouverture de la CNSS ?',
    ),
    (
      'Agenda',
      Icons.event_outlined,
      false,
      'Qu\'est-ce que j\'ai de prévu cette semaine ?',
    ),
  ];

  @override
  Duration get period => Duration(milliseconds: 3200 * _examples.length);

  @override
  Widget build(BuildContext context) {
    final ac = context.ac;
    return AnimatedBuilder(
      animation: loop,
      builder: (context, _) {
        final reduce = loop.value >= 1 && !loop.isAnimating;
        final pos = reduce ? 0.999 : loop.value * _examples.length;
        final i = pos.floor() % _examples.length;
        final local = pos - pos.floor(); // 0→1 sur l'exemple courant
        final (label, icon, info, question) = _examples[i];
        final color = info ? ac.infoAccent : ac.secretariatAccent;
        final typed = reduce
            ? question.length
            : (question.length * (local / 0.55).clamp(0.0, 1.0)).round();
        final caret = !reduce && local < 0.75 && (local * 8).floor().isEven;

        return Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Wrap(
              spacing: 6,
              runSpacing: 6,
              children: [
                for (final (j, e) in _examples.indexed)
                  AnimatedContainer(
                    duration: const Duration(milliseconds: 250),
                    padding: const EdgeInsets.symmetric(
                      horizontal: 8,
                      vertical: 4,
                    ),
                    decoration: BoxDecoration(
                      color: j == i
                          ? (e.$3 ? ac.infoAccent : ac.secretariatAccent)
                          : ac.surface,
                      borderRadius: BorderRadius.circular(999),
                      border: Border.all(
                        color: j == i ? Colors.transparent : ac.border,
                      ),
                    ),
                    child: Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Icon(
                          e.$2,
                          size: 12,
                          color: j == i ? ac.onAccent : ac.muted,
                        ),
                        const SizedBox(width: 4),
                        Text(
                          e.$1,
                          style: TextStyle(
                            fontFamily: FontFamily.geoMedium,
                            fontSize: 11,
                            color: j == i ? ac.onAccent : ac.midTone,
                          ),
                        ),
                      ],
                    ),
                  ),
              ],
            ),
            const SizedBox(height: 10),
            // Champ de saisie : la question s'écrit lettre par lettre.
            Container(
              padding: const EdgeInsets.fromLTRB(12, 6, 5, 6),
              decoration: BoxDecoration(
                color: ac.surface,
                borderRadius: BorderRadius.circular(22),
                border: Border.all(color: color.withValues(alpha: 0.5)),
              ),
              child: Row(
                children: [
                  Expanded(
                    child: SizedBox(
                      height: 34,
                      child: Align(
                        alignment: Alignment.centerLeft,
                        child: Text(
                          '${question.substring(0, typed)}${caret ? '|' : ''}',
                          maxLines: 2,
                          overflow: TextOverflow.ellipsis,
                          style: TextStyle(
                            fontFamily: FontFamily.sans,
                            fontSize: 12.5,
                            color: ac.ink,
                            height: 1.3,
                          ),
                        ),
                      ),
                    ),
                  ),
                  const SizedBox(width: 6),
                  AnimatedScale(
                    scale: typed == question.length ? 1 : 0.85,
                    duration: const Duration(milliseconds: 200),
                    child: Container(
                      width: 30,
                      height: 30,
                      decoration: BoxDecoration(
                        color: typed == question.length
                            ? ac.secretariatAccent
                            : ac.secretariatAccent.withValues(alpha: 0.3),
                        shape: BoxShape.circle,
                      ),
                      child: Icon(
                        Icons.arrow_upward_rounded,
                        size: 16,
                        color: ac.onAccent,
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ],
        );
      },
    );
  }
}

// ── Dictée vocale ────────────────────────────────────────────────────────────

class _EventEdit extends StatefulWidget {
  const _EventEdit();
  @override
  State<_EventEdit> createState() => _EventEditState();
}

class _EventEditState extends State<_EventEdit>
    with SingleTickerProviderStateMixin, _Loop {
  @override
  Duration get period => const Duration(milliseconds: 6000);

  @override
  Widget build(BuildContext context) {
    final ac = context.ac;
    return AnimatedBuilder(
      animation: loop,
      builder: (context, _) {
        final still = !loop.isAnimating;
        final editPress = still ? 0.0 : phase(0.12, 0.2) - phase(0.2, 0.28);
        final edited = still || loop.value > 0.28;
        final swipe = still ? 0.0 : phase(0.55, 0.7) - phase(0.85, 0.95);
        final deletePress = still ? 0.0 : phase(0.7, 0.76) - phase(0.76, 0.82);

        Widget action(IconData icon, String label, double press, Color color) =>
            Column(
              children: [
                AnimatedContainer(
                  duration: const Duration(milliseconds: 120),
                  width: 30,
                  height: 30,
                  decoration: BoxDecoration(
                    shape: BoxShape.circle,
                    color: Color.lerp(
                      color.withValues(alpha: 0.1),
                      color,
                      press,
                    ),
                  ),
                  child: Icon(
                    icon,
                    size: 16,
                    color: Color.lerp(color, ac.onAccent, press),
                  ),
                ),
                const SizedBox(height: 2),
                Text(
                  label,
                  style: TextStyle(
                    fontFamily: FontFamily.geo,
                    fontSize: 9,
                    color: ac.muted,
                  ),
                ),
              ],
            );

        return Column(
          children: [
            ClipRRect(
              borderRadius: BorderRadius.circular(12),
              child: Stack(
                children: [
                  // Fond rouge révélé par le glissement
                  Positioned.fill(
                    child: Container(
                      color: ac.alertColor,
                      alignment: Alignment.centerRight,
                      padding: const EdgeInsets.only(right: 16),
                      child: Transform.scale(
                        scale: 1 + 0.2 * deletePress,
                        child: const Icon(
                          Icons.delete_outline,
                          color: Colors.white,
                          size: 20,
                        ),
                      ),
                    ),
                  ),
                  Transform.translate(
                    offset: Offset(-80 * swipe, 0),
                    child: Container(
                      padding: const EdgeInsets.fromLTRB(10, 9, 8, 9),
                      decoration: BoxDecoration(
                        color: ac.surface,
                        border: Border(
                          left: BorderSide(
                            color: ac.secretariatAccent,
                            width: 3,
                          ),
                        ),
                      ),
                      child: Row(
                        children: [
                          Expanded(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Row(
                                  children: [
                                    Text(
                                      'Dentiste — Dr Ali',
                                      style: TextStyle(
                                        fontFamily: FontFamily.geoBold,
                                        fontSize: 12.5,
                                        color: ac.ink,
                                      ),
                                    ),
                                    if (edited && swipe == 0) ...[
                                      const SizedBox(width: 6),
                                      _Pill('Modifié', ac.secretariatAccent),
                                    ],
                                  ],
                                ),
                                const SizedBox(height: 3),
                                AnimatedSwitcher(
                                  duration: const Duration(milliseconds: 250),
                                  child: Text(
                                    edited
                                        ? 'Jeudi · 11:00 – 11:30'
                                        : 'Jeudi · 10:00 – 10:30',
                                    key: ValueKey(edited),
                                    style: TextStyle(
                                      fontFamily: FontFamily.sans,
                                      fontSize: 11.5,
                                      color: edited
                                          ? ac.secretariatAccent
                                          : ac.midTone,
                                    ),
                                  ),
                                ),
                              ],
                            ),
                          ),
                          action(
                            Icons.edit_outlined,
                            'Modifier',
                            editPress,
                            ac.secretariatAccent,
                          ),
                          const SizedBox(width: 6),
                          action(
                            Icons.delete_outline,
                            'Supprimer',
                            0,
                            ac.alertColor,
                          ),
                        ],
                      ),
                    ),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 8),
            Row(
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                Icon(Icons.swipe_left_rounded, size: 14, color: ac.muted),
                const SizedBox(width: 4),
                Text(
                  'Glisser vers la gauche pour supprimer',
                  style: TextStyle(
                    fontFamily: FontFamily.sans,
                    fontSize: 10.5,
                    color: ac.muted,
                  ),
                ),
              ],
            ),
          ],
        );
      },
    );
  }
}

// ── Structure d'une démarche ─────────────────────────────────────────────────

class _DemarcheSteps extends StatefulWidget {
  const _DemarcheSteps();
  @override
  State<_DemarcheSteps> createState() => _DemarcheStepsState();
}

class _DemarcheStepsState extends State<_DemarcheSteps>
    with SingleTickerProviderStateMixin, _Loop {
  static const _steps = [
    'Réunir les pièces justificatives',
    'Déposer le dossier au guichet',
    'Payer les frais',
    'Retirer le document',
  ];

  @override
  Duration get period => const Duration(milliseconds: 1600);
  @override
  bool get repeat => false;

  @override
  Widget build(BuildContext context) {
    final ac = context.ac;
    final meta = [
      (Icons.folder_outlined, 'Pièces'),
      (Icons.payments_outlined, 'Coût'),
      (Icons.schedule_rounded, 'Délai'),
      (Icons.business_outlined, 'Organisme'),
    ];
    return AnimatedBuilder(
      animation: loop,
      builder: (context, _) => Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Wrap(
            spacing: 5,
            runSpacing: 5,
            children: [
              for (final (i, (icon, label)) in meta.indexed)
                Opacity(
                  opacity: phase(i * 0.06, 0.2 + i * 0.06),
                  child: Container(
                    padding: const EdgeInsets.symmetric(
                      horizontal: 7,
                      vertical: 3,
                    ),
                    decoration: BoxDecoration(
                      color: ac.infoAccentLight,
                      borderRadius: BorderRadius.circular(6),
                    ),
                    child: Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Icon(icon, size: 11, color: ac.infoAccentDark),
                        const SizedBox(width: 3),
                        Text(
                          label,
                          style: TextStyle(
                            fontFamily: FontFamily.geoMedium,
                            fontSize: 10.5,
                            color: ac.infoAccentDark,
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
            ],
          ),
          const SizedBox(height: 10),
          for (final (i, s) in _steps.indexed)
            Builder(
              builder: (context) {
                final t = phase(0.25 + i * 0.15, 0.45 + i * 0.15);
                final last = i == _steps.length - 1;
                return Opacity(
                  opacity: t,
                  child: Transform.translate(
                    offset: Offset(10 * (1 - t), 0),
                    child: IntrinsicHeight(
                      child: Row(
                        crossAxisAlignment: CrossAxisAlignment.stretch,
                        children: [
                          Column(
                            children: [
                              Container(
                                width: 20,
                                height: 20,
                                decoration: BoxDecoration(
                                  color: ac.infoAccent,
                                  shape: BoxShape.circle,
                                ),
                                alignment: Alignment.center,
                                child: Text(
                                  '${i + 1}',
                                  style: TextStyle(
                                    fontFamily: FontFamily.geoBold,
                                    fontSize: 10.5,
                                    color: ac.onAccent,
                                  ),
                                ),
                              ),
                              if (!last)
                                Expanded(
                                  child: Container(
                                    width: 2,
                                    color: ac.infoAccent.withValues(alpha: 0.3),
                                  ),
                                ),
                            ],
                          ),
                          const SizedBox(width: 9),
                          Expanded(
                            child: Padding(
                              padding: EdgeInsets.only(
                                top: 2,
                                bottom: last ? 0 : 9,
                              ),
                              child: Text(
                                s,
                                style: TextStyle(
                                  fontFamily: FontFamily.sans,
                                  fontSize: 12.5,
                                  color: ac.ink,
                                ),
                              ),
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
                );
              },
            ),
        ],
      ),
    );
  }
}

// ── Barre de complétion + rappel ─────────────────────────────────────────────

class _ProgressReminder extends StatefulWidget {
  const _ProgressReminder();
  @override
  State<_ProgressReminder> createState() => _ProgressReminderState();
}

class _ProgressReminderState extends State<_ProgressReminder>
    with SingleTickerProviderStateMixin, _Loop {
  @override
  Duration get period => const Duration(milliseconds: 6400);

  @override
  Widget build(BuildContext context) {
    final ac = context.ac;
    return AnimatedBuilder(
      animation: loop,
      builder: (context, _) {
        final still = !loop.isAnimating;
        // Trois étapes se cochent l'une après l'autre.
        final checked = still
            ? 3
            : [0.15, 0.3, 0.45].where((t) => loop.value > t).length;
        final progress = still ? 0.75 : 0.25 * checked;
        final notif = still ? 1.0 : phase(0.55, 0.65) - phase(0.92, 0.98);
        return Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            // Notification de rappel qui descend du haut de l'écran.
            ClipRect(
              child: Align(
                alignment: Alignment.bottomCenter,
                heightFactor: notif,
                child: Opacity(
                  opacity: notif,
                  child: Padding(
                    padding: const EdgeInsets.only(bottom: 8),
                    child: Container(
                      padding: const EdgeInsets.all(9),
                      decoration: BoxDecoration(
                        color: ac.surface,
                        borderRadius: BorderRadius.circular(13),
                        boxShadow: [
                          BoxShadow(
                            color: ac.ink.withValues(alpha: 0.12),
                            blurRadius: 12,
                            offset: const Offset(0, 4),
                          ),
                        ],
                      ),
                      child: Row(
                        children: [
                          Container(
                            width: 28,
                            height: 28,
                            decoration: BoxDecoration(
                              color: ac.secretariatAccent,
                              borderRadius: BorderRadius.circular(8),
                            ),
                            alignment: Alignment.center,
                            child: const AmiinLogo(
                              size: 16,
                              variant: AmiinLogoVariant.mono,
                            ),
                          ),
                          const SizedBox(width: 8),
                          Expanded(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Row(
                                  children: [
                                    Text(
                                      'Amiin · Rappel',
                                      style: TextStyle(
                                        fontFamily: FontFamily.geoBold,
                                        fontSize: 11,
                                        color: ac.ink,
                                      ),
                                    ),
                                    const Spacer(),
                                    Text(
                                      'maintenant',
                                      style: TextStyle(
                                        fontFamily: FontFamily.sans,
                                        fontSize: 9.5,
                                        color: ac.muted,
                                      ),
                                    ),
                                  ],
                                ),
                                Text(
                                  'Passeport — étape 4 : retirez votre document au guichet.',
                                  style: TextStyle(
                                    fontFamily: FontFamily.sans,
                                    fontSize: 11,
                                    color: ac.midTone,
                                    height: 1.3,
                                  ),
                                ),
                              ],
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
                ),
              ),
            ),
            Container(
              padding: const EdgeInsets.all(10),
              decoration: BoxDecoration(
                color: ac.surface,
                borderRadius: BorderRadius.circular(12),
                border: Border.all(color: ac.border.withValues(alpha: 0.7)),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      Icon(
                        Icons.assignment_rounded,
                        size: 15,
                        color: ac.infoAccent,
                      ),
                      const SizedBox(width: 6),
                      Text(
                        'Passeport',
                        style: TextStyle(
                          fontFamily: FontFamily.geoBold,
                          fontSize: 12.5,
                          color: ac.ink,
                        ),
                      ),
                      const Spacer(),
                      Text(
                        '$checked / 4 étapes',
                        style: TextStyles.sourceRef(
                          context,
                        ).copyWith(fontSize: 10, color: ac.midTone),
                      ),
                    ],
                  ),
                  const SizedBox(height: 8),
                  TweenAnimationBuilder<double>(
                    tween: Tween(end: progress),
                    duration: const Duration(milliseconds: 450),
                    curve: Curves.easeOutCubic,
                    builder: (context, v, _) =>
                        _MiniProgress(value: v, color: ac.infoAccent),
                  ),
                  const SizedBox(height: 8),
                  Row(
                    children: [
                      for (var i = 0; i < 4; i++) ...[
                        AnimatedContainer(
                          duration: const Duration(milliseconds: 250),
                          width: 18,
                          height: 18,
                          decoration: BoxDecoration(
                            shape: BoxShape.circle,
                            color: i < checked
                                ? ac.success
                                : Colors.transparent,
                            border: Border.all(
                              color: i < checked ? ac.success : ac.border,
                              width: 1.5,
                            ),
                          ),
                          child: i < checked
                              ? const Icon(
                                  Icons.check_rounded,
                                  size: 12,
                                  color: Colors.white,
                                )
                              : null,
                        ),
                        if (i < 3)
                          Expanded(
                            child: Container(
                              height: 1.5,
                              color: i < checked - 1 ? ac.success : ac.border,
                            ),
                          ),
                      ],
                    ],
                  ),
                ],
              ),
            ),
          ],
        );
      },
    );
  }
}

// ── Itinéraire Google Maps ───────────────────────────────────────────────────

class _Maps extends StatefulWidget {
  const _Maps();
  @override
  State<_Maps> createState() => _MapsState();
}

class _MapsState extends State<_Maps>
    with SingleTickerProviderStateMixin, _Loop {
  @override
  Duration get period => const Duration(milliseconds: 4200);

  @override
  Widget build(BuildContext context) {
    final ac = context.ac;
    return AnimatedBuilder(
      animation: loop,
      builder: (context, _) {
        final still = !loop.isAnimating;
        final draw = still ? 1.0 : phase(0.1, 0.65, Curves.easeInOutCubic);
        final pin = still ? 1.0 : phase(0.6, 0.72, Curves.elasticOut);
        return Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            ClipRRect(
              borderRadius: BorderRadius.circular(12),
              child: SizedBox(
                height: 110,
                child: CustomPaint(
                  painter: _MapPainter(
                    progress: draw,
                    pin: pin,
                    ground: ac.brightness == Brightness.dark
                        ? Color.lerp(ac.surface, ac.secretariatAccent, 0.08)!
                        : const Color(0xFFF1ECE2),
                    street: ac.brightness == Brightness.dark
                        ? ac.border.withValues(alpha: 0.5)
                        : Colors.white,
                    sea: ac.secretariatAccentLight.withValues(alpha: 0.8),
                    route: const Color(0xFF1A73E8),
                    pinColor: ac.alertColor,
                  ),
                ),
              ),
            ),
            const SizedBox(height: 8),
            Row(
              children: [
                Icon(Icons.place_outlined, size: 15, color: ac.infoAccent),
                const SizedBox(width: 5),
                Expanded(
                  child: Text(
                    'Avenue Georges Clemenceau, Plateau',
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: TextStyle(
                      fontFamily: FontFamily.sans,
                      fontSize: 11.5,
                      color: ac.midTone,
                    ),
                  ),
                ),
                Container(
                  padding: const EdgeInsets.symmetric(
                    horizontal: 9,
                    vertical: 5,
                  ),
                  decoration: BoxDecoration(
                    color: ac.infoAccent,
                    borderRadius: BorderRadius.circular(999),
                  ),
                  child: Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Icon(
                        Icons.directions_rounded,
                        size: 13,
                        color: ac.onAccent,
                      ),
                      const SizedBox(width: 4),
                      Text(
                        'Itinéraire',
                        style: TextStyle(
                          fontFamily: FontFamily.geoBold,
                          fontSize: 10.5,
                          color: ac.onAccent,
                        ),
                      ),
                    ],
                  ),
                ),
              ],
            ),
          ],
        );
      },
    );
  }
}

class _MapPainter extends CustomPainter {
  final double progress;
  final double pin;
  final Color ground, street, sea, route, pinColor;

  _MapPainter({
    required this.progress,
    required this.pin,
    required this.ground,
    required this.street,
    required this.sea,
    required this.route,
    required this.pinColor,
  });

  @override
  void paint(Canvas canvas, Size size) {
    final w = size.width, h = size.height;
    canvas.drawRect(Offset.zero & size, Paint()..color = ground);

    // Mer (golfe de Tadjourah) en haut à droite.
    final seaPath = Path()
      ..moveTo(w * 0.62, 0)
      ..quadraticBezierTo(w * 0.7, h * 0.28, w, h * 0.34)
      ..lineTo(w, 0)
      ..close();
    canvas.drawPath(seaPath, Paint()..color = sea);

    // Rues
    final s = Paint()
      ..color = street
      ..strokeWidth = 5
      ..strokeCap = StrokeCap.round;
    canvas.drawLine(Offset(0, h * 0.72), Offset(w, h * 0.55), s);
    canvas.drawLine(Offset(w * 0.22, h), Offset(w * 0.34, 0), s);
    canvas.drawLine(
      Offset(w * 0.55, h),
      Offset(w * 0.6, h * 0.1),
      s..strokeWidth = 4,
    );
    canvas.drawLine(
      Offset(0, h * 0.3),
      Offset(w * 0.6, h * 0.38),
      s..strokeWidth = 3,
    );
    canvas.drawLine(
      Offset(w * 0.75, h),
      Offset(w * 0.9, h * 0.4),
      s..strokeWidth = 3,
    );

    // Itinéraire tracé progressivement.
    final start = Offset(w * 0.12, h * 0.82);
    final end = Offset(w * 0.8, h * 0.5);
    final path = Path()
      ..moveTo(start.dx, start.dy)
      ..lineTo(w * 0.27, h * 0.7)
      ..lineTo(w * 0.31, h * 0.36)
      ..lineTo(w * 0.59, h * 0.4)
      ..lineTo(w * 0.57, h * 0.6)
      ..lineTo(end.dx, end.dy);
    final routePaint = Paint()
      ..color = route
      ..style = PaintingStyle.stroke
      ..strokeWidth = 4
      ..strokeCap = StrokeCap.round
      ..strokeJoin = StrokeJoin.round;
    for (final m in path.computeMetrics()) {
      canvas.drawPath(m.extractPath(0, m.length * progress), routePaint);
    }

    // Position de départ
    canvas.drawCircle(start, 7, Paint()..color = route.withValues(alpha: 0.25));
    canvas.drawCircle(start, 4.5, Paint()..color = Colors.white);
    canvas.drawCircle(start, 3.2, Paint()..color = route);

    // Épingle d'arrivée
    if (pin > 0) {
      canvas.save();
      canvas.translate(end.dx, end.dy);
      canvas.scale(pin.clamp(0.0, 1.3));
      final p = Path()
        ..moveTo(0, 0)
        ..cubicTo(-9, -10, -9, -22, 0, -22)
        ..cubicTo(9, -22, 9, -10, 0, 0)
        ..close();
      canvas.drawShadow(p, Colors.black, 2, false);
      canvas.drawPath(p, Paint()..color = pinColor);
      canvas.drawCircle(
        const Offset(0, -14),
        3.2,
        Paint()..color = Colors.white,
      );
      canvas.restore();
    }
  }

  @override
  bool shouldRepaint(_MapPainter old) =>
      old.progress != progress || old.pin != pin || old.ground != ground;
}

// ── Ton des réponses ─────────────────────────────────────────────────────────

class _Tone extends StatefulWidget {
  const _Tone();
  @override
  State<_Tone> createState() => _ToneState();
}

class _ToneState extends State<_Tone>
    with SingleTickerProviderStateMixin, _Loop {
  static const _tones = [
    (
      'Formel',
      'Bonjour Monsieur. Voici la liste des pièces à fournir pour votre demande.',
    ),
    ('Neutre', 'Bonjour ! Voici les pièces à fournir pour votre demande.'),
    (
      'Décontracté',
      'Salut ! Pas de souci, voilà ce qu\'il te faut pour ta demande.',
    ),
  ];

  @override
  Duration get period => const Duration(milliseconds: 7500);

  @override
  Widget build(BuildContext context) {
    final ac = context.ac;
    return AnimatedBuilder(
      animation: loop,
      builder: (context, _) {
        final i = loop.isAnimating
            ? (loop.value * _tones.length).floor() % _tones.length
            : 1;
        return Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Container(
              padding: const EdgeInsets.all(3),
              decoration: BoxDecoration(
                color: ac.surface,
                borderRadius: BorderRadius.circular(999),
                border: Border.all(color: ac.border),
              ),
              child: LayoutBuilder(
                builder: (context, c) {
                  final slot = c.maxWidth / _tones.length;
                  return Stack(
                    children: [
                      AnimatedPositioned(
                        duration: const Duration(milliseconds: 380),
                        curve: Curves.easeOutCubic,
                        left: slot * i,
                        width: slot,
                        top: 0,
                        bottom: 0,
                        child: Container(
                          decoration: BoxDecoration(
                            color: ac.secretariatAccent,
                            borderRadius: BorderRadius.circular(999),
                          ),
                        ),
                      ),
                      Row(
                        children: [
                          for (final (j, t) in _tones.indexed)
                            Expanded(
                              child: Padding(
                                padding: const EdgeInsets.symmetric(
                                  vertical: 6,
                                ),
                                child: Center(
                                  child: Text(
                                    t.$1,
                                    style: TextStyle(
                                      fontFamily: FontFamily.geoMedium,
                                      fontSize: 11.5,
                                      color: j == i ? ac.onAccent : ac.midTone,
                                    ),
                                  ),
                                ),
                              ),
                            ),
                        ],
                      ),
                    ],
                  );
                },
              ),
            ),
            const SizedBox(height: 10),
            SizedBox(
              height: 50,
              child: AnimatedSwitcher(
                duration: const Duration(milliseconds: 320),
                transitionBuilder: (child, a) => FadeTransition(
                  opacity: a,
                  child: SlideTransition(
                    position: Tween(
                      begin: const Offset(0, 0.15),
                      end: Offset.zero,
                    ).animate(a),
                    child: child,
                  ),
                ),
                child: Align(
                  key: ValueKey(i),
                  alignment: Alignment.topLeft,
                  child: _AmiinBubble(_Msg.amiin(_tones[i].$2)),
                ),
              ),
            ),
          ],
        );
      },
    );
  }
}

// ── Célébration finale ───────────────────────────────────────────────────────

class _Celebration extends StatefulWidget {
  const _Celebration();
  @override
  State<_Celebration> createState() => _CelebrationState();
}

class _CelebrationState extends State<_Celebration>
    with SingleTickerProviderStateMixin, _Loop {
  @override
  Duration get period => const Duration(milliseconds: 3600);

  // Confettis déterministes (pas d'aléa à chaque image).
  static final _bits = List.generate(26, (i) {
    final r = math.Random(i * 7919);
    return (
      angle: r.nextDouble() * math.pi * 2,
      dist: 40 + r.nextDouble() * 80,
      size: 3 + r.nextDouble() * 4,
      delay: r.nextDouble() * 0.35,
      kind: i % 3,
    );
  });

  @override
  Widget build(BuildContext context) {
    final ac = context.ac;
    final colors = [ac.secretariatAccent, ac.infoAccent, ac.alertColor];
    return SizedBox(
      height: 96,
      child: AnimatedBuilder(
        animation: loop,
        builder: (context, _) {
          final still = !loop.isAnimating;
          return Stack(
            alignment: Alignment.center,
            clipBehavior: Clip.none,
            children: [
              for (final b in _bits)
                Builder(
                  builder: (context) {
                    final t = still
                        ? 0.7
                        : ((loop.value - b.delay) / 0.6).clamp(0.0, 1.0);
                    if (t <= 0) return const SizedBox.shrink();
                    final e = Curves.easeOutCubic.transform(t);
                    final dx = math.cos(b.angle) * b.dist * e * 1.4;
                    final dy =
                        math.sin(b.angle) * b.dist * e * 0.6 + 20 * t * t;
                    return Transform.translate(
                      offset: Offset(dx, dy),
                      child: Opacity(
                        opacity: (1 - t).clamp(0.0, 1.0),
                        child: Transform.rotate(
                          angle: b.angle + t * 4,
                          child: Container(
                            width: b.size * (b.kind == 1 ? 2 : 1),
                            height: b.size,
                            decoration: BoxDecoration(
                              color: colors[b.kind],
                              borderRadius: BorderRadius.circular(
                                b.kind == 0 ? b.size : 1,
                              ),
                            ),
                          ),
                        ),
                      ),
                    );
                  },
                ),
            ],
          );
        },
      ),
    );
  }
}
