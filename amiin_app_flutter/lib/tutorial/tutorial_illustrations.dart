// ─── Didacticiel ── Mini-démonstrations ──────────────────────────────────────
// Petites scènes animées, dans la charte d'Amiin, qui montrent ce que fait
// une fonctionnalité sans rien modifier dans les données de l'utilisateur :
// conversation type, dictée, modification d'un rendez-vous, barre de
// complétion d'une démarche, itinéraire… Elles bouclent doucement et se
// figent sur leur état final quand les animations sont réduites.

import 'dart:math' as math;

import 'package:flutter/material.dart';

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
      TutorialIllustration.welcome => const _Welcome(),
      TutorialIllustration.pillars => const _Pillars(),
      TutorialIllustration.chatAnswer => _ChatDemo(
        messages: [
          const _Msg.user('Quels papiers pour renouveler mon passeport ?'),
          _Msg.amiin(
            'Il vous faut l\'ancien passeport, votre carte d\'identité et '
            'deux photos d\'identité. Le dossier se dépose à la DGPN.',
            source: 'Source : e-gouv.dj',
          ),
        ],
      ),
      TutorialIllustration.questionTypes => const _QuestionTypes(),
      TutorialIllustration.voice => const _Voice(),
      TutorialIllustration.voiceCreate => _ChatDemo(
        messages: [
          const _Msg.user(
            'Ajoute un rendez-vous chez le dentiste jeudi à 10 h',
            voice: true,
          ),
          _Msg.amiin(
            'C\'est noté, je vous le rappellerai la veille.',
            card: _Card.event('Dentiste', 'Jeudi · 10:00'),
          ),
        ],
      ),
      TutorialIllustration.eventEdit => const _EventEdit(),
      TutorialIllustration.demarcheSteps => const _DemarcheSteps(),
      TutorialIllustration.progressReminder => const _ProgressReminder(),
      TutorialIllustration.maps => const _Maps(),
      TutorialIllustration.chatEvents => _ChatDemo(
        messages: [
          const _Msg.user('Rendez-vous à la CNSS lundi à 9 h'),
          _Msg.amiin(
            'C\'est inscrit dans votre agenda.',
            card: _Card.event('CNSS', 'Lundi · 09:00'),
          ),
          const _Msg.user('Décale-le à 11 h'),
          _Msg.amiin(
            'Déplacé à 11 h.',
            card: _Card.event('CNSS', 'Lundi · 11:00', changed: true),
          ),
          const _Msg.user('Finalement, annule-le'),
          const _Msg.amiin('Rendez-vous supprimé.'),
        ],
      ),
      TutorialIllustration.chatNotes => _ChatDemo(
        messages: [
          const _Msg.user(
            'Note : acheter du lait, appeler Hassan',
            voice: true,
          ),
          _Msg.amiin(
            'Note créée.',
            card: _Card.note('À faire', '• Acheter du lait\n• Appeler Hassan'),
          ),
          const _Msg.user('Ajoute « du pain » à cette note'),
          _Msg.amiin(
            'Note mise à jour.',
            card: _Card.note(
              'À faire',
              '• Acheter du lait\n• Appeler Hassan\n• Du pain',
              changed: true,
            ),
          ),
        ],
      ),
      TutorialIllustration.chatDemarches => _ChatDemo(
        messages: [
          const _Msg.user('Je dois refaire ma carte d\'identité'),
          const _Msg.amiin(
            'Voici les pièces et les étapes. Je lance le suivi ?',
          ),
          const _Msg.user('Oui'),
          _Msg.amiin(
            'Suivi créé.',
            card: _Card.demarche('Carte nationale d\'identité', 0.0),
          ),
          const _Msg.user('Où j\'en suis ?'),
          _Msg.amiin(
            'Étape 2 sur 4 : déposer le dossier.',
            card: _Card.demarche('Carte nationale d\'identité', 0.5),
          ),
        ],
      ),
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
        kind == TutorialIllustration.welcome ||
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

class _Welcome extends StatefulWidget {
  const _Welcome();
  @override
  State<_Welcome> createState() => _WelcomeState();
}

