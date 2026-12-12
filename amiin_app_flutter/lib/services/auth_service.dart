// ─── AuthService — JWT + refresh token via flutter_secure_storage ────────────

import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:dio/dio.dart';

import 'integrity_service.dart';
import 'user_scope.dart';

// Base URL partagée sans importer api_client (évite la dépendance circulaire)
const _kBaseUrl = String.fromEnvironment(
  'AMIIN_API_URL',
  defaultValue: 'https://amiin.onrender.com/v1',
);

const _kAccessToken  = 'access_token';
const _kRefreshToken = 'refresh_token';
const _kUserId       = 'user_id';
const _kEmail        = 'user_email';
const _kPhone        = 'user_phone';
const _kDisplayName  = 'user_display_name';
const _kEmailVerified = 'user_email_verified';
const _kPhoneVerified = 'user_phone_verified';
const _kRole          = 'user_role';

// ── Modèle utilisateur ────────────────────────────────────────────────────────

class AuthUser {
  final String id;
  /// E-mail du compte, ou null pour un compte créé par numéro de téléphone.
  final String? email;
  /// Numéro de téléphone (E.164), ou null pour un compte créé par e-mail.
  final String? phone;
  final String displayName;
  /// Adresse vérifiée (ou vérification non exigée par le serveur). Tant que
  /// c'est faux, le routeur envoie sur /verify-email.
  final bool emailVerified;
  /// Numéro vérifié (vrai dès la création pour un compte téléphone).
  final bool phoneVerified;
  /// 'user' | 'admin' (admin : aucune limite d'usage côté serveur).
  final String role;
  const AuthUser({
    required this.id,
    this.email,
    this.phone,
    required this.displayName,
    this.emailVerified = true,
    this.phoneVerified = false,
    this.role = 'user',
  });

  bool get isAdmin => role == 'admin';

  /// Identifiant affichable : numéro ou e-mail selon le canal du compte.
  String get identifier => phone ?? email ?? '';
}

/// Résultat de l'étape 1 de l'inscription (envoi du code).
class SignupStartResult {
  final String channel;      // 'phone' | 'email'
  final String identifier;   // identifiant canonique (E.164 ou e-mail minuscule)
  /// Code renvoyé par le serveur tant que la passerelle SMS n'est pas branchée
  /// (affordance de développement — null en production).
  final String? devCode;
  const SignupStartResult({
    required this.channel,
    required this.identifier,
    this.devCode,
  });
}

/// Session ouverte sur un appareil (Réglages › Sécurité).
class DeviceSession {
  final String id;
  final String device;
  final DateTime startedAt;
  final DateTime lastActiveAt;
  /// Session de cet appareil-ci.
  final bool current;
  const DeviceSession({
    required this.id,
    required this.device,
    required this.startedAt,
    required this.lastActiveAt,
    required this.current,
  });
}

// ── Service ───────────────────────────────────────────────────────────────────

class AuthService extends ChangeNotifier {
  AuthService._();
  static final AuthService _instance = AuthService._();
  factory AuthService() => _instance;

  static const _storage = FlutterSecureStorage(
    aOptions: AndroidOptions(encryptedSharedPreferences: true),
  );

  // Dio dédié aux appels auth — pas d'intercepteurs pour éviter les boucles
  static final _authDio = Dio(BaseOptions(
    baseUrl: _kBaseUrl,
    connectTimeout: const Duration(seconds: 10),
    receiveTimeout: const Duration(seconds: 30),
    // X-Amiin-Device : nom affiché dans Réglages › Sécurité › Appareils
    // connectés (ASCII uniquement : contrainte des en-têtes HTTP).
    headers: {'Content-Type': 'application/json', 'X-Amiin-Device': _deviceLabel()},
  ));

  static String _deviceLabel() {
    if (kIsWeb) return 'Navigateur web';
    switch (defaultTargetPlatform) {
      case TargetPlatform.android: return 'Android';
      case TargetPlatform.iOS:     return 'iPhone ou iPad';
      case TargetPlatform.macOS:   return 'Mac';
      case TargetPlatform.windows: return 'Windows';
      case TargetPlatform.linux:   return 'Linux';
      default:                     return 'Appareil';
    }
  }

