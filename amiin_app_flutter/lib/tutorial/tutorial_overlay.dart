// ─── Didacticiel ── Superposition ────────────────────────────────────────────
// Posée au-dessus de toute l'application (MaterialApp.builder). Pendant le
// didacticiel :
//   • un voile d'encre couvre l'écran, percé d'un « projecteur » qui glisse
//     d'un élément à l'autre et le met au premier plan (halo pulsé) ;
//   • une bulle en verre, aux couleurs du chapitre (turquoise secrétariat,
//     ocre information), explique l'élément, avec une mini-démonstration,
//     une barre d'avancement et les boutons Passer / Suivant ;
//   • un indicateur « touchez ici » montre où cliquer.
// Hors didacticiel, elle ne dessine rien et laisse passer tous les gestes.

import 'dart:math' as math;
import 'dart:ui' show ImageFilter;

import 'package:flutter/material.dart';
import 'package:flutter/scheduler.dart';
import 'package:flutter/services.dart';

import '../theme/elevation.dart';
import '../theme/themes.dart';
import '../theme/typography.dart';
import 'tutorial_anchor.dart';
import 'tutorial_controller.dart';
import 'tutorial_illustrations.dart';
import 'tutorial_steps.dart';

/// Couleur d'accent d'un chapitre, selon la charte.
Color tutorialAccent(BuildContext context, TutorialMode mode) => switch (mode) {
  TutorialMode.info => context.ac.infoAccent,
  TutorialMode.secretariat => context.ac.secretariatAccent,
  TutorialMode.brand => context.ac.secretariatAccent,
};

class TutorialOverlay extends StatefulWidget {
  final Widget child;
  final TutorialController? controller;

  const TutorialOverlay({super.key, required this.child, this.controller});

  @override
  State<TutorialOverlay> createState() => _TutorialOverlayState();
}

