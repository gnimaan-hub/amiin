// ─── Pont vers le widget d'écran d'accueil Android ──────────────────────────
//
// Centralise tout ce qui alimente le widget natif « Aujourd'hui » :
//   • pushBrief    — météo, horaires de prière (les 5, le natif calcule la
//                    prochaine), taux de change
//   • pushEvents   — rendez-vous des 7 prochains jours (le natif filtre par
//                    l'heure courante : RDV du jour, sinon prochain)
//   • pushDemarches— démarches en cours (titre + progression)
//   • pushTheme    — thème de l'app (Sel d'Assal / Encre de Nuit / Lacté),
//                    pour que le widget suive la refonte « vitrine »
//
// Deux canaux de mise à jour :
//   1. L'app ouverte : chaque changement (brief rafraîchi, agenda modifié,
//      étape de démarche cochée) pousse immédiatement.
//   2. L'app fermée : une tâche WorkManager horaire re-télécharge le brief
//      (le token est rafraîchi par l'intercepteur habituel) et met le widget
//      à jour. Les RDV/démarches n'ont pas besoin de ce canal : ils ne
//      changent que par une action dans l'app.
//
// Gère aussi les taps du widget : la barre « Poser une question » et le
// micro ouvrent l'app directement sur le chat (écoute vocale déjà lancée
// pour le micro).

import 'dart:async';
import 'dart:convert';
import 'dart:io' show Platform;

import 'package:flutter/foundation.dart';
import 'package:flutter/widgets.dart';
import 'package:home_widget/home_widget.dart';
import 'package:workmanager/workmanager.dart';

import '../navigation/app_router.dart';
import 'agenda_service.dart';
import 'api_client.dart';
import 'auth_service.dart';
import 'chat_controller.dart';
import 'home_brief_service.dart';
import 'settings_service.dart';
import '../theme/themes.dart';

/// Doit correspondre au nom de classe Kotlin et au <receiver> du manifest.
const kWidgetAndroidName = 'AmiinBriefWidgetProvider';

const _kBackgroundTask = 'amiin_widget_refresh';

// ── Tâche de fond WorkManager ─────────────────────────────────────────────────
// Tourne dans un isolate séparé, app fermée. On ne touche PAS à Hive ici
// (accès multi-isolate dangereux) : on télécharge le brief et on écrit
// directement dans le stockage du widget, rien d'autre.

@pragma('vm:entry-point')
void widgetBackgroundDispatcher() {
  Workmanager().executeTask((task, inputData) async {
    try {
      AuthService.markBackgroundIsolate();
      ApiClient.init(); // intercepteur auth : token + refresh automatique
      final resp = await api.get('/home/brief');
      final brief = HomeBrief.fromJson(resp.data as Map?);
      if (brief != null && !brief.isEmpty) {
        await WidgetBridge.writeBriefData(brief);
        await HomeWidget.updateWidget(androidName: kWidgetAndroidName);
      }
      return true;
    } catch (e) {
      debugPrint('Rafraîchissement widget en fond échoué : $e');
      return true; // pas de retry agressif — la prochaine heure réessaiera
    }
  });
}

class WidgetBridge {
  WidgetBridge._();

  static bool get _supported => !kIsWeb && Platform.isAndroid;

  /// À appeler une fois dans main() : enregistre la tâche de fond,
  /// branche l'agenda, pousse l'état initial et écoute les taps du widget.
  static Future<void> init() async {
    if (!_supported) return;
    try {
      await Workmanager().initialize(widgetBackgroundDispatcher);
      await Workmanager().registerPeriodicTask(
        _kBackgroundTask,
        _kBackgroundTask,
        frequency: const Duration(hours: 1),
        existingWorkPolicy: ExistingPeriodicWorkPolicy.keep,
        constraints: Constraints(networkType: NetworkType.connected),
      );

      // Agenda : re-pousse les RDV à chaque modification (création par l'IA
      // ou manuelle, suppression…), puis une fois au démarrage.
      agendaService.listenable.addListener(() => unawaited(pushEvents()));
      unawaited(pushEvents());

      // Thème : le widget adopte celui de l'app, dès qu'il change.
      settingsService.addListener(() => unawaited(pushTheme()));
      unawaited(pushTheme());

      _wireWidgetTaps();
    } catch (e) {
      debugPrint('Init widget bridge échouée : $e');
    }
  }