class _WelcomeState extends State<_Welcome>
    with SingleTickerProviderStateMixin, _Loop {
  @override
  Duration get period => const Duration(milliseconds: 2800);

  @override
  Widget build(BuildContext context) {
    final ac = context.ac;
    return SizedBox(
      height: 120,
      child: AnimatedBuilder(
        animation: loop,
        builder: (context, _) => Stack(
          alignment: Alignment.center,
          children: [
            for (final (i, color) in [
              ac.secretariatAccent,
              ac.infoAccent,
            ].indexed)
              Builder(
                builder: (context) {
                  final t = (loop.value + i * 0.5) % 1.0;
                  return Container(
                    width: 64 + 60 * t,
                    height: 64 + 60 * t,
                    decoration: BoxDecoration(
                      shape: BoxShape.circle,
                      border: Border.all(
                        color: color.withValues(alpha: 0.5 * (1 - t)),
                        width: 2,
                      ),
                    ),
                  );
                },
              ),
            Container(
              width: 76,
              height: 76,
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                color: ac.surface,
                boxShadow: [
                  BoxShadow(
                    color: ac.secretariatAccent.withValues(alpha: 0.25),
                    blurRadius: 24,
                    spreadRadius: -4,
                  ),
                ],
              ),
              alignment: Alignment.center,
              child: const AmiinLogo(
                size: 46,
                variant: AmiinLogoVariant.turquoise,
              ),
            ),
          ],
        ),
      ),
    );
  }
}

// ── Les deux rôles ───────────────────────────────────────────────────────────

class _Pillars extends StatefulWidget {
  const _Pillars();
  @override
  State<_Pillars> createState() => _PillarsState();
}

class _PillarsState extends State<_Pillars>
    with SingleTickerProviderStateMixin, _Loop {
  @override
  Duration get period => const Duration(milliseconds: 900);
  @override
  bool get repeat => false;

  @override
  Widget build(BuildContext context) {
    final ac = context.ac;
    Widget pillar(
      int i,
      Color color,
      Color bg,
      Color text,
      IconData icon,
      String n,
      String title,
      String items,
    ) {
      return Expanded(
        child: AnimatedBuilder(
          animation: loop,
          builder: (context, child) {
            final t = phase(i * 0.3, 0.6 + i * 0.4);
            return Opacity(
              opacity: t,
              child: Transform.translate(
                offset: Offset(0, 12 * (1 - t)),
                child: child,
              ),
            );
          },
          child: Container(
            padding: const EdgeInsets.all(12),
            decoration: BoxDecoration(
              color: bg,
              borderRadius: BorderRadius.circular(14),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Container(
                      width: 30,
                      height: 30,
                      decoration: BoxDecoration(
                        color: color,
                        borderRadius: BorderRadius.circular(9),
                      ),
                      child: Icon(icon, size: 17, color: ac.onAccent),
                    ),
                    const Spacer(),
                    Text(
                      n,
                      style: TextStyle(
                        fontFamily: FontFamily.geoBold,
                        fontSize: 18,
                        color: color.withValues(alpha: 0.5),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 10),
                Text(
                  title,
                  style: TextStyle(
                    fontFamily: FontFamily.geoBold,
                    fontSize: 13.5,
                    color: text,
                    height: 1.2,
                  ),
                ),
                const SizedBox(height: 4),
                Text(
                  items,
                  style: TextStyle(
                    fontFamily: FontFamily.sans,
                    fontSize: 11.5,
                    color: text.withValues(alpha: 0.8),
                    height: 1.35,
                  ),
                ),
              ],
            ),
          ),
        ),
      );
    }

    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        pillar(
          0,
          ac.infoAccent,
          ac.infoAccentLight,
          ac.infoAccentDark,
          Icons.menu_book_rounded,
          '1',
          'Expert de Djibouti',
          'Démarches, droit, services : les informations utiles et sourcées.',
        ),
        const SizedBox(width: 10),
        pillar(
          1,
          ac.secretariatAccent,
          ac.secretariatAccentLight,
          ac.secretariatAccentDark,
          Icons.event_note_rounded,
          '2',
          'Secrétaire IA',
          'Rendez-vous, notes, rappels et suivi de vos démarches.',
        ),
      ],
    );
  }
}

// ── Conversation type ────────────────────────────────────────────────────────

enum _CardKind { event, note, demarche }

class _Card {
  final _CardKind kind;
  final String title;
  final String subtitle;
  final double progress;
  final bool changed;

  _Card.event(this.title, this.subtitle, {this.changed = false})
    : kind = _CardKind.event,
      progress = 0;
  _Card.note(this.title, this.subtitle, {this.changed = false})
    : kind = _CardKind.note,
      progress = 0;
  _Card.demarche(this.title, this.progress)
    : kind = _CardKind.demarche,
      subtitle = '',
      changed = false;
}

class _Msg {
  final bool user;
  final String text;
  final bool voice;
  final String? source;
  final _Card? card;