class _TutorialOverlayState extends State<TutorialOverlay>
    with TickerProviderStateMixin {
  TutorialController get _c => widget.controller ?? tutorial;

  late final Ticker _ticker;
  late final AnimationController _pulse;
  late final AnimationController _veil;
  Duration _last = Duration.zero;

  /// Projecteur affiché (lissé) et visé (mesuré sur l'élément).
  Rect? _hole;
  Rect? _target;

  @override
  void initState() {
    super.initState();
    _ticker = createTicker(_onTick);
    _pulse = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 1600),
    );
    _veil = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 380),
    );
    _c.addListener(_onController);
    if (_c.active) _onController();
  }

  @override
  void didUpdateWidget(TutorialOverlay old) {
    super.didUpdateWidget(old);
    if ((old.controller ?? tutorial) != _c) {
      (old.controller ?? tutorial).removeListener(_onController);
      _c.addListener(_onController);
    }
  }

  @override
  void dispose() {
    _c.removeListener(_onController);
    _ticker.dispose();
    _pulse.dispose();
    _veil.dispose();
    super.dispose();
  }

  void _onController() {
    if (_c.active) {
      if (!_ticker.isActive) {
        _last = Duration.zero;
        _ticker.start();
      }
      if (!_pulse.isAnimating) _pulse.repeat();
      _veil.forward();
    } else {
      _veil.reverse().whenComplete(() {
        if (!mounted || _c.active) return;
        _ticker.stop();
        _pulse.stop();
        setState(() {
          _hole = null;
          _target = null;
        });
      });
    }
    setState(() {});
  }

  // Mesure l'élément visé à chaque image et fait glisser le projecteur vers
  // lui (amorti exponentiel : fluide, sans à-coup, même si l'élément bouge).
  void _onTick(Duration elapsed) {
    final dt = _last == Duration.zero
        ? 1 / 60
        : (elapsed - _last).inMicroseconds / 1e6;
    _last = elapsed;

    // Changement d'écran en cours : le projecteur attend sur place, puis
    // glisse vers le nouvel élément une fois la page installée.
    if (_c.active && _c.settling) {
      if (_target != null) setState(() => _target = null);
      return;
    }
    final anchor = _c.active ? _c.step.anchor : null;
    final measured = anchor == null ? null : TutorialAnchor.rectOf(anchor);
    final size = MediaQuery.sizeOf(context);
    final screen = Offset.zero & size;
    // Un élément hors écran (liste pas encore défilée) n'est pas visé.
    final target = measured != null && screen.overlaps(measured)
        ? measured.intersect(screen.inflate(40))
        : null;

    final reduce = MediaQuery.of(context).disableAnimations;
    // Sans cible : le projecteur se referme vers le centre.
    final aim =
        target?.inflate(_pad(target)) ??
        Rect.fromCenter(center: size.center(Offset.zero), width: 0, height: 0);
    final from =
        _hole ??
        (target != null
            ? screen.inflate(60) // première cible : le projecteur se resserre
            : aim);
    final k = reduce ? 1.0 : 1 - math.exp(-dt * 11);
    final next = Rect.lerp(from, aim, k)!;

    final changed =
        _target != target ||
        _hole == null ||
        (next.topLeft - _hole!.topLeft).distance > 0.1 ||
        (next.bottomRight - _hole!.bottomRight).distance > 0.1;
    if (changed) {
      setState(() {
        _hole = next;
        _target = target;
      });
    }
  }

  double _pad(Rect r) => r.shortestSide < 60 ? 6 : 8;

  @override
  Widget build(BuildContext context) {
    final showLayer = _c.active || _veil.value > 0 || _veil.isAnimating;
    return Stack(
      textDirection: TextDirection.ltr,
      children: [
        widget.child,
        if (showLayer)
          Positioned.fill(
            child: FadeTransition(
              opacity: CurvedAnimation(parent: _veil, curve: Curves.easeOut),
              child: _buildLayer(context),
            ),
          ),
      ],
    );
  }

  Widget _buildLayer(BuildContext context) {
    final ac = context.ac;
    final dark = ac.brightness == Brightness.dark;
    final step = _c.step;
    final accent = tutorialAccent(context, step.chapter.mode);
    final hole = _hole;
    final hasHole = hole != null && hole.width > 2 && hole.height > 2;
    final veil = (dark ? Colors.black : ac.ink).withValues(
      alpha: dark ? 0.74 : 0.66,
    );
    final reduce = MediaQuery.of(context).disableAnimations;

    return Material(
      type: MaterialType.transparency,
      child: Stack(
        fit: StackFit.expand,
        children: [
          // ── Voile + projecteur ───────────────────────────────────────────
          // Absorbe tous les gestes : l'app reste visible mais immobile.
          // Toucher l'élément mis en lumière passe à l'étape suivante.
          GestureDetector(
            behavior: HitTestBehavior.opaque,
            onTapUp: (d) {
              if (hasHole && hole.contains(d.globalPosition)) _next();
            },
            child: AnimatedBuilder(
              animation: _pulse,
              builder: (context, _) => CustomPaint(
                painter: _SpotlightPainter(
                  hole: hasHole ? hole : null,
                  veil: veil,
                  accent: accent,
                  pulse: reduce ? 0 : _pulse.value,
                ),
              ),
            ),
          ),

          // ── Indicateur « touchez ici » ───────────────────────────────────
          if (step.tap && _target != null && !_c.settling)
            _TapHint(rect: _target!, accent: accent, pulse: _pulse),

          // ── Bulle ────────────────────────────────────────────────────────
          AnimatedSwitcher(
            duration: Duration(milliseconds: reduce ? 0 : 340),
            switchInCurve: Curves.easeOutCubic,
            switchOutCurve: Curves.easeInCubic,
            transitionBuilder: (child, anim) => FadeTransition(
              opacity: anim,
              child: ScaleTransition(
                scale: Tween(begin: 0.94, end: 1.0).animate(anim),
                child: child,
              ),
            ),
            child: _c.settling
                ? const SizedBox.expand(key: ValueKey('settling'))
                : SizedBox.expand(
                    key: ValueKey('step-${_c.index}'),
                    child: _placeBubble(context, step, accent),
                  ),
          ),
        ],
      ),
    );
  }

  void _next() {
    HapticFeedback.selectionClick();
    _c.next();
  }

  // Place la bulle au-dessus ou au-dessous de l'élément, selon la place
  // disponible ; centrée quand il n'y a pas d'élément visé.
  Widget _placeBubble(BuildContext context, TutorialStep step, Color accent) {
    final mq = MediaQuery.of(context);
    final size = mq.size;
    final width = math.min(size.width - 32, 420.0);
    final left = (size.width - width) / 2;
    final topLimit = mq.padding.top + 12;
    final bottomLimit = size.height - mq.padding.bottom - 12;
    final target = _target;

    Widget bubble({double? maxHeight, _Arrow? arrow, double arrowX = 0}) =>
        _TutorialBubble(
          controller: _c,
          step: step,
          accent: accent,
          maxHeight: maxHeight,
          arrow: arrow,
          arrowX: arrowX,
          onNext: _next,
        );

    if (target == null) {
      return Stack(
        children: [
          Positioned(
            left: left,
            width: width,
            top: topLimit,
            bottom: size.height - bottomLimit,
            child: Center(child: bubble(maxHeight: bottomLimit - topLimit)),
          ),
        ],
      );
    }

    final hole = target.inflate(_pad(target));
    const gap = 14.0;
    final above = hole.top - gap - topLimit;
    final below = bottomLimit - hole.bottom - gap;
    final arrowX = (target.center.dx - left).clamp(28.0, width - 28.0);

    // Élément trop grand (liste, formulaire) : la bulle se pose en bas,
    // par-dessus, sans flèche.
    if (math.max(above, below) < 230) {
      return Stack(
        children: [
          Positioned(
            left: left,
            width: width,
            bottom: size.height - bottomLimit + 70,
            child: bubble(maxHeight: (bottomLimit - topLimit) * 0.6),
          ),
        ],
      );
    }

    if (below >= above) {
      return Stack(
        children: [
          Positioned(
            left: left,
            width: width,
            top: hole.bottom + gap,
            child: bubble(maxHeight: below, arrow: _Arrow.up, arrowX: arrowX),
          ),
        ],
      );
    }
    return Stack(
      children: [
        Positioned(
          left: left,
          width: width,
          bottom: size.height - hole.top + gap,
          child: bubble(maxHeight: above, arrow: _Arrow.down, arrowX: arrowX),
        ),
      ],
    );
  }
}

