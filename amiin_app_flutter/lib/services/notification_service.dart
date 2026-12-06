// ─── NotificationService ─────────────────────────────────────────────────────
// Notifications locales, programmées sur le téléphone (aucun serveur) :
//   • canal « Rappels »   : rendez-vous, relances et rappels d'étapes de
//                           démarches (importance haute) ;
//   • canal « Quotidien » : résumé du matin et conseil du jour (importance
//                           normale, sans son insistant).
// Chaque notification porte une route : la toucher ouvre l'écran concerné.
// L'autorisation n'est plus demandée au démarrage : l'app l'explique d'abord
// (voir notification_prompt.dart), puis appelle requestPermission().

import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';
import 'package:flutter_local_notifications/flutter_local_notifications.dart';
import 'package:timezone/timezone.dart' as tz;
import 'package:timezone/data/latest.dart' as tz;

enum NotificationChannel { reminders, daily }

class NotificationService {
  static final NotificationService _instance = NotificationService._internal();
  factory NotificationService() => _instance;
  NotificationService._internal();

  final FlutterLocalNotificationsPlugin _plugin = FlutterLocalNotificationsPlugin();
  bool _initialized = false;

  static const _remindersChannel = AndroidNotificationChannel(
    'amiin_reminders',
    'Rappels',
    description: 'Rendez-vous et étapes de vos démarches',
    importance: Importance.high,
  );
  static const _dailyChannel = AndroidNotificationChannel(
    'amiin_daily',
    'Résumé du matin et conseil du jour',
    description: 'Votre journée chaque matin, un conseil pratique en fin d\'après-midi',
    importance: Importance.defaultImportance,
  );

  /// Écran à ouvrir quand l'utilisateur touche une notification. Branché par
  /// l'app (voir app.dart) ; tant qu'il ne l'est pas, ou tant que personne
  /// n'est connecté, la route attend dans [takePendingRoute].
  bool Function(String route)? onOpenRoute;
  String? _pendingRoute;

  /// Route d'une notification touchée alors que l'app ne pouvait pas encore
  /// l'ouvrir (lancement à froid) — lue une fois par l'accueil.
  String? takePendingRoute() {
    final r = _pendingRoute;
    _pendingRoute = null;
    return r;
  }

  static const _system = MethodChannel('dj.amiin.app/notifications');

  /// Hash FNV-1a 32 bits : déterministe d'une exécution à l'autre,
  /// contrairement à String.hashCode (non garanti stable entre runs).
  /// Indispensable pour pouvoir annuler une notification après redémarrage.
  static int _stableId(String id) {
    var hash = 0x811C9DC5;
    for (final unit in id.codeUnits) {
      hash ^= unit;
      hash = (hash * 0x01000193) & 0x7FFFFFFF;
    }
    return hash;
  }

  AndroidFlutterLocalNotificationsPlugin? get _android => _plugin
      .resolvePlatformSpecificImplementation<AndroidFlutterLocalNotificationsPlugin>();

  Future<void> init() async {
    if (_initialized) return;
    // Pas de notifications locales dans le navigateur : le service reste
    // inactif (scheduleReminder et cancel ne font alors rien).
    if (kIsWeb) return;
    tz.initializeTimeZones();

    const android = AndroidInitializationSettings('@mipmap/launcher_icon');
    // iOS : pas de demande au démarrage, voir requestPermission().
    const ios = DarwinInitializationSettings(
      requestAlertPermission: false,
      requestBadgePermission: false,
      requestSoundPermission: false,
    );
    await _plugin.initialize(
      const InitializationSettings(android: android, iOS: ios),
      onDidReceiveNotificationResponse: (r) => _open(r.payload),
    );
    await _android?.createNotificationChannel(_remindersChannel);
    await _android?.createNotificationChannel(_dailyChannel);

    // App lancée en touchant une notification.
    try {
      final launch = await _plugin.getNotificationAppLaunchDetails();
      if (launch?.didNotificationLaunchApp ?? false) {
        // Ouvre l'écran tout de suite si l'app est déjà prête, sinon la
        // route attend l'accueil.
        _open(launch!.notificationResponse?.payload);
      }
    } catch (e) {
      debugPrint('Lancement par notification illisible : $e');
    }

    _initialized = true;
  }

  void _open(String? route) {
    if (route == null || route.isEmpty) return;
    final handled = onOpenRoute?.call(route) ?? false;
    if (!handled) _pendingRoute = route;
  }

  // ── Autorisation ──────────────────────────────────────────────────────────