  AuthUser? _user;
  bool _initialized = false;

  // Positionné à true uniquement dans l'isolate WorkManager (widget de fond).
  // Cet isolate ne doit jamais pouvoir effacer la session de l'app au premier
  // plan : un refresh échoué en tâche de fond doit juste abandonner ce cycle,
  // pas déconnecter l'utilisateur.
  static bool _isBackgroundIsolate = false;
  static void markBackgroundIsolate() => _isBackgroundIsolate = true;

  AuthUser? get currentUser  => _user;
  bool      get isLoggedIn   => _user != null;
  bool      get initialized  => _initialized;

  // ── Initialisation (appelée au démarrage depuis SplashScreen) ────────────

  Future<void> init() async {
    if (_initialized) {
      debugPrint('[AUTH] init() ignoré : déjà initialisé (isLoggedIn=$isLoggedIn)');
      return;
    }

    final accessToken  = await _storage.read(key: _kAccessToken);
    final refreshToken = await _storage.read(key: _kRefreshToken);
    debugPrint('[AUTH] init() : accessToken=${accessToken != null} refreshToken=${refreshToken != null}');

    // Seul refreshToken conditionne la session : accessToken peut être
    // absent (JWT à courte durée de vie non renouvelé depuis longtemps) sans
    // que la session soit invalide pour autant — _validateSession tentera un
    // refresh dans ce cas plutôt que de forcer un retour au login.
    if (refreshToken == null) {
      await _syncScope(atStartup: true);
      _initialized = true;
      debugPrint('[AUTH] init() : pas de refresh token → non connecté');
      notifyListeners();
      return;
    }

    // Offline-first : si un utilisateur est en cache, on le considère connecté
    // tout de suite et on valide la session en arrière-plan. Le backend
    // (Render free tier) peut mettre 30 s à se réveiller — hors de question
    // de bloquer le démarrage là-dessus.
    _user = await _cachedUser();
    if (_user != null) await _syncScope(atStartup: true);
    _initialized = true;
    debugPrint('[AUTH] init() : cachedUser=${_user != null} → isLoggedIn=$isLoggedIn');
    notifyListeners();

    if (_user != null) {
      unawaited(_validateSession(accessToken, refreshToken));
    } else {
      // Tokens présents mais pas de cache : il faut le réseau pour savoir
      await _validateSession(accessToken, refreshToken, atStartup: true);
    }
  }

  /// Vérifie la session auprès du backend. Sur 401 (ou pas d'accessToken du
  /// tout) → tentative de refresh (échec = déconnexion). Sur erreur réseau →
  /// on garde la session locale.
  Future<void> _validateSession(String? accessToken, String refreshToken,
      {bool atStartup = false}) async {
    if (accessToken == null) {
      await _tryRefresh(refreshToken);
      await _syncScope(atStartup: atStartup);
      notifyListeners();
      return;
    }
    try {
      final resp = await _authDio.get(
        '/auth/me',
        options: Options(headers: {'Authorization': 'Bearer $accessToken'}),
      );
      _user = _parseUser(resp.data as Map<String, dynamic>);
      await _cacheUser(_user!);
      debugPrint('[AUTH] _validateSession : OK (${_user!.email})');
    } on DioException catch (e) {
      debugPrint('[AUTH] _validateSession : DioException status=${e.response?.statusCode} type=${e.type}');
      if (e.response?.statusCode == 401) {
        await _tryRefresh(refreshToken);
      }
      // Pas de réseau / serveur endormi → on conserve l'état local
    } catch (e) {
      debugPrint('[AUTH] _validateSession : erreur inattendue $e');
      // Jamais de crash au démarrage pour une erreur de validation
    }
    await _syncScope(atStartup: atStartup);
    notifyListeners();
  }