// ── Voile percé + halo ───────────────────────────────────────────────────────

class _SpotlightPainter extends CustomPainter {
  final Rect? hole;
  final Color veil;
  final Color accent;
  final double pulse;

  _SpotlightPainter({
    required this.hole,
    required this.veil,
    required this.accent,
    required this.pulse,
  });

  @override
  void paint(Canvas canvas, Size size) {
    final full = Offset.zero & size;
    final h = hole;
    if (h == null) {
      canvas.drawRect(full, Paint()..color = veil);
      return;
    }
    final radius = Radius.circular(math.min(22, h.shortestSide / 2));
    final rrect = RRect.fromRectAndRadius(h, radius);
    // Pair-impair : le rectangle de l'élément troue le voile.
    final path = Path()
      ..fillType = PathFillType.evenOdd
      ..addRect(full)
      ..addRRect(rrect);
    canvas.drawPath(path, Paint()..color = veil);

    // Liseré net autour de l'élément.
    canvas.drawRRect(
      rrect,
      Paint()
        ..style = PaintingStyle.stroke
        ..strokeWidth = 2
        ..color = accent.withValues(alpha: 0.95),
    );

    // Onde qui s'élargit et s'efface : attire l'œil sans agresser.
    final t = Curves.easeOut.transform(pulse);
    final spread = 4 + 14 * t;
    canvas.drawRRect(
      RRect.fromRectAndRadius(
        h.inflate(spread),
        Radius.circular(radius.x + spread),
      ),
      Paint()
        ..style = PaintingStyle.stroke
        ..strokeWidth = 2.5 * (1 - t) + 0.5
        ..color = accent.withValues(alpha: 0.55 * (1 - t)),
    );
  }