  /// Les notifications sont-elles autorisées par le système ? (null : on ne
  /// sait pas, ex. navigateur.)
  Future<bool?> areEnabled() async {
    if (kIsWeb) return null;
    try {
      if (defaultTargetPlatform == TargetPlatform.android) {
        return await _android?.areNotificationsEnabled();
      }
      final ios = _plugin.resolvePlatformSpecificImplementation<
          IOSFlutterLocalNotificationsPlugin>();
      final perms = await ios?.checkPermissions();
      return perms?.isEnabled;
    } catch (e) {
      debugPrint('État des notifications indisponible : $e');
      return null;
    }
  }

  /// Affiche la demande du système (Android 13+, iOS). Renvoie l'état final.
  /// Après deux refus, Android ne montre plus la demande : il faut alors
  /// passer par [openSystemSettings].
  Future<bool> requestPermission() async {
    if (kIsWeb) return false;
    try {
      if (defaultTargetPlatform == TargetPlatform.android) {
        return await _android?.requestNotificationsPermission() ?? false;
      }
      final ios = _plugin.resolvePlatformSpecificImplementation<
          IOSFlutterLocalNotificationsPlugin>();
      return await ios?.requestPermissions(alert: true, badge: true, sound: true) ??
          false;
    } catch (e) {
      debugPrint('Demande d\'autorisation impossible : $e');
      return false;
    }
  }

  /// Ouvre la page des notifications d'Amiin dans les réglages du téléphone.
  Future<void> openSystemSettings() async {
    try {
      await _system.invokeMethod('openSettings');
    } catch (e) {
      debugPrint('Réglages système inaccessibles : $e');
    }
  }

  // ── Programmation ─────────────────────────────────────────────────────────

  /// Alarme exacte si le système l'autorise, sinon inexacte (Android 14+ :
  /// SCHEDULE_EXACT_ALARM est refusée par défaut ; demander une alarme exacte
  /// sans l'autorisation lèverait une exception et le rappel serait perdu).
  /// En mode inexact, Android peut décaler le rappel de quelques minutes.
  Future<AndroidScheduleMode> _scheduleMode() async {
    try {
      final canExact = await _android?.canScheduleExactNotifications();
      if (canExact == false) return AndroidScheduleMode.inexactAllowWhileIdle;
    } catch (e) {
      debugPrint('canScheduleExactNotifications indisponible : $e');
    }
    return AndroidScheduleMode.exactAllowWhileIdle;
  }

  /// Programme une notification. [id] identifie la notification (une même
  /// clé remplace la précédente) ; [route] est l'écran ouvert au toucher.
  Future<void> scheduleReminder({
    required String id,
    required String title,
    required String body,
    required DateTime scheduledAt,
    String? route,
    NotificationChannel channel = NotificationChannel.reminders,
  }) async {
    if (!_initialized) return;
    if (scheduledAt.isBefore(DateTime.now())) return;

    final notifId = _stableId(id);
    final tzScheduled = tz.TZDateTime.from(scheduledAt, tz.local);
    final ch = channel == NotificationChannel.daily ? _dailyChannel : _remindersChannel;
    final high = channel == NotificationChannel.reminders;

    final details = NotificationDetails(
      android: AndroidNotificationDetails(
        ch.id,
        ch.name,
        channelDescription: ch.description,
        importance: ch.importance,
        priority: high ? Priority.high : Priority.defaultPriority,
        icon: '@mipmap/launcher_icon',
        // Texte long (résumé du matin) : affiché en entier une fois déplié.
        styleInformation: BigTextStyleInformation(body),
      ),
      iOS: const DarwinNotificationDetails(
        presentAlert: true,
        presentBadge: true,
        presentSound: true,
      ),
    );

    try {
      await _plugin.zonedSchedule(
        notifId,
        title,
        body,
        tzScheduled,
        details,
        payload: route,
        androidScheduleMode: await _scheduleMode(),
        uiLocalNotificationDateInterpretation:
            UILocalNotificationDateInterpretation.absoluteTime,
      );
    } catch (e) {
      debugPrint('Notification schedule error: $e');
    }
  }

  Future<void> cancelReminder(String id) async {
    if (!_initialized) return;
    try {
      await _plugin.cancel(_stableId(id));
    } catch (e) {
      // Ne doit jamais empêcher la suppression réelle de l'événement
      // (agenda_service.deleteEvent appelle ceci avant Box.delete).
      debugPrint('Notification cancel error: $e');
    }
  }

  Future<void> cancelAll() async {
    if (!_initialized) return;
    await _plugin.cancelAll();
  }
}

final notificationService = NotificationService();