  // ── Thème ───────────────────────────────────────────────────────────────────

  static String? _lastTheme;

  /// Pousse l'id du thème courant (normalisé : les anciens « ocean » et
  /// « foret » deviennent « terre » et « nuit »). Ne redessine le widget que
  /// si le thème a réellement changé — settingsService notifie pour tout
  /// réglage, pas seulement le thème.
  static Future<void> pushTheme() async {
    if (!_supported) return;
    final id = AmiinThemeVariantExt.fromId(settingsService.themeVariant).id;
    if (id == _lastTheme) return;
    _lastTheme = id;
    try {
      await HomeWidget.saveWidgetData<String>('widget_theme', id);
      await HomeWidget.updateWidget(androidName: kWidgetAndroidName);
    } catch (e) {
      debugPrint('Thème du widget non transmis : $e');
    }
  }

  // ── Taps sur le widget ──────────────────────────────────────────────────────

  static void _wireWidgetTaps() {
    // App déjà ouverte en arrière-plan → flux
    HomeWidget.widgetClicked.listen((uri) => _handleWidgetUri(uri, coldStart: false));
    // App lancée à froid par le tap → URI initiale. À ce stade authService.init()
    // tourne encore en parallèle (voir bootstrap.dart) : naviguer tout de suite
    // ferait passer isLoggedIn pour false et renverrait vers /login alors que
    // l'utilisateur est bien connecté. On mémorise juste la route voulue, le
    // splash s'en charge une fois l'auth prête (voir consumePendingRoute).
    HomeWidget.initiallyLaunchedFromHomeWidget()
        .then((uri) => _handleWidgetUri(uri, coldStart: true));
  }

  static Uri? _lastUri;
  static DateTime _lastUriAt = DateTime.fromMillisecondsSinceEpoch(0);

  /// Route demandée par un tap widget survenu avant que le splash ait fini
  /// d'initialiser l'auth. Consommée une seule fois par [consumePendingRoute].
  static String? pendingRoute;
  static bool _pendingVoice = false;

  static ({String route, bool voice})? consumePendingRoute() {
    final route = pendingRoute;
    if (route == null) return null;
    final voice = _pendingVoice;
    pendingRoute = null;
    _pendingVoice = false;
    return (route: route, voice: voice);
  }

  static void _handleWidgetUri(Uri? uri, {required bool coldStart}) {
    if (uri == null) return;
    // Au lancement à froid, la même URI arrive deux fois (valeur initiale +
    // flux). Sans dédup : double navigation et double toggle du micro
    // (qui démarrerait puis s'arrêterait aussitôt).
    final now = DateTime.now();
    if (uri.toString() == _lastUri.toString() &&
        now.difference(_lastUriAt) < const Duration(seconds: 2)) {
      return;
    }
    _lastUri = uri;
    _lastUriAt = now;

    final target = uri.host.isNotEmpty ? uri.host : uri.path.replaceAll('/', '');
    const routes = {
      'chat': '/chat',
      'agenda': '/agenda',
      'demarches': '/demarches',
    };
    final route = routes[target];
    if (route == null) return; // amiin://home → comportement par défaut

    final voice = target == 'chat' && uri.queryParameters['voice'] == '1';

    if (coldStart) {
      debugPrint('[WIDGET] tap à froid → route différée : $route (voice=$voice)');
      pendingRoute = route;
      _pendingVoice = voice;
      return;
    }
    debugPrint('[WIDGET] tap à chaud → navigation immédiate : $route (voice=$voice)');

    // App déjà chaude (authService déjà initialisé) : on peut naviguer
    // directement, il suffit d'attendre le prochain frame.
    WidgetsBinding.instance.addPostFrameCallback((_) {
      appRouter.go(route);
      if (voice) {
        // Laisse le temps au ChatScreen de monter et d'attacher son listener.
        Future.delayed(const Duration(milliseconds: 400), () {
          chatListenRequest.value++;
        });
      }
    });
  }