  @override
  bool shouldRepaint(_SpotlightPainter old) =>
      old.hole != hole ||
      old.veil != veil ||
      old.accent != accent ||
      old.pulse != pulse;
}

// ── Indicateur « touchez ici » ───────────────────────────────────────────────

class _TapHint extends StatelessWidget {
  final Rect rect;
  final Color accent;
  final Animation<double> pulse;

  const _TapHint({
    required this.rect,
    required this.accent,
    required this.pulse,
  });

  @override
  Widget build(BuildContext context) {
    const size = 46.0;
    // Le doigt se pose sur le centre de l'élément, légèrement décalé pour ne
    // pas le masquer.
    final c =
        rect.center +
        Offset(math.min(rect.width / 4, 22), math.min(rect.height / 3, 18));
    return Positioned(
      left: c.dx - size / 2,
      top: c.dy - size / 2,
      width: size,
      height: size,
      child: IgnorePointer(
        child: AnimatedBuilder(
          animation: pulse,
          builder: (context, _) {
            final reduce = MediaQuery.of(context).disableAnimations;
            final v = reduce ? 0.5 : pulse.value;
            // Appui : le doigt descend (0→0.3), presse, puis remonte.
            final press = v < 0.3
                ? Curves.easeOut.transform(v / 0.3)
                : v < 0.6
                ? 1 - Curves.easeIn.transform((v - 0.3) / 0.3)
                : 0.0;
            final ripple = v < 0.3 ? 0.0 : ((v - 0.3) / 0.7).clamp(0.0, 1.0);
            return Stack(
              alignment: Alignment.center,
              children: [
                Container(
                  width: 14 + 34 * ripple,
                  height: 14 + 34 * ripple,
                  decoration: BoxDecoration(
                    shape: BoxShape.circle,
                    color: Colors.white.withValues(alpha: 0.35 * (1 - ripple)),
                  ),
                ),
                Transform.translate(
                  offset: Offset(4, 10 - 6 * press),
                  child: Transform.scale(
                    scale: 1 - 0.12 * press,
                    child: Icon(
                      Icons.touch_app_rounded,
                      size: 30,
                      color: Colors.white,
                      shadows: [
                        Shadow(color: accent, blurRadius: 12),
                        const Shadow(
                          color: Colors.black38,
                          blurRadius: 4,
                          offset: Offset(0, 2),
                        ),
                      ],
                    ),
                  ),
                ),
              ],
            );
          },
        ),
      ),
    );
  }
}

// ── Bulle ────────────────────────────────────────────────────────────────────

enum _Arrow { up, down }

class _TutorialBubble extends StatelessWidget {
  final TutorialController controller;
  final TutorialStep step;
  final Color accent;
  final double? maxHeight;
  final _Arrow? arrow;
  final double arrowX;
  final VoidCallback onNext;

  const _TutorialBubble({
    required this.controller,
    required this.step,
    required this.accent,
    required this.onNext,
    this.maxHeight,
    this.arrow,
    this.arrowX = 0,
  });

