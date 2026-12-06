// ─── SettingsService ─────────────────────────────────────────────────────────
// Persistance de toutes les préférences utilisateur via une Hive box.
// Est un ChangeNotifier : les widgets qui en dépendent se reconstruisent
// automatiquement à chaque changement de préférence.

import 'package:flutter/material.dart';
import 'package:hive/hive.dart';
import '../theme/fonts.dart';
import 'hive_utils.dart';

class SettingsService extends ChangeNotifier {
  static const _boxName = 'settings';
  static const _accountBoxBase = 'settings_account';

  /// Préférences propres au COMPTE (profil, comportement d'Amiin, langue des
  /// réponses, devise…) : stockées dans une box par compte (voir
  /// user_scope.dart). Toutes les autres clés sont des préférences de
  /// l'appareil (thème, texte, voix, notifications…), communes aux comptes.
  static const accountKeys = {
    'tone', 'response_length', 'expertise_level', 'memory_enabled',
    'proactive_suggestions', 'favorite_topics',
    'default_voice_mode', 'ai_language', 'currency', 'show_sources',
    'profile_firstname', 'profile_lastname', 'profile_birth_year',
    'profile_profession', 'profile_phone', 'profile_employment',
    'profile_native_language',
    // Profil enrichi (05/12/2026)
    'profile_nickname', 'profile_city', 'profile_district',
    'profile_family', 'profile_children', 'profile_sector',
    'profile_languages', 'profile_reading_level', 'profile_address_style',
    'profile_about',
    // Didacticiel (proposé une fois par compte, nouveau ou ancien)
    'tutorial_done',
  };

  // Nullable : l'app démarre (et affiche le splash) AVANT l'ouverture des
  // boxes. Tant qu'elles ne sont pas ouvertes, les getters renvoient les
  // valeurs par défaut ; init()/openAccount() notifient ensuite.
  Box<dynamic>? _box;
  Box<dynamic>? _accountBox;

  Future<void> init() async {
    _box = await openBoxSafe<dynamic>(_boxName);
    notifyListeners();
  }

  /// Ouvre les préférences du compte [scopeKey] (appelé par UserScope).
  Future<void> openAccount(String scopeKey) async {
    final name = '${_accountBoxBase}_$scopeKey';
    if (_accountBox != null && _accountBox!.isOpen && _accountBox!.name == name) return;
    final old = _accountBox;
    _accountBox = null;
    if (old != null && old.isOpen) await old.close();
    _accountBox = await openBoxSafe<dynamic>(name);
    notifyListeners();
  }

  /// Migration : déplace les préférences de compte de l'ancienne box commune
  /// vers celle du compte [scopeKey] (ou les efface si null).
  Future<void> moveLegacyAccountSettings(String? scopeKey) async {
    final device = _box ?? await openBoxSafe<dynamic>(_boxName);
    final legacy = {
      for (final k in accountKeys)
        if (device.containsKey(k)) k: device.get(k),
    };
    if (legacy.isEmpty) return;
    if (scopeKey != null) {
      final target = await openBoxSafe<dynamic>('${_accountBoxBase}_$scopeKey');
      await target.putAll(legacy);
      if (!identical(target, _accountBox)) await target.close();
    }
    await device.deleteAll(legacy.keys);
  }

  /// Efface les préférences de l'appareil et celles du compte actif.
  Future<void> clearAll() async {
    await _box?.clear();
    await _accountBox?.clear();
    notifyListeners();
  }

  // ── Helpers internes ──────────────────────────────────────────────────────

  Box<dynamic>? _boxFor(String key) => accountKeys.contains(key) ? _accountBox : _box;

  T _get<T>(String key, T defaultValue) =>
      (_boxFor(key)?.get(key, defaultValue: defaultValue) as T?) ?? defaultValue;

  void _set<T>(String key, T value) {
    _boxFor(key)?.put(key, value);
    notifyListeners();
  }

  // ── Comportement Amiin ────────────────────────────────────────────────────

  /// 'formal' | 'neutral' | 'casual'
  String get tone => _get('tone', 'neutral');
  set tone(String v) => _set('tone', v);

  /// 'concise' | 'balanced' | 'detailed'
  String get responseLength => _get('response_length', 'balanced');
  set responseLength(String v) => _set('response_length', v);

  /// 'simplified' | 'standard' | 'expert'
  String get expertiseLevel => _get('expertise_level', 'standard');
  set expertiseLevel(String v) => _set('expertise_level', v);

