// ─── SettingsProfileScreen ── Profil utilisateur (injecté dans Amiin) ─────────
// Ce que l'utilisateur renseigne ici part dans `client_context.profile` à
// chaque message (voir SettingsService.profileContextPayload) et le serveur le
// formule en texte dans le prompt (_format_client_context dans amiin_api.py).
// Rien de ce qui est saisi ici n'est traité comme une instruction par Amiin.

import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../../theme/themes.dart';
import '../../theme/spacing.dart';
import '../../theme/typography.dart';
import '../../services/settings_service.dart';
import '../../services/auth_service.dart';
import '../../widgets/header.dart';
import '../../widgets/card.dart';
import 'settings_profile_widgets.dart';
import '../../tutorial/tutorial_anchor.dart';

class SettingsProfileScreen extends StatefulWidget {
  const SettingsProfileScreen({super.key});
  @override
  State<SettingsProfileScreen> createState() => _SettingsProfileScreenState();
}

class _SettingsProfileScreenState extends State<SettingsProfileScreen> {
  late final TextEditingController _firstnameCtrl;
  late final TextEditingController _lastnameCtrl;
  late final TextEditingController _nicknameCtrl;
  late final TextEditingController _professionCtrl;
  late final TextEditingController _phoneCtrl;
  late final TextEditingController _nativeLangCtrl;
  late final TextEditingController _districtCtrl;
  late final TextEditingController _aboutCtrl;

  static const _villes = [
    'Djibouti-ville', 'Balbala', 'Ali Sabieh', 'Dikhil',
    'Tadjourah', 'Obock', 'Arta',
  ];

  static const _langues = [
    'Somali', 'Afar', 'Arabe', 'Français', 'Anglais', 'Amharique', 'Oromo',
  ];

  static const _topics = [
    'Administration & démarches',
    'Santé',
    'Éducation & formation',
    'Finance & banque',
    'Droit & juridique',
    'Commerce & business',
    'Transport',
    'Immobilier',
    'Famille & social',
    'Technologie',
    'Tourisme & culture',
  ];

  @override
  void initState() {
    super.initState();
    final s = settingsService;

    // Pré-remplir depuis authService si le profil local est vierge
    String firstname = s.profileFirstname;
    String lastname  = s.profileLastname;
    if (firstname.isEmpty && lastname.isEmpty) {
      final authName = authService.currentUser?.displayName ?? '';
      if (authName.isNotEmpty) {
        final parts = authName.trim().split(RegExp(r'\s+'));
        firstname = parts.first;
        lastname  = parts.length > 1 ? parts.sublist(1).join(' ') : '';
      }
    }

    _firstnameCtrl  = TextEditingController(text: firstname);
    _lastnameCtrl   = TextEditingController(text: lastname);
    _nicknameCtrl   = TextEditingController(text: s.profileNickname);
    _professionCtrl = TextEditingController(text: s.profileProfession);
    _phoneCtrl      = TextEditingController(text: s.profilePhone);
    _nativeLangCtrl = TextEditingController(text: s.profileNativeLanguage);
    _districtCtrl   = TextEditingController(text: s.profileDistrict);
    _aboutCtrl      = TextEditingController(text: s.profileAbout);
  }

  @override
  void dispose() {
    _firstnameCtrl.dispose();
    _lastnameCtrl.dispose();
    _nicknameCtrl.dispose();
    _professionCtrl.dispose();
    _phoneCtrl.dispose();
    _nativeLangCtrl.dispose();
    _districtCtrl.dispose();
    _aboutCtrl.dispose();
    super.dispose();
  }

  void _save() {
    settingsService
      ..profileFirstname = _firstnameCtrl.text.trim()
      ..profileLastname = _lastnameCtrl.text.trim()
      ..profileNickname = _nicknameCtrl.text.trim()
      ..profileProfession = _professionCtrl.text.trim()
      ..profilePhone = _phoneCtrl.text.trim()
      ..profileNativeLanguage = _nativeLangCtrl.text.trim()
      ..profileDistrict = _districtCtrl.text.trim()
      ..profileAbout = _aboutCtrl.text.trim();

    ScaffoldMessenger.of(context).showSnackBar(
      const SnackBar(content: Text('Profil enregistré'), duration: Duration(seconds: 2)),
    );
    Navigator.of(context).pop();
  }

