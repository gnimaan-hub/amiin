// ─── API client ─────────────────────────────────────────────────────────────
// Configuration BASE_URL et interceptors.
//
// DEV local (remplacer par l'IP de la machine qui fait tourner l'API) :
//   flutter run --dart-define=AMIIN_API_URL=http://<ip-locale>:8000/v1
//
// PRODUCTION (Render) :
//   flutter build apk --dart-define=AMIIN_API_URL=https://amiin.onrender.com/v1
//
// La valeur par défaut pointe vers le backend Render (production).
// Passer --dart-define=AMIIN_API_URL=http://... pour développer en local.

import 'package:dio/dio.dart';
import 'auth_service.dart';

class ApiClient {
  static const String baseUrl = String.fromEnvironment(
    'AMIIN_API_URL',
    defaultValue: 'https://amiin.onrender.com/v1',
  );

  static final Dio _dio = Dio(BaseOptions(
    baseUrl: baseUrl,
    connectTimeout: const Duration(seconds: 10),
    receiveTimeout: const Duration(seconds: 90),
    headers: {
      'Content-Type': 'application/json',
      'Accept-Language': 'fr',
    },
  ));

  // Constructeur privé pour singleton
  ApiClient._internal();

  static final ApiClient _instance = ApiClient._internal();

  factory ApiClient() {
    return _instance;
  }

  Dio get dio => _dio;

  static void init() {
    _dio.interceptors.add(InterceptorsWrapper(
      onRequest: (options, handler) async {
        final token = await authService.getAccessToken();
        if (token != null) options.headers['Authorization'] = 'Bearer $token';
        return handler.next(options);
      },
      onError: (DioException error, handler) async {
        // Tentative de refresh sur 401 (token expiré) — une seule fois par
        // requête : si la requête rejouée reprend un 401, on n'enchaîne pas
        // refresh sur refresh.
        final opts = error.requestOptions;
        if (error.response?.statusCode == 401 && opts.extra['retried'] != true) {
          final newToken = await authService.refreshAccessToken();
          if (newToken != null) {
            try {
              opts.extra['retried'] = true;
              opts.headers['Authorization'] = 'Bearer $newToken';
              final resp = await _dio.fetch(opts);
              return handler.resolve(resp);
            } catch (_) {}
          }
        }
        // Normaliser les erreurs — data peut être Map, String ou null
        String message;
        final data = error.response?.data;
        if (data is Map && data['detail'] is String) {
          message = data['detail'] as String;
        } else if (data is Map && data['message'] is String) {
          message = data['message'] as String;
        } else if (error.response != null) {
          message = 'Erreur serveur (${error.response?.statusCode})';
        } else {
          message = error.message ?? 'Une erreur est survenue.';
        }
        return handler.reject(DioException(
          requestOptions: error.requestOptions,
          type: error.type,
          error: message,
        ));
      },
    ));
  }
}

// Instance globale facile à importer
final api = ApiClient().dio;