  bool get memoryEnabled => _get('memory_enabled', true);
  set memoryEnabled(bool v) => _set('memory_enabled', v);

  double get ttsSpeed => ((_boxFor('tts_speed')?.get('tts_speed', defaultValue: 1.0) ?? 1.0) as num).toDouble();
  set ttsSpeed(double v) => _set('tts_speed', v);

  /// Active la synthèse vocale cloud (Edge TTS via backend) au lieu des voix système.
  bool get useCloudTts => _get('use_cloud_tts', false);
  set useCloudTts(bool v) => _set('use_cloud_tts', v);

  /// ID de la voix Edge TTS sélectionnée (ex: 'fr-FR-DeniseNeural').
  String get ttsVoice => _get('tts_voice', 'fr-FR-DeniseNeural');
  set ttsVoice(String v) => _set('tts_voice', v);

  /// Voix effectivement utilisée pour la synthèse : force une voix somali
  /// quand la langue de réponse est le somali (les voix fr/en ne prononcent
  /// pas correctement le somali), sauf si l'utilisateur a déjà choisi une
  /// voix so-*. Par défaut : Muuse (voix masculine). Même logique pour
  /// l'anglais (voix en-*, Jenny par défaut) et l'arabe (voix ar-*, Hamed
  /// par défaut) : bascule automatiquement dès que la langue de réponse
  /// correspond, sauf choix explicite d'une autre voix de la même langue.
  String get effectiveTtsVoice {
    final v = ttsVoice;
    if (aiLanguage == 'so' && !v.startsWith('so-')) return 'so-SO-MuuseNeural';
    if (aiLanguage == 'en' && !v.startsWith('en-')) return 'en-US-JennyNeural';
    if (aiLanguage == 'ar' && !v.startsWith('ar-')) return 'ar-SA-HamedNeural';
    return v;
  }

  bool get proactiveSuggestions => _get('proactive_suggestions', true);
  set proactiveSuggestions(bool v) => _set('proactive_suggestions', v);


  /// Thématiques prioritaires pour Amiin (liste libre)
  List<String> get favoriteTopics {
    final raw = _boxFor('favorite_topics')?.get('favorite_topics');
    if (raw == null) return [];
    if (raw is List) return raw.map((e) => e.toString()).toList();
    return [];
  }
  set favoriteTopics(List<String> v) {
    _boxFor('favorite_topics')?.put('favorite_topics', v);
    notifyListeners();
  }

  /// 'none' | 'tts' | 'voice'
  String get defaultVoiceMode => _get('default_voice_mode', 'none');
  set defaultVoiceMode(String v) => _set('default_voice_mode', v);

  // ── Didacticiel ───────────────────────────────────────────────────────────

  /// Vrai une fois le didacticiel terminé ou passé sur ce compte. Absent
  /// (false) pour un compte neuf comme pour un compte créé avant l'arrivée du
  /// didacticiel : il leur est proposé à la prochaine arrivée sur l'accueil.
  bool get tutorialDone => _get('tutorial_done', false);
  set tutorialDone(bool v) => _set('tutorial_done', v);

  /// Vrai quand les préférences d'un compte sont ouvertes (utilisateur
  /// connecté) : sans elles, « didacticiel vu » ne pourrait pas être retenu.
  bool get hasAccount => _accountBox?.isOpen ?? false;

  // ── Apparence ─────────────────────────────────────────────────────────────

  /// 'terre' | 'nuit' | 'lacte' (les anciens 'ocean' et 'foret' sont
  /// ramenés à 'terre' et 'nuit' par AmiinThemeVariantExt.fromId)
  String get themeVariant => _get('theme_variant', 'terre');
  set themeVariant(String v) => _set('theme_variant', v);

  double get textScale => ((_boxFor('text_scale')?.get('text_scale', defaultValue: 1.0) ?? 1.0) as num).toDouble();
  set textScale(double v) => _set('text_scale', v);

  /// Identifiant d'une police du catalogue (voir theme/fonts.dart) :
  /// 'dmsans' (défaut) | 'atkinson' | 'lexend' | 'andika' | 'opensans' | 'noto'.
  /// Un identifiant inconnu retombe sur la police par défaut.
  String get font => _get('font', AmiinFonts.defaultId);
  set font(String v) => _set('font', v);

  /// 'full' | 'reduced' | 'off'
  String get animations => _get('animations', 'full');
  set animations(String v) => _set('animations', v);

  // ── Langue & Région ───────────────────────────────────────────────────────