  @override
  Widget build(BuildContext context) {
    final settings = context.watch<SettingsService>();
    final primary = Theme.of(context).colorScheme.primary;

    return Scaffold(
      backgroundColor: Theme.of(context).scaffoldBackgroundColor,
      body: SafeArea(
        child: Column(
          children: [
            const AmiinHeader(title: 'Mon profil', back: true),
            Expanded(
              child: SingleChildScrollView(
                padding: const EdgeInsets.fromLTRB(Spacing.xl, Spacing.xl, Spacing.xl, 0),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    AmiinCard(
                      variant: CardVariant.surface2,
                      child: Row(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Icon(Icons.lightbulb_outline, size: 18, color: primary),
                          const SizedBox(width: Spacing.sm),
                          Expanded(
                            child: Text(
                              'Amiin connaît ces informations à chaque conversation. '
                              'Il s\'en sert quand votre question en dépend — jamais pour '
                              'ramener une question générale à votre situation. '
                              'Tout est facultatif.',
                              style: TextStyles.body(context).copyWith(fontSize: 13, height: 1.45),
                            ),
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(height: Spacing.xl),

                    // ── Identité ──────────────────────────────────────────
                    TutorialAnchor(
                      id: 'profile.identity',
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                    const ProfileLabel('Identité'),
                    ProfileField(controller: _firstnameCtrl, hint: 'Prénom'),
                    const SizedBox(height: Spacing.sm),
                    ProfileField(controller: _lastnameCtrl, hint: 'Nom'),

                    const SizedBox(height: Spacing.lg),
                    const ProfileLabel('Comment vous appeler',
                        hint: 'Laissez vide pour que Amiin utilise votre prénom.'),
                    ProfileField(controller: _nicknameCtrl, hint: 'Dr Ahmed, Papa Omar…', maxLength: 40),

                    const SizedBox(height: Spacing.lg),
                    const ProfileLabel('Année de naissance'),
                    _BirthYearPicker(
                      value: settings.profileBirthYear,
                      onChanged: (y) => settingsService.profileBirthYear = y,
                    ),

                    const SizedBox(height: Spacing.lg),
                    const ProfileLabel('Façon de s\'adresser à vous'),
                    ProfileChips(
                      options: const [('vous', 'Vouvoiement'), ('tu', 'Tutoiement')],
                      value: settings.profileAddressStyle,
                      onChanged: (v) =>
                          settingsService.profileAddressStyle = v.isEmpty ? 'vous' : v,
                    ),
                        ],
                      ),
                    ),

                    // ── Lieu ──────────────────────────────────────────────
                    const SizedBox(height: Spacing.xxl),
                    const ProfileLabel('Ville ou région',
                        hint: 'Amiin propose alors le guichet et les services les plus proches.'),
                    ProfileChips(
                      options: [for (final v in _villes) (v, v)],
                      value: settings.profileCity,
                      onChanged: (v) => settingsService.profileCity = v,
                    ),

                    const SizedBox(height: Spacing.lg),
                    const ProfileLabel('Quartier'),
                    ProfileField(controller: _districtCtrl,
                        hint: 'Héron, Gabode, Ambouli…', maxLength: 60),

                    // ── Situation ─────────────────────────────────────────
                    const SizedBox(height: Spacing.xxl),
                    const ProfileLabel('Profession'),
                    ProfileField(controller: _professionCtrl,
                        hint: 'Enseignant, commerçant…', maxLength: 80),

                    const SizedBox(height: Spacing.lg),
                    const ProfileLabel('Situation professionnelle'),
                    ProfileChips(
                      options: const [
                        ('employee', 'Salarié(e)'),
                        ('freelance', 'Indépendant(e)'),
                        ('unemployed', 'Sans emploi'),
                        ('student', 'Étudiant(e)'),
                      ],
                      value: settings.profileEmployment,
                      onChanged: (v) => settingsService.profileEmployment = v,
                    ),

                    const SizedBox(height: Spacing.lg),
                    const ProfileLabel('Secteur d\'activité'),
                    ProfileChips(
                      options: const [
                        ('public', 'Public'),
                        ('prive', 'Privé'),
                        ('informel', 'Informel'),
                        ('ong', 'ONG / association'),
                        ('international', 'Organisation internationale'),
                        ('etudiant', 'En études'),
                        ('retraite', 'Retraité(e)'),
                      ],
                      value: settings.profileSector,
                      onChanged: (v) => settingsService.profileSector = v,
                    ),

                    const SizedBox(height: Spacing.lg),
                    const ProfileLabel('Situation familiale'),
                    ProfileChips(
                      options: const [
                        ('single', 'Célibataire'),
                        ('couple', 'En couple'),
                        ('married', 'Marié(e)'),
                        ('divorced', 'Divorcé(e)'),
                        ('widowed', 'Veuf / veuve'),
                      ],
                      value: settings.profileFamily,
                      onChanged: (v) => settingsService.profileFamily = v,
                    ),

                    const SizedBox(height: Spacing.lg),
                    const ProfileLabel('Enfants à charge',
                        hint: 'Utile pour les allocations, la scolarité et les aides sociales.'),
                    ProfileCounter(
                      value: settings.profileChildren,
                      onChanged: (v) => settingsService.profileChildren = v,
                    ),

                    // ── Langues & lecture ─────────────────────────────────
                    const SizedBox(height: Spacing.xxl),
                    const ProfileLabel('Langue maternelle'),
                    ProfileField(controller: _nativeLangCtrl,
                        hint: 'Somali, Afar, Arabe…', maxLength: 40),

                    const SizedBox(height: Spacing.lg),
                    const ProfileLabel('Langues que vous parlez',
                        hint: 'Amiin peut alors citer un terme officiel dans une langue que vous lisez. '
                            'La langue de ses réponses reste celle de Réglages › Langue.'),
                    ProfileMultiChips(
                      options: _langues,
                      selected: settings.profileLanguages,
                      onChanged: (v) => settingsService.profileLanguages = v,
                      max: 6,
                    ),

                    const SizedBox(height: Spacing.lg),
                    const ProfileLabel('Confort de lecture'),
                    ProfileChips(
                      options: const [
                        ('standard', 'Standard'),
                        ('easy', 'Phrases simples'),
                      ],
                      value: settings.profileReadingLevel,
                      onChanged: (v) =>
                          settingsService.profileReadingLevel = v.isEmpty ? 'standard' : v,
                    ),
                    if (settings.profileReadingLevel == 'easy')
                      Padding(
                        padding: const EdgeInsets.only(top: Spacing.sm),
                        child: Text(
                          'Amiin écrira des phrases courtes et des mots courants, '
                          'sans réduire le contenu ni omettre les références légales.',
                          style: TextStyles.caption(context).copyWith(height: 1.35),
                        ),
                      ),

                    // ── Centres d'intérêt ─────────────────────────────────
                    const SizedBox(height: Spacing.xxl),
                    const ProfileLabel('Centres d\'intérêt',
                        hint: 'Amiin priorise ces thématiques quand une question peut se lire de plusieurs façons.'),
                    ProfileMultiChips(
                      options: _topics,
                      selected: settings.favoriteTopics,
                      onChanged: (v) => settingsService.favoriteTopics = v,
                    ),

                    // ── Contact ───────────────────────────────────────────
                    const SizedBox(height: Spacing.xxl),
                    const ProfileLabel('Téléphone',
                        hint: 'Amiin ne le cite que si vous le demandez ou qu\'une démarche l\'exige.'),
                    ProfileField(controller: _phoneCtrl,
                        hint: '+253 77 XX XX XX',
                        keyboardType: TextInputType.phone,
                        maxLength: 30),

                    // ── Texte libre ───────────────────────────────────────
                    const SizedBox(height: Spacing.xxl),
                    const ProfileLabel('Ce qu\'Amiin doit savoir de moi',
                        hint: 'Tout ce qui ne rentre pas dans les champs ci-dessus : une contrainte, '
                            'un projet en cours, une situation à retenir.'),
                    ProfileField(controller: _aboutCtrl,
                        hint: 'Ex. : je prépare l\'ouverture d\'une épicerie à Balbala et '
                            'je me déplace en transport en commun.',
                        maxLines: 4,
                        maxLength: 400),

                    const SizedBox(height: Spacing.xl),
                  ],
                ),
              ),
            ),
            // Bouton Enregistrer — toujours visible, collé au bas de l'écran
            Padding(
              padding: const EdgeInsets.fromLTRB(Spacing.xl, Spacing.md, Spacing.xl, Spacing.xl),
              child: SizedBox(
                width: double.infinity,
                height: 52,
                child: FilledButton(
                  onPressed: _save,
                  // TextStyles.onAccent et pas screenTitle : ce dernier fixe la
                  // couleur à `ink`, qui est le noir de l'accent dans le thème
                  // Lacté — le libellé disparaissait sur le bouton noir.
                  child: Text('Enregistrer', style: TextStyles.onAccent(context)),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

// ── Sélecteur année de naissance ─────────────────────────────────────────────

class _BirthYearPicker extends StatelessWidget {
  final int? value;
  final ValueChanged<int?> onChanged;
  const _BirthYearPicker({required this.value, required this.onChanged});

  @override
  Widget build(BuildContext context) {
    final currentYear = DateTime.now().year;
    final years = List.generate(80, (i) => currentYear - 16 - i);

    return GestureDetector(
      onTap: () async {
        await showModalBottomSheet(
          context: context,
          shape: const RoundedRectangleBorder(
            borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
          ),
          builder: (ctx) => SafeArea(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                Padding(
                  padding: const EdgeInsets.all(Spacing.lg),
                  child: Text('Année de naissance', style: TextStyles.screenTitle(context).copyWith(fontSize: 16)),
                ),
                SizedBox(
                  height: 220,
                  child: ListView.builder(
                    itemCount: years.length,
                    itemBuilder: (_, i) => ListTile(
                      title: Text('${years[i]}', style: TextStyles.body(context).copyWith(color: years[i] == value ? Theme.of(context).colorScheme.primary : context.ac.ink, fontWeight: years[i] == value ? FontWeight.bold : FontWeight.normal)),
                      trailing: years[i] == value
                          ? Icon(Icons.check, color: Theme.of(context).colorScheme.primary)
                          : null,
                      onTap: () {
                        onChanged(years[i]);
                        Navigator.pop(ctx);
                      },
                    ),
                  ),
                ),
                ListTile(
                  title: Text('Ne pas préciser', style: TextStyle(color: context.ac.alertColor)),
                  onTap: () { onChanged(null); Navigator.pop(ctx); },
                ),
              ],
            ),
          ),
        );
      },
      child: Container(
        width: double.infinity,
        padding: const EdgeInsets.symmetric(horizontal: Spacing.lg, vertical: 13),
        decoration: BoxDecoration(
          color: context.ac.surface,
          borderRadius: BorderRadius.circular(RadiusAmiin.lg),
          border: Border.all(color: context.ac.border),
        ),
        child: Row(
          children: [
            Expanded(
              child: Text(
                value != null ? '$value' : 'Sélectionner…',
                style: TextStyles.body(context).copyWith(fontSize: 15, color: value != null ? context.ac.ink : context.ac.muted),
              ),
            ),
            Icon(Icons.expand_more, color: context.ac.muted, size: 20),
          ],
        ),
      ),
    );
  }
}