  const _Msg.user(this.text, {this.voice = false})
    : user = true,
      source = null,
      card = null;
  const _Msg.amiin(this.text, {this.source, this.card})
    : user = false,
      voice = false;
}

class _ChatDemo extends StatefulWidget {
  final List<_Msg> messages;
  const _ChatDemo({required this.messages});

  @override
  State<_ChatDemo> createState() => _ChatDemoState();
}

class _ChatDemoState extends State<_ChatDemo>
    with SingleTickerProviderStateMixin, _Loop {
  static const _slot = 1.5; // secondes par message
  static const _hold = 2.6; // pause sur la conversation complète

  @override
  Duration get period => Duration(
    milliseconds: ((widget.messages.length * _slot + _hold) * 1000).round(),
  );

  double get _total => widget.messages.length * _slot + _hold;

  @override
  Widget build(BuildContext context) {
    final ac = context.ac;
    // Fenêtre de discussion de hauteur fixe : les messages arrivent en bas et
    // poussent les plus anciens vers le haut, comme dans le vrai chat. La
    // bulle du didacticiel garde ainsi une taille stable.
    final height = widget.messages.length > 2 ? 200.0 : 165.0;
    return AnimatedBuilder(
      animation: loop,
      builder: (context, _) {
        final secs = loop.value * _total;
        // Fondu de sortie avant de recommencer.
        final fadeOut = loop.value >= 1
            ? 1.0
            : 1 - ((secs - (_total - 0.4)) / 0.4).clamp(0.0, 1.0);
        return Opacity(
          opacity: fadeOut,
          child: SizedBox(
            height: height,
            child: ShaderMask(
              blendMode: BlendMode.dstIn,
              shaderCallback: (r) => LinearGradient(
                begin: Alignment.topCenter,
                end: Alignment.bottomCenter,
                colors: [
                  ac.page.withValues(alpha: 0),
                  Colors.black,
                  Colors.black,
                ],
                stops: const [0, 0.14, 1],
              ).createShader(r),
              child: ClipRect(
                child: OverflowBox(
                  alignment: Alignment.bottomCenter,
                  minHeight: 0,
                  maxHeight: double.infinity,
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      for (var i = 0; i < widget.messages.length; i++)
                        ..._buildMessage(widget.messages[i], secs - i * _slot),
                    ],
                  ),
                ),
              ),
            ),
          ),
        );
      },
    );
  }

  List<Widget> _buildMessage(_Msg m, double localSecs) {
    final done = loop.value >= 1;
    if (!done && localSecs <= 0) return const [];
    // Amiin « réfléchit » 0,55 s (trois points) avant d'afficher sa réponse.
    const think = 0.55;
    if (!m.user && !done && localSecs < think) {
      return [
        Padding(
          padding: const EdgeInsets.only(bottom: 6),
          child: Align(
            alignment: Alignment.centerLeft,
            child: _Dots(t: localSecs / think),
          ),
        ),
      ];
    }
    final grow = done
        ? 1.0
        : Curves.easeOutCubic.transform(
            ((localSecs - (m.user ? 0 : think)) / 0.35).clamp(0.0, 1.0),
          );
    return [
      ClipRect(
        child: Align(
          alignment: Alignment.topCenter,
          heightFactor: grow,
          child: Opacity(
            opacity: grow,
            child: Padding(
              padding: const EdgeInsets.only(bottom: 6),
              child: m.user ? _UserBubble(m) : _AmiinBubble(m),
            ),
          ),
        ),
      ),
    ];
  }
}

class _UserBubble extends StatelessWidget {
  final _Msg m;
  const _UserBubble(this.m);