  // Passe systématiquement par refreshAccessToken() (verrou partagé, voir
  // plus bas) au lieu de dupliquer l'appel /auth/refresh ici : c'était la
  // source d'une course avec l'intercepteur ApiClient — deux appels
  // simultanés pouvaient consommer le même refresh token à usage unique et
  // se faire mutuellement invalider, provoquant une déconnexion + purge des
  // données locales alors que la session était en fait valide.
  Future<void> _tryRefresh(String refreshToken) async {
    final newAccess = await refreshAccessToken();
    if (newAccess == null) {
      debugPrint('[AUTH] _tryRefresh : refresh échoué ou déjà géré par un autre appel');
      return;
    }
    try {
      final meResp = await _authDio.get(
        '/auth/me',
        options: Options(headers: {'Authorization': 'Bearer $newAccess'}),
      );
      _user = _parseUser(meResp.data as Map<String, dynamic>);
      await _cacheUser(_user!);
      debugPrint('[AUTH] _tryRefresh : OK, nouvelle session pour ${_user!.email}');
    } catch (e) {
      debugPrint('[AUTH] _tryRefresh : /auth/me après refresh a échoué : $e');
    }
  }

  // ── Actions publiques ─────────────────────────────────────────────────────

  Future<void> register({
    required String email,
    required String password,
    required String displayName,
  }) async {
    final resp = await _authDio.post('/auth/register', data: {
      'email': email,
      'password': password,
      'display_name': displayName,
    }, options: Options(headers: await IntegrityService.headers('register', email)));
    await _handleTokens(resp.data as Map<String, dynamic>);
  }

  Future<void> login({required String email, required String password}) async {
    final resp = await _authDio.post('/auth/login', data: {
      'email': email,
      'password': password,
    }, options: Options(headers: await IntegrityService.headers('login', email)));
    await _handleTokens(resp.data as Map<String, dynamic>);
  }

  /// Connexion par numéro de téléphone OU adresse e-mail (un seul champ).
  Future<void> loginWith({
    required String identifier,
    required String password,
  }) async {
    final resp = await _authDio.post('/auth/login', data: {
      'identifier': identifier,
      'password': password,
    }, options: Options(headers: await IntegrityService.headers('login', identifier)));
    await _handleTokens(resp.data as Map<String, dynamic>);
  }

  // ── Inscription en 4 temps (téléphone ou e-mail, code à 6 chiffres) ────────

  /// Étape 1 : envoie un code de vérification à l'identifiant (numéro/e-mail).
  Future<SignupStartResult> signupStart(String identifier) =>
      _signupSend('/auth/signup/start', identifier);

  /// Renvoie un nouveau code (serveur : 1/min, 5/h par identifiant).
  Future<SignupStartResult> signupResend(String identifier) =>
      _signupSend('/auth/signup/resend', identifier);

  Future<SignupStartResult> _signupSend(String path, String identifier) async {
    final resp = await _authDio.post(path, data: {'identifier': identifier});
    final d = resp.data as Map<String, dynamic>;
    return SignupStartResult(
      channel: d['channel'] as String,
      identifier: d['identifier'] as String,
      devCode: d['dev_code'] as String?,
    );
  }

  /// Étape 2 : vérifie le code et retourne un ticket d'inscription (jeton court).
  Future<String> signupVerify({
    required String identifier,
    required String code,
  }) async {
    final resp = await _authDio.post('/auth/signup/verify',
        data: {'identifier': identifier, 'code': code});
    return resp.data['ticket'] as String;
  }

  /// Étape 3 : crée le compte (déjà vérifié) à partir du ticket et du mot de
  /// passe, puis ouvre la session. `identifier` sert à l'attestation d'intégrité.
  Future<void> signupComplete({
    required String ticket,
    required String identifier,
    required String password,
    String displayName = '',
  }) async {
    final resp = await _authDio.post('/auth/signup/complete', data: {
      'ticket': ticket,
      'password': password,
      'display_name': displayName,
    }, options: Options(headers: await IntegrityService.headers('signup', identifier)));
    await _handleTokens(resp.data as Map<String, dynamic>);
  }