  // ── Brief (météo / prières / taux) ──────────────────────────────────────────

  /// Emoji correspondant au code d'icône OpenWeatherMap (01d, 10n, …).
  static String _weatherEmoji(String icon) {
    if (icon.startsWith('01')) return '☀️';
    if (icon.startsWith('02')) return '🌤️';
    if (icon.startsWith('03') || icon.startsWith('04')) return '☁️';
    if (icon.startsWith('09') || icon.startsWith('10')) return '🌧️';
    if (icon.startsWith('11')) return '⛈️';
    if (icon.startsWith('13')) return '❄️';
    if (icon.startsWith('50')) return '🌫️';
    return '🌡️';
  }

  /// Écrit les données du brief dans le stockage du widget. Utilisé par
  /// l'app (via pushBrief) et par la tâche de fond.
  static Future<void> writeBriefData(HomeBrief b) async {
    final weather = b.weather;
    await HomeWidget.saveWidgetData<String>(
        'widget_weather_value',
        weather != null ? '${_weatherEmoji(weather.icon)} ${weather.temp}°' : '—');
    await HomeWidget.saveWidgetData<String>(
        'widget_weather_label', weather?.desc ?? 'Météo');

    // Les 5 horaires : le provider Kotlin calcule la prochaine à chaque
    // rafraîchissement d'affichage (elle reste donc juste toute la journée).
    await HomeWidget.saveWidgetData<String>(
        'widget_prayers_json',
        b.prayers != null ? jsonEncode(b.prayers!.toJson()) : '');

    final fx = b.fx;
    if (fx != null) {
      final eur = fx.eurFdj;
      final parts = <String>[
        if (eur != null) '1 € = ${eur.round()} FDJ',
        '1 \$ = ${fx.usdFdj.round()} FDJ',
      ];
      await HomeWidget.saveWidgetData<String>(
          'widget_fx_line', '💱  ${parts.join('  ·  ')}');
    } else {
      await HomeWidget.saveWidgetData<String>(
          'widget_fx_line', '💱  Taux du jour indisponible');
    }
  }

  /// Pousse le brief et rafraîchit le widget. Best-effort, jamais bloquant.
  static Future<void> pushBrief(HomeBrief b) async {
    if (!_supported) return;
    try {
      await writeBriefData(b);
      await HomeWidget.updateWidget(androidName: kWidgetAndroidName);
    } catch (e) {
      debugPrint('Widget non mis à jour (brief) : $e');
    }
  }

  // ── Rendez-vous ─────────────────────────────────────────────────────────────

  /// Pousse les RDV des 7 prochains jours. Le natif choisit quoi afficher
  /// (RDV du jour à venir, sinon prochain de la semaine) selon l'heure.
  static Future<void> pushEvents() async {
    if (!_supported) return;
    try {
      final now = DateTime.now();
      final events = await agendaService.getEvents(
        now.subtract(const Duration(hours: 1)).toIso8601String(),
        now.add(const Duration(days: 7)).toIso8601String(),
      );
      final payload = events
          .map((e) => {'title': e.title, 'start': e.startDate})
          .toList();
      await HomeWidget.saveWidgetData<String>(
          'widget_events_json', jsonEncode(payload));
      await HomeWidget.updateWidget(androidName: kWidgetAndroidName);
    } catch (e) {
      debugPrint('Widget non mis à jour (agenda) : $e');
    }
  }

  // ── Démarches ───────────────────────────────────────────────────────────────

  /// Pousse les démarches en cours (appelé par demarches_service après
  /// chaque mutation). Reçoit des maps simples pour éviter tout couplage.
  static Future<void> pushDemarches(
      List<Map<String, dynamic>> enCours) async {
    if (!_supported) return;
    try {
      await HomeWidget.saveWidgetData<String>(
          'widget_demarches_json', jsonEncode(enCours));
      await HomeWidget.updateWidget(androidName: kWidgetAndroidName);
    } catch (e) {
      debugPrint('Widget non mis à jour (démarches) : $e');
    }
  }
}