  /// Langue de l'interface : français uniquement pour l'instant.
  String get language => 'fr';
  set language(String v) => _set('language', v);

  /// Langue dans laquelle Amiin répond — 'fr' | 'en' | 'ar' | 'so'
  String get aiLanguage => _get('ai_language', 'fr');
  set aiLanguage(String v) => _set('ai_language', v);

  /// 'DJF' | 'EUR' | 'USD'
  String get currency => _get('currency', 'DJF');
  set currency(String v) => _set('currency', v);



  // ── Notifications ─────────────────────────────────────────────────────────

  bool get notifMaster => _get('notif_master', true);
  set notifMaster(bool v) => _set('notif_master', v);

  bool get notifAgenda => _get('notif_agenda', true);
  set notifAgenda(bool v) => _set('notif_agenda', v);

  bool get notifDemarches => _get('notif_demarches', true);
  set notifDemarches(bool v) => _set('notif_demarches', v);

  /// Résumé du matin (7 h) : rendez-vous du jour et démarches en cours.
  bool get notifMorningBrief => _get('notif_morning_brief', true);
  set notifMorningBrief(bool v) => _set('notif_morning_brief', v);

  /// Conseil du jour (17 h).
  bool get notifDailyTip => _get('notif_daily_tip', true);
  set notifDailyTip(bool v) => _set('notif_daily_tip', v);

  /// L'explication des notifications a-t-elle déjà été montrée sur cet
  /// appareil ? (une seule fois ; ensuite, Paramètres › Notifications.)
  bool get notifPermissionAsked => _get('notif_permission_asked', false);
  set notifPermissionAsked(bool v) => _set('notif_permission_asked', v);






  // ── Profil utilisateur ────────────────────────────────────────────────────

  String get profileFirstname => _get('profile_firstname', '');
  set profileFirstname(String v) => _set('profile_firstname', v);

  String get profileLastname => _get('profile_lastname', '');
  set profileLastname(String v) => _set('profile_lastname', v);

  int? get profileBirthYear {
    final v = _boxFor('profile_birth_year')?.get('profile_birth_year');
    return v == null ? null : (v as num).toInt();
  }
  set profileBirthYear(int? v) {
    _boxFor('profile_birth_year')?.put('profile_birth_year', v);
    notifyListeners();
  }

  String get profileProfession => _get('profile_profession', '');
  set profileProfession(String v) => _set('profile_profession', v);

  String get profilePhone => _get('profile_phone', '');
  set profilePhone(String v) => _set('profile_phone', v);

  /// 'employee' | 'freelance' | 'unemployed' | 'student'
  String get profileEmployment => _get('profile_employment', '');
  set profileEmployment(String v) => _set('profile_employment', v);

  String get profileNativeLanguage => _get('profile_native_language', '');
  set profileNativeLanguage(String v) => _set('profile_native_language', v);

  /// Comment Amiin doit appeler l'utilisateur (surnom, « Dr Ahmed »…).
  /// Vide : Amiin utilise le prénom.
  String get profileNickname => _get('profile_nickname', '');
  set profileNickname(String v) => _set('profile_nickname', v);

  /// Ville ou région de résidence (« Djibouti-ville », « Ali Sabieh »…).
  String get profileCity => _get('profile_city', '');
  set profileCity(String v) => _set('profile_city', v);

  /// Quartier — sert à proposer le guichet ou le service le plus proche.
  String get profileDistrict => _get('profile_district', '');
  set profileDistrict(String v) => _set('profile_district', v);

  /// 'single' | 'couple' | 'married' | 'divorced' | 'widowed'
  String get profileFamily => _get('profile_family', '');
  set profileFamily(String v) => _set('profile_family', v);

  /// Nombre d'enfants à charge ; null = non précisé.
  int? get profileChildren {
    final v = _boxFor('profile_children')?.get('profile_children');
    return v == null ? null : (v as num).toInt();
  }
  set profileChildren(int? v) {
    _boxFor('profile_children')?.put('profile_children', v);
    notifyListeners();
  }

  /// Secteur d'activité : 'public' | 'prive' | 'informel' | 'ong' |
  /// 'international' | 'etudiant' | 'retraite'
  String get profileSector => _get('profile_sector', '');
  set profileSector(String v) => _set('profile_sector', v);