  Future<void> logout() async {
    final refreshToken = await _storage.read(key: _kRefreshToken);
    if (refreshToken != null) {
      try {
        await _authDio.post('/auth/logout', data: {'refresh_token': refreshToken});
      } catch (_) {}
    }
    _user = null;
    await _clearAll();
    await _syncScope();
    notifyListeners();
  }

  Future<Options> _authed() async {
    final token = await refreshAccessToken() ?? await getAccessToken();
    return Options(headers: {'Authorization': 'Bearer $token'});
  }

  Future<void> updateDisplayName(String displayName) async {
    final resp = await _authDio.patch('/auth/me',
        data: {'display_name': displayName}, options: await _authed());
    _user = _parseUser(resp.data as Map<String, dynamic>);
    await _cacheUser(_user!);
    notifyListeners();
  }

  /// Change le mot de passe ; le serveur coupe les autres sessions et renvoie
  /// de nouveaux tokens pour cet appareil.
  Future<void> changePassword({
    required String currentPassword,
    required String newPassword,
  }) async {
    final resp = await _authDio.post('/auth/change-password',
        data: {'current_password': currentPassword, 'new_password': newPassword},
        options: await _authed());
    await _storeTokens(
      accessToken: resp.data['access_token'] as String,
      refreshToken: resp.data['refresh_token'] as String,
    );
  }

  /// Ferme toutes les sessions du compte (tous appareils), puis celle-ci.
  Future<void> logoutAll() async {
    try {
      await _authDio.post('/auth/logout-all', options: await _authed());
    } catch (_) {}
    _user = null;
    await _clearAll();
    await _syncScope();
    notifyListeners();
  }

  /// Vérifie l'adresse e-mail avec le code à 6 chiffres reçu à l'inscription.
  /// Lève une DioException si le code est refusé (400).
  Future<void> verifyEmail(String code) async {
    final resp = await _authDio.post('/auth/verify-email',
        data: {'code': code}, options: await _authed());
    _user = _parseUser(resp.data as Map<String, dynamic>);
    await _cacheUser(_user!);
    notifyListeners();
  }

  /// Redemande un code de vérification (le serveur limite à 1/min, 5/h).
  Future<void> resendVerificationCode() async {
    await _authDio.post('/auth/verify-email/send', options: await _authed());
  }

  /// Appareils connectés au compte (une session par appareil).
  Future<List<DeviceSession>> listSessions() async {
    final resp = await _authDio.get('/auth/sessions', options: await _authed());
    return [
      for (final s in (resp.data as List).cast<Map<String, dynamic>>())
        DeviceSession(
          id: s['id'] as String,
          device: s['device'] as String,
          startedAt: DateTime.parse(s['started_at'] as String).toLocal(),
          lastActiveAt: DateTime.parse(s['last_active_at'] as String).toLocal(),
          current: s['current'] == true,
        ),
    ];
  }

  /// Déconnecte un autre appareil (effectif en une minute au plus).
  Future<void> revokeSession(String id) async {
    await _authDio.delete('/auth/sessions/$id', options: await _authed());
  }

  /// Demande l'envoi d'un code à 6 chiffres par e-mail (réponse identique que
  /// le compte existe ou non).
  Future<void> forgotPassword(String email) =>
      _authDio.post('/auth/forgot-password', data: {'email': email});

  Future<void> resetPassword({
    required String email,
    required String code,
    required String newPassword,
  }) =>
      _authDio.post('/auth/reset-password',
          data: {'email': email, 'code': code, 'new_password': newPassword});

  /// Supprime définitivement le compte côté serveur (mot de passe requis),
  /// puis efface la session et toutes les données locales de l'utilisateur.
  /// Lève une DioException si le serveur refuse (ex. mot de passe incorrect).
  Future<void> deleteAccount({required String password}) async {
    await _authDio.delete('/auth/me',
        data: {'password': password}, options: await _authed());
    await wipeLocalUserData();
    _user = null;
    await _clearAll();
    await _syncScope();
    notifyListeners();
  }