  @override
  Widget build(BuildContext context) {
    final ac = context.ac;
    return Align(
      alignment: Alignment.centerRight,
      child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 250),
        child: Container(
          padding: const EdgeInsets.symmetric(horizontal: 11, vertical: 7),
          decoration: BoxDecoration(
            color: ac.secretariatAccent,
            borderRadius: const BorderRadius.only(
              topLeft: Radius.circular(14),
              topRight: Radius.circular(14),
              bottomLeft: Radius.circular(14),
              bottomRight: Radius.circular(4),
            ),
          ),
          child: Text.rich(
            TextSpan(
              children: [
                if (m.voice)
                  WidgetSpan(
                    alignment: PlaceholderAlignment.middle,
                    child: Padding(
                      padding: const EdgeInsets.only(right: 4),
                      child: Icon(
                        Icons.mic,
                        size: 13,
                        color: ac.onAccent.withValues(alpha: 0.85),
                      ),
                    ),
                  ),
                TextSpan(text: m.text),
              ],
            ),
            style: TextStyle(
              fontFamily: FontFamily.sans,
              fontSize: 12.5,
              color: ac.onAccent,
              height: 1.35,
            ),
          ),
        ),
      ),
    );
  }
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
                    if (m.source != null) ...[
                      const SizedBox(height: 5),
                      Container(
                        padding: const EdgeInsets.symmetric(
                          horizontal: 6,
                          vertical: 2,
                        ),
                        decoration: BoxDecoration(
                          color: ac.infoAccentLight,
                          borderRadius: BorderRadius.circular(5),
                        ),
                        child: Text(
                          m.source!,
                          style: TextStyles.sourceRef(
                            context,
                          ).copyWith(color: ac.infoAccentDark, fontSize: 9.5),
                        ),
                      ),
                    ],
                  ],
                ),
              ),
              if (m.card != null) ...[
                const SizedBox(height: 5),
                _CardView(m.card!),
              ],
            ],
          ),
        ),
      ],
    );
  }
}

class _CardView extends StatelessWidget {
  final _Card card;
  const _CardView(this.card);

  @override
  Widget build(BuildContext context) {
    final ac = context.ac;
    final isDemarche = card.kind == _CardKind.demarche;
    final color = isDemarche ? ac.infoAccent : ac.secretariatAccent;
    final icon = switch (card.kind) {
      _CardKind.event => Icons.event_rounded,
      _CardKind.note => Icons.sticky_note_2_outlined,
      _CardKind.demarche => Icons.assignment_rounded,
    };
    return Container(
      padding: const EdgeInsets.fromLTRB(9, 8, 10, 8),
      decoration: BoxDecoration(
        color: ac.surface,
        borderRadius: BorderRadius.circular(11),
        border: Border(left: BorderSide(color: color, width: 3)),
        boxShadow: [
          BoxShadow(
            color: ac.ink.withValues(alpha: 0.06),
            blurRadius: 8,
            offset: const Offset(0, 2),
          ),
        ],
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(icon, size: 16, color: color),
          const SizedBox(width: 7),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Flexible(
                      child: Text(
                        card.title,
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        style: TextStyle(
                          fontFamily: FontFamily.geoBold,
                          fontSize: 12,
                          color: ac.ink,
                        ),
                      ),
                    ),
                    if (card.changed) ...[
                      const SizedBox(width: 6),
                      _Pill('Modifié', color),
                    ],
                  ],
                ),
                const SizedBox(height: 3),
                if (isDemarche)
                  _MiniProgress(value: card.progress, color: color)
                else
                  Text(
                    card.subtitle,
                    style: TextStyle(
                      fontFamily: FontFamily.sans,
                      fontSize: 11,
                      color: ac.midTone,
                      height: 1.35,
                    ),
                  ),
              ],
            ),
          ),
        ],
      ),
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

class _Dots extends StatelessWidget {
  final double t;
  const _Dots({required this.t});

  @override
  Widget build(BuildContext context) {
    final ac = context.ac;
    return Row(
      children: [
        const SizedBox(width: 28),
        Container(
          padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 8),
          decoration: BoxDecoration(
            color: ac.surface,
            borderRadius: BorderRadius.circular(12),
            border: Border.all(color: ac.border.withValues(alpha: 0.8)),
          ),
          child: Row(
            children: [
              for (var i = 0; i < 3; i++)
                Container(
                  width: 5,
                  height: 5,
                  margin: const EdgeInsets.symmetric(horizontal: 1.5),
                  decoration: BoxDecoration(
                    shape: BoxShape.circle,
                    color: ac.muted.withValues(
                      alpha:
                          0.35 +
                          0.65 *
                              (0.5 +
                                  0.5 *
                                      math.sin(
                                        (t * 2 - i * 0.33) * math.pi * 2,
                                      )),
                    ),
                  ),
                ),
            ],
          ),
        ),
      ],
    );
  }
}

// ── Exemples de questions ────────────────────────────────────────────────────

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

class _Voice extends StatefulWidget {
  const _Voice();
  @override
  State<_Voice> createState() => _VoiceState();
}

