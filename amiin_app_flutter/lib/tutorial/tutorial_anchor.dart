// ─── Didacticiel ── Points d'ancrage ─────────────────────────────────────────
// Un TutorialAnchor enveloppe un élément de l'interface que le didacticiel
// peut mettre en lumière (bouton, champ, section). Il s'enregistre sous un
// identifiant ; la superposition du didacticiel lit sa position à l'écran.
// Hors didacticiel, il ne fait rien : simple enveloppe transparente.

import 'package:flutter/widgets.dart';

class TutorialAnchor extends StatefulWidget {
  /// Identifiant stable (ex. 'chat.mic'), référencé par les étapes.
  final String id;
  final Widget child;

  const TutorialAnchor({super.key, required this.id, required this.child});

  /// Rectangle de l'élément [id] en coordonnées écran, ou null s'il n'est pas
  /// affiché (écran non monté, pas encore mis en page, hors de l'arbre).
  static Rect? rectOf(String id) {
    final state = _registry[id];
    if (state == null || !state.mounted) return null;
    final box = state.context.findRenderObject();
    if (box is! RenderBox || !box.attached || !box.hasSize) return null;
    final origin = box.localToGlobal(Offset.zero);
    return origin & box.size;
  }

  /// Fait défiler l'écran pour rendre l'élément [id] visible (s'il est dans
  /// une liste défilante, ex. une section des réglages).
  static Future<void> reveal(String id) async {
    final state = _registry[id];
    if (state == null || !state.mounted) return;
    if (Scrollable.maybeOf(state.context) == null) return;
    await Scrollable.ensureVisible(
      state.context,
      alignment: 0.25,
      duration: const Duration(milliseconds: 420),
      curve: Curves.easeOutCubic,
    );
  }

  static final Map<String, _TutorialAnchorState> _registry = {};

  @override
  State<TutorialAnchor> createState() => _TutorialAnchorState();
}

class _TutorialAnchorState extends State<TutorialAnchor> {
  @override
  void initState() {
    super.initState();
    // Le dernier monté l'emporte : c'est l'écran le plus récent.
    TutorialAnchor._registry[widget.id] = this;
  }

  @override
  void didUpdateWidget(TutorialAnchor old) {
    super.didUpdateWidget(old);
    if (old.id != widget.id) {
      if (identical(TutorialAnchor._registry[old.id], this)) {
        TutorialAnchor._registry.remove(old.id);
      }
      TutorialAnchor._registry[widget.id] = this;
    }
  }

  @override
  void dispose() {
    if (identical(TutorialAnchor._registry[widget.id], this)) {
      TutorialAnchor._registry.remove(widget.id);
    }
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => widget.child;
}