  @override
  Widget build(BuildContext context) {
    final ac = context.ac;
    final dark = ac.brightness == Brightness.dark;
    final isFinal = controller.isLast;
    final isWelcome = controller.isFirst;
    const arrowH = 9.0;

    final card = ClipRRect(
      borderRadius: BorderRadius.circular(24),
      child: BackdropFilter(
        filter: ImageFilter.blur(sigmaX: 18, sigmaY: 18),
        child: Container(
          decoration: BoxDecoration(
            gradient: LinearGradient(
              begin: Alignment.topCenter,
              end: Alignment.bottomCenter,
              colors: [
                ac.surface.withValues(alpha: dark ? 0.94 : 0.97),
                ac.surface.withValues(alpha: dark ? 0.90 : 0.93),
              ],
            ),
            borderRadius: BorderRadius.circular(24),
            border: hairline(context),
          ),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              // Filet d'accent : rappelle le mode (secrétariat / information).
              Container(height: 3, color: accent),
              Flexible(
                child: SingleChildScrollView(
                  padding: const EdgeInsets.fromLTRB(20, 16, 20, 4),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      _ChapterChip(
                        step: step,
                        accent: accent,
                        index: controller.index,
                        total: controller.steps.length,
                      ),
                      const SizedBox(height: 12),
                      Text(
                        step.title,
                        style: TextStyles.screenTitle(context).copyWith(
                          fontSize: isFinal || isWelcome ? 21 : 17,
                          height: 1.25,
                        ),
                      ),
                      const SizedBox(height: 6),
                      Text(
                        step.body,
                        style: TextStyles.body(context).copyWith(
                          fontSize: 14,
                          color: ac.midTone,
                          height: 1.5,
                        ),
                      ),
                      if (step.illustration != null) ...[
                        const SizedBox(height: 14),
                        TutorialIllustrationView(
                          kind: step.illustration!,
                          accent: accent,
                        ),
                      ],
                      const SizedBox(height: 14),
                    ],
                  ),
                ),
              ),
              Padding(
                padding: const EdgeInsets.fromLTRB(20, 0, 20, 0),
                child: _ProgressBar(value: controller.progress, accent: accent),
              ),
              Padding(
                padding: const EdgeInsets.fromLTRB(12, 8, 14, 14),
                child: Row(
                  children: [
                    if (!isFinal)
                      TextButton(
                        onPressed: controller.skip,
                        style: TextButton.styleFrom(
                          foregroundColor: ac.muted,
                          textStyle: TextStyle(
                            fontFamily: FontFamily.geoMedium,
                            fontSize: 14,
                          ),
                        ),
                        child: const Text('Passer'),
                      ),
                    const Spacer(),
                    _NextButton(
                      label: isFinal
                          ? 'Commencer'
                          : isWelcome
                          ? 'C\'est parti'
                          : 'Suivant',
                      icon: isFinal
                          ? Icons.check_rounded
                          : Icons.arrow_forward_rounded,
                      accent: accent,
                      onTap: onNext,
                    ),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );

    final shadowed = DecoratedBox(
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(24),
        boxShadow: floatShadow(context, lift: 1),
      ),
      child: card,
    );

    final body = maxHeight == null
        ? shadowed
        : ConstrainedBox(
            constraints: BoxConstraints(
              maxHeight: math.max(
                160,
                maxHeight! - (arrow == null ? 0 : arrowH),
              ),
            ),
            child: shadowed,
          );

    if (arrow == null) return body;
    final tip = Padding(
      padding: EdgeInsets.only(left: math.max(0, arrowX - 9)),
      child: Align(
        alignment: Alignment.centerLeft,
        child: CustomPaint(
          size: const Size(18, arrowH),
          painter: _ArrowPainter(
            color: ac.surface.withValues(alpha: dark ? 0.94 : 0.97),
            up: arrow == _Arrow.up,
          ),
        ),
      ),
    );
    return Column(
      mainAxisSize: MainAxisSize.min,
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: arrow == _Arrow.up ? [tip, body] : [body, tip],
    );
  }
}

class _ArrowPainter extends CustomPainter {
  final Color color;
  final bool up;
  _ArrowPainter({required this.color, required this.up});

  @override
  void paint(Canvas canvas, Size size) {
    final p = Path();
    if (up) {
      p.moveTo(0, size.height);
      p.quadraticBezierTo(size.width / 2 - 2, -1, size.width / 2, 0);
      p.quadraticBezierTo(size.width / 2 + 2, -1, size.width, size.height);
    } else {
      p.moveTo(0, 0);
      p.quadraticBezierTo(
        size.width / 2 - 2,
        size.height + 1,
        size.width / 2,
        size.height,
      );
      p.quadraticBezierTo(size.width / 2 + 2, size.height + 1, size.width, 0);
    }
    p.close();
    canvas.drawPath(p, Paint()..color = color);
  }

  @override
  bool shouldRepaint(_ArrowPainter old) => old.color != color || old.up != up;
}

class _ChapterChip extends StatelessWidget {
  final TutorialStep step;
  final Color accent;
  final int index;
  final int total;

  const _ChapterChip({
    required this.step,
    required this.accent,
    required this.index,
    required this.total,
  });

  @override
  Widget build(BuildContext context) {
    final ac = context.ac;
    return Row(
      children: [
        Container(
          padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
          decoration: BoxDecoration(
            color: accent.withValues(alpha: 0.12),
            borderRadius: BorderRadius.circular(999),
          ),
          child: Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              Icon(step.chapter.icon, size: 13, color: accent),
              const SizedBox(width: 5),
              Text(
                step.chapter.label.toUpperCase(),
                style: TextStyle(
                  fontFamily: FontFamily.geoBold,
                  fontSize: 10,
                  letterSpacing: 0.9,
                  color: accent,
                ),
              ),
            ],
          ),
        ),
        const Spacer(),
        Text(
          '${index + 1} / $total',
          style: TextStyles.sourceRef(context).copyWith(color: ac.muted),
        ),
      ],
    );
  }
}