  /// Langues que l'utilisateur parle (liste libre). Ne change pas la langue
  /// des réponses (réglage `aiLanguage`) : indique à Amiin dans quelle langue
  /// il peut citer un terme ou un nom d'organisme.
  List<String> get profileLanguages {
    final raw = _boxFor('profile_languages')?.get('profile_languages');
    if (raw is List) return raw.map((e) => e.toString()).toList();
    return [];
  }
  set profileLanguages(List<String> v) {
    _boxFor('profile_languages')?.put('profile_languages', v);
    notifyListeners();
  }

  /// Confort de lecture du français : 'standard' | 'easy'.
  /// 'easy' demande à Amiin des phrases courtes et des mots simples, sans
  /// pour autant réduire le niveau d'expertise du contenu.
  String get profileReadingLevel => _get('profile_reading_level', 'standard');
  set profileReadingLevel(String v) => _set('profile_reading_level', v);

  /// 'vous' (défaut) | 'tu'
  String get profileAddressStyle => _get('profile_address_style', 'vous');
  set profileAddressStyle(String v) => _set('profile_address_style', v);

  /// « Ce qu'Amiin doit savoir de moi » — texte libre de l'utilisateur.
  /// Borné à 400 caractères ici et côté serveur ; il est inséré dans le bloc
  /// de contexte explicitement marqué comme des données, jamais comme des
  /// instructions (voir _format_client_context dans amiin_api.py).
  String get profileAbout => _get('profile_about', '');
  set profileAbout(String v) => _set('profile_about', v);

  // ── Confidentialité ───────────────────────────────────────────────────────

  /// Afficher les sources dans les réponses d'Amiin
  bool get showSources => _get('show_sources', false);
  set showSources(bool v) => _set('show_sources', v);

  // ── Computed : affichage du nom ───────────────────────────────────────────

  String get displayName {
    final parts = [profileFirstname, profileLastname]
        .where((s) => s.isNotEmpty)
        .toList();
    return parts.isEmpty ? '' : parts.join(' ');
  }

  String get initials {
    final f = profileFirstname.isNotEmpty ? profileFirstname[0].toUpperCase() : '';
    final l = profileLastname.isNotEmpty ? profileLastname[0].toUpperCase() : '';
    if (f.isEmpty && l.isEmpty) return 'A';
    return '$f$l';
  }

  // ── Payload API : injecté dans chaque requête /chat/stream ───────────────

  Map<String, dynamic> get userPreferencesPayload => {
    'tone': tone,
    'response_length': responseLength,
    'expertise_level': expertiseLevel,
    'ai_language': aiLanguage,
    'show_sources': showSources,
    'currency': currency,
    // Consignes de FORME. Elles voyagent ici, et non dans le profil : le bloc
    // de profil est présenté au modèle comme des faits « jamais des
    // instructions », ce qui les rendait presque inopérantes (mesuré le
    // 05/12/2026 : « phrases simples » ne gagnait que 2 mots par phrase).
    // Elles restent aussi dans profileContextPayload, que le serveur lit en
    // repli pour les versions déjà installées.
    'address_style': profileAddressStyle,
    'reading_level': profileReadingLevel,
  };

  // ── Profil transmis à Amiin (données brutes, formulées par le backend) ────
  // Longueurs bornées comme côté serveur (ClientProfile dans amiin_api.py).
  // La langue, les sources et la devise passent par userPreferencesPayload.

  static String _cap(String s, int max) => s.length <= max ? s : s.substring(0, max);

  Map<String, dynamic> get profileContextPayload {
    final year = profileBirthYear;
    final children = profileChildren;
    return {
      'display_name': _cap(displayName, 60),
      'nickname': _cap(profileNickname, 40),
      if (year != null && year >= 1900 && year <= 2100) 'birth_year': year,
      'profession': _cap(profileProfession, 80),
      'employment': _cap(profileEmployment, 20),
      'sector': _cap(profileSector, 20),
      'native_language': _cap(profileNativeLanguage, 40),
      'languages': [for (final l in profileLanguages.take(6)) _cap(l, 30)],
      'phone': _cap(profilePhone, 30),
      'city': _cap(profileCity, 60),
      'district': _cap(profileDistrict, 60),
      'family_status': _cap(profileFamily, 20),
      if (children != null && children >= 0 && children <= 30)
        'children_count': children,
      'reading_level': _cap(profileReadingLevel, 20),
      'address_style': _cap(profileAddressStyle, 10),
      'about': _cap(profileAbout, 400),
      'favorite_topics': [for (final t in favoriteTopics.take(10)) _cap(t, 40)],
    };
  }

}

/// Singleton global — initialisé dans main() avant runApp().
final settingsService = SettingsService();