class _VoiceState extends State<_Voice>
    with SingleTickerProviderStateMixin, _Loop {
  static const _text = 'Quels documents pour une carte d\'identité ?';

  @override
  Duration get period => const Duration(milliseconds: 4200);

  @override
  Widget build(BuildContext context) {
    final ac = context.ac;
    return AnimatedBuilder(
      animation: loop,
      builder: (context, _) {
        final listening = phase(0.05, 0.1) > 0 && loop.value < 0.7;
        final typed = (_text.length * phase(0.12, 0.65, Curves.linear)).round();
        final ring = (loop.value * 3) % 1.0;
        return Row(
          children: [
            SizedBox(
              width: 58,
              height: 58,
              child: Stack(
                alignment: Alignment.center,
                children: [
                  if (listening)
                    Container(
                      width: 36 + 22 * ring,
                      height: 36 + 22 * ring,
                      decoration: BoxDecoration(
                        shape: BoxShape.circle,
                        color: ac.secretariatAccent.withValues(
                          alpha: 0.25 * (1 - ring),
                        ),
                      ),
                    ),
                  AnimatedContainer(
                    duration: const Duration(milliseconds: 200),
                    width: 40,
                    height: 40,
                    decoration: BoxDecoration(
                      shape: BoxShape.circle,
                      color: listening
                          ? ac.secretariatAccent
                          : ac.secretariatAccent.withValues(alpha: 0.14),
                    ),
                    child: Icon(
                      listening ? Icons.mic : Icons.mic_none,
                      size: 20,
                      color: listening ? ac.onAccent : ac.secretariatAccent,
                    ),
                  ),
                ],
              ),
            ),
            const SizedBox(width: 10),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  // Onde sonore
                  SizedBox(
                    height: 22,
                    child: Row(
                      children: [
                        for (var i = 0; i < 22; i++)
                          Expanded(
                            child: Center(
                              child: Container(
                                width: 3,
                                height: listening
                                    ? 4 +
                                          16 *
                                              (0.5 +
                                                      0.5 *
                                                          math.sin(
                                                            loop.value * 40 +
                                                                i * 0.9,
                                                          ))
                                                  .abs() *
                                              (0.4 +
                                                  0.6 *
                                                      math.sin(
                                                        i / 22 * math.pi,
                                                      ))
                                    : 3,
                                decoration: BoxDecoration(
                                  color: ac.secretariatAccent.withValues(
                                    alpha: listening ? 0.85 : 0.3,
                                  ),
                                  borderRadius: BorderRadius.circular(2),
                                ),
                              ),
                            ),
                          ),
                      ],
                    ),
                  ),
                  const SizedBox(height: 6),
                  SizedBox(
                    height: 34,
                    child: Text(
                      typed == 0 ? 'En écoute…' : _text.substring(0, typed),
                      maxLines: 2,
                      style: TextStyle(
                        fontFamily: FontFamily.sans,
                        fontSize: 12.5,
                        height: 1.3,
                        color: typed == 0 ? ac.muted : ac.ink,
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

// ── Modifier / supprimer un rendez-vous ──────────────────────────────────────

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
      height: 140,
      child: AnimatedBuilder(
        animation: loop,
        builder: (context, _) {
          final still = !loop.isAnimating;
          final logo = still ? 1.0 : phase(0, 0.22, Curves.elasticOut);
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
              for (final (i, color) in [
                ac.secretariatAccent,
                ac.infoAccent,
              ].indexed)
                Builder(
                  builder: (context) {
                    final t = (loop.value * 2 + i * 0.5) % 1.0;
                    return Container(
                      width: 80 + 50 * t,
                      height: 80 + 50 * t,
                      decoration: BoxDecoration(
                        shape: BoxShape.circle,
                        border: Border.all(
                          color: color.withValues(alpha: 0.4 * (1 - t)),
                          width: 2,
                        ),
                      ),
                    );
                  },
                ),
              Transform.scale(
                scale: logo,
                child: Container(
                  width: 84,
                  height: 84,
                  decoration: BoxDecoration(
                    shape: BoxShape.circle,
                    gradient: LinearGradient(
                      begin: Alignment.topLeft,
                      end: Alignment.bottomRight,
                      colors: [ac.secretariatAccent, ac.secretariatAccentDark],
                    ),
                    boxShadow: [
                      BoxShadow(
                        color: ac.secretariatAccent.withValues(alpha: 0.4),
                        blurRadius: 24,
                        spreadRadius: -4,
                      ),
                    ],
                  ),
                  alignment: Alignment.center,
                  child: const AmiinLogo(
                    size: 48,
                    variant: AmiinLogoVariant.mono,
                  ),
                ),
              ),
            ],
          );
        },
      ),
    );
  }
}
