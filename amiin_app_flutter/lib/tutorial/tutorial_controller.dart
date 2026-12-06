// ─── Didacticiel ── Contrôleur ───────────────────────────────────────────────
// État du parcours guidé : étape courante, navigation entre les écrans,
// démarrage automatique à la première connexion d'un nouveau compte et
// relance depuis Paramètres › Support.

import 'package:flutter/foundation.dart';
import 'package:go_router/go_router.dart';

import '../navigation/app_router.dart';
import '../services/settings_service.dart';
import 'tutorial_anchor.dart';
import 'tutorial_steps.dart';

class TutorialController extends ChangeNotifier {
  TutorialController({List<TutorialStep>? steps})
    : steps = steps ?? tutorialSteps;

  final List<TutorialStep> steps;

  /// Routeur piloté par le didacticiel (celui de l'application par défaut ;
  /// l'aperçu de développement fournit le sien).
  GoRouter? router;
  GoRouter get _router => router ?? appRouter;

  bool _active = false;
  int _index = 0;
  bool _settling = false;
  int _token = 0; // invalide les transitions d'une étape déjà quittée

  bool get active => _active;
  int get index => _index;
  TutorialStep get step => steps[_index];
  bool get isFirst => _index == 0;
  bool get isLast => _index == steps.length - 1;

  /// Vrai pendant le changement d'écran : la bulle s'efface le temps que la
  /// nouvelle page s'installe, puis réapparaît sur l'élément visé.
  bool get settling => _settling;

  /// Avancement de 0 à 1 (l'étape courante comprise).
  double get progress => (_index + 1) / steps.length;

  /// Propose le didacticiel au compte connecté s'il ne l'a encore jamais vu :
  /// compte neuf, ou compte créé avant l'arrivée du didacticiel. Une seule
  /// fois par compte. Appelé par l'accueil une fois affiché.
  void maybeStartForAccount() {
    if (_active ||
        !settingsService.hasAccount ||
        settingsService.tutorialDone) {
      return;
    }
    start();
  }

  /// Démarre (ou redémarre) le parcours depuis la première étape.
  void start() {
    _active = true;
    _index = 0;
    notifyListeners();
    _enter();
  }

  void next() {
    if (!_active || _settling) return;
    if (isLast) {
      finish();
      return;
    }
    _index++;
    notifyListeners();
    _enter();
  }

  /// « Passer » : quitte le didacticiel, qui ne se relancera plus seul.
  void skip() => finish();

  void finish() {
    if (!_active) return;
    _token++;
    _active = false;
    _settling = false;
    settingsService.tutorialDone = true;
    notifyListeners();
    final loc = _currentLocation();
    if (loc.isNotEmpty && loc != '/home') _router.go('/home');
  }

  Future<void> _enter() async {
    final token = ++_token;
    final s = step;
    String? route = s.route;
    if (s.resolveRoute != null) {
      route = await s.resolveRoute!() ?? route;
      if (token != _token) return;
    }

    final navigate = route != null && route != _currentLocation();
    _settling = true;
    notifyListeners();

    if (navigate) _router.go(route);
    // Laisse la page s'installer (transition 260 ms) avant de viser l'élément.
    await Future<void>.delayed(Duration(milliseconds: navigate ? 420 : 140));
    if (token != _token) return;

    final anchor = s.anchor;
    if (anchor != null) {
      await TutorialAnchor.reveal(anchor);
      if (token != _token) return;
    }
    _settling = false;
    notifyListeners();
  }

  String _currentLocation() {
    try {
      return _router.routerDelegate.currentConfiguration.uri.path;
    } catch (_) {
      return '';
    }
  }
}

/// Singleton global, comme settingsService et authService.
final tutorial = TutorialController();