  // ── Appelé par l'intercepteur ApiClient pour gérer un 401 ────────────────

  // Verrou partagé par TOUS les appelants (intercepteur ApiClient sur 401,
  // et _validateSession au démarrage) : un refresh déjà en cours est
  // réutilisé au lieu d'en déclencher un second en parallèle, ce qui
  // évitait auparavant deux requêtes /auth/refresh simultanées avec le même
  // refresh token à usage unique (l'une des deux étant systématiquement
  // rejetée par le backend).
  Future<String?>? _refreshInFlight;

  Future<String?> refreshAccessToken() {
    return _refreshInFlight ??= _doRefresh().whenComplete(() {
      _refreshInFlight = null;
    });
  }

  Future<String?> _doRefresh() async {
    // La tâche de fond du widget tourne dans un isolate WorkManager séparé :
    // son AuthService/_refreshInFlight est une instance distincte, sans
    // aucun verrou partagé avec l'app au premier plan. Si elle tentait un
    // refresh en même temps que l'app, les deux consommeraient le même
    // refresh token à usage unique et l'une des deux corromprait la session
    // de l'autre (accessToken écrasé/supprimé alors que refreshToken
    // survit). Elle n'utilise donc que le token courant, best-effort ; en
    // cas de 401 elle abandonne simplement ce cycle et réessaiera dans
    // l'heure, une fois l'app au premier plan aura naturellement rafraîchi.
    if (_isBackgroundIsolate) return null;

    final refreshToken = await _storage.read(key: _kRefreshToken);
    if (refreshToken == null) return null;

    try {
      final resp = await _authDio.post(
        '/auth/refresh',
        data: {'refresh_token': refreshToken},
      );
      final newAccess  = resp.data['access_token']  as String;
      final newRefresh = resp.data['refresh_token'] as String;
      await _storeTokens(accessToken: newAccess, refreshToken: newRefresh);
      return newAccess;
    } catch (e) {
      // Le refresh tourne désormais à chaque démarrage (l'accessToken ne
      // survit pas toujours au redémarrage du process). Une erreur réseau
      // (hors ligne, backend endormi, timeout) ne prouve absolument pas que
      // le refresh token est invalide — seul un vrai rejet du serveur
      // (401/403) le prouve. Ne jamais déconnecter sur une simple absence
      // de réseau, sous peine de forcer un login à chaque ouverture hors
      // connexion (contraire au mode offline-first voulu par l'app).
      final isAuthRejection = e is DioException &&
          (e.response?.statusCode == 401 || e.response?.statusCode == 403);
      if (!isAuthRejection) {
        debugPrint('[AUTH] _doRefresh : échec réseau (pas d\'auth rejetée) → session conservée : $e');
        return null;
      }

      // Si un autre runtime a déjà tourné le refresh token entre-temps, la
      // session est en fait valide, il ne faut surtout pas l'effacer.
      final current = await _storage.read(key: _kRefreshToken);
      if (current == refreshToken) {
        _user = null;
        await _clearAll();
        await _syncScope();
        notifyListeners();
      }
      return null;
    }
  }

  Future<String?> getAccessToken() => _storage.read(key: _kAccessToken);

  // ── Helpers privés ────────────────────────────────────────────────────────

  Future<void> _handleTokens(Map<String, dynamic> data) async {
    final accessToken  = data['access_token']  as String;
    final refreshToken = data['refresh_token'] as String;
    await _storeTokens(accessToken: accessToken, refreshToken: refreshToken);

    final meResp = await _authDio.get(
      '/auth/me',
      options: Options(headers: {'Authorization': 'Bearer $accessToken'}),
    );
    _user = _parseUser(meResp.data as Map<String, dynamic>);
    await _cacheUser(_user!);
    await _syncScope();
    notifyListeners();
  }

  /// Bascule les données locales (conversations, notes, agenda, démarches,
  /// profil) sur celles du compte connecté — ou sur l'espace invité vide.
  /// Jamais dans l'isolate WorkManager, qui ne touche pas à Hive.
  Future<void> _syncScope({bool atStartup = false}) async {
    if (_isBackgroundIsolate) return;
    try {
      await userScope.activate(_user?.id, atStartup: atStartup);
    } catch (e) {
      debugPrint('[AUTH] bascule des données locales échouée : $e');
    }
  }