/// Barre d'avancement : remplissage animé, dégradé turquoise → ocre (les deux
/// rôles d'Amiin), point lumineux en tête.
class _ProgressBar extends StatelessWidget {
  final double value;
  final Color accent;
  const _ProgressBar({required this.value, required this.accent});

  @override
  Widget build(BuildContext context) {
    final ac = context.ac;
    return Semantics(
      label: 'Avancement du didacticiel',
      value: '${(value * 100).round()} %',
      child: TweenAnimationBuilder<double>(
        tween: Tween(end: value),
        duration: MediaQuery.of(context).disableAnimations
            ? Duration.zero
            : const Duration(milliseconds: 520),
        curve: Curves.easeOutCubic,
        builder: (context, v, _) => SizedBox(
          height: 6,
          child: LayoutBuilder(
            builder: (context, c) => Stack(
              children: [
                Container(
                  decoration: BoxDecoration(
                    color: ac.border.withValues(alpha: 0.6),
                    borderRadius: BorderRadius.circular(3),
                  ),
                ),
                Container(
                  width: math.max(6, c.maxWidth * v),
                  decoration: BoxDecoration(
                    gradient: LinearGradient(
                      colors: [
                        ac.secretariatAccent,
                        Color.lerp(ac.secretariatAccent, ac.infoAccent, v)!,
                      ],
                    ),
                    borderRadius: BorderRadius.circular(3),
                    boxShadow: [
                      BoxShadow(
                        color: accent.withValues(alpha: 0.35),
                        blurRadius: 6,
                      ),
                    ],
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class _NextButton extends StatefulWidget {
  final String label;
  final IconData icon;
  final Color accent;
  final VoidCallback onTap;

  const _NextButton({
    required this.label,
    required this.icon,
    required this.accent,
    required this.onTap,
  });

  @override
  State<_NextButton> createState() => _NextButtonState();
}

class _NextButtonState extends State<_NextButton> {
  bool _pressed = false;

  @override
  Widget build(BuildContext context) {
    final ac = context.ac;
    return Semantics(
      button: true,
      label: widget.label,
      child: GestureDetector(
        onTapDown: (_) => setState(() => _pressed = true),
        onTapCancel: () => setState(() => _pressed = false),
        onTapUp: (_) => setState(() => _pressed = false),
        onTap: widget.onTap,
        child: AnimatedScale(
          scale: _pressed ? 0.94 : 1,
          duration: const Duration(milliseconds: 120),
          child: Container(
            padding: const EdgeInsets.fromLTRB(18, 11, 14, 11),
            decoration: BoxDecoration(
              color: widget.accent,
              borderRadius: BorderRadius.circular(999),
              boxShadow: [
                BoxShadow(
                  color: widget.accent.withValues(alpha: 0.35),
                  blurRadius: 14,
                  offset: const Offset(0, 5),
                  spreadRadius: -3,
                ),
              ],
            ),
            child: Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                Text(
                  widget.label,
                  style: TextStyle(
                    fontFamily: FontFamily.geoBold,
                    fontSize: 14,
                    color: ac.onAccent,
                  ),
                ),
                const SizedBox(width: 6),
                Icon(widget.icon, size: 18, color: ac.onAccent),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