  Future<void> _storeTokens({
    required String accessToken,
    required String refreshToken,
  }) async {
    await _storage.write(key: _kAccessToken,  value: accessToken);
    await _storage.write(key: _kRefreshToken, value: refreshToken);
  }

  Future<void> _cacheUser(AuthUser u) async {
    await _storage.write(key: _kUserId,      value: u.id);
    await _storage.write(key: _kEmail,       value: u.email ?? '');
    await _storage.write(key: _kPhone,       value: u.phone ?? '');
    await _storage.write(key: _kDisplayName, value: u.displayName);
    await _storage.write(key: _kEmailVerified, value: u.emailVerified ? '1' : '0');
    await _storage.write(key: _kPhoneVerified, value: u.phoneVerified ? '1' : '0');
    await _storage.write(key: _kRole,          value: u.role);
  }

  Future<AuthUser?> _cachedUser() async {
    final id    = await _storage.read(key: _kUserId);
    final email = await _storage.read(key: _kEmail);
    final phone = await _storage.read(key: _kPhone);
    final name  = await _storage.read(key: _kDisplayName);
    final verified = await _storage.read(key: _kEmailVerified);
    final phoneVerified = await _storage.read(key: _kPhoneVerified);
    final role  = await _storage.read(key: _kRole);
    // Un compte a au moins un identifiant (e-mail ou téléphone).
    final emailVal = (email == null || email.isEmpty) ? null : email;
    final phoneVal = (phone == null || phone.isEmpty) ? null : phone;
    if (id == null || (emailVal == null && phoneVal == null)) return null;
    return AuthUser(
      id: id,
      email: emailVal,
      phone: phoneVal,
      displayName: name ?? emailVal?.split('@')[0] ?? phoneVal ?? 'Mon compte',
      // Absent (cache d'une version précédente) : considéré vérifié, la
      // validation de session en arrière-plan corrige aussitôt.
      emailVerified: verified != '0',
      phoneVerified: phoneVerified == '1',
      role: role ?? 'user',
    );
  }

  // Supprime uniquement les clés d'auth, jamais deleteAll() : ce storage est
  // partagé avec d'autres services (voir hive_utils.dart) et un deleteAll()
  // effacerait des données qui n'ont rien à voir avec la session.
  Future<void> _clearAll() => Future.wait([
    _storage.delete(key: _kAccessToken),
    _storage.delete(key: _kRefreshToken),
    _storage.delete(key: _kUserId),
    _storage.delete(key: _kEmail),
    _storage.delete(key: _kPhone),
    _storage.delete(key: _kDisplayName),
    _storage.delete(key: _kEmailVerified),
    _storage.delete(key: _kPhoneVerified),
    _storage.delete(key: _kRole),
  ]);

  AuthUser _parseUser(Map<String, dynamic> d) => AuthUser(
    id:            d['id']           as String,
    email:         d['email']        as String?,
    phone:         d['phone']        as String?,
    displayName:   d['display_name'] as String,
    // Champs absents sur un serveur plus ancien : comportement d'avant.
    emailVerified: d['email_verified'] as bool? ?? true,
    phoneVerified: d['phone_verified'] as bool? ?? false,
    role:          d['role']         as String? ?? 'user',
  );
}

// Singleton global
final authService = AuthService();

// Helper : message lisible depuis une DioException
String authErrorMessage(DioException e) {
  final data = e.response?.data;
  if (data is Map && data['detail'] is String) return data['detail'] as String;
  switch (e.response?.statusCode) {
    case 409: return 'Cet email est déjà utilisé.';
    case 401: return 'Email ou mot de passe incorrect.';
    case 422: return 'Données invalides. Vérifiez les champs.';
    default:  return 'Erreur de connexion. Vérifiez votre réseau.';
  }
}
