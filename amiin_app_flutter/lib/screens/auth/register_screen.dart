// ─── RegisterScreen — assistant d'inscription en 4 étapes ─────────────────────
// Parcours calqué sur l'app de référence, adapté à Amiin (4 étapes, sans
// paiement) : 1) identifiant (téléphone ou e-mail) → code par SMS/e-mail,
// 2) saisie du code, 3) mot de passe, 4) compte prêt.
// Le compte n'est créé qu'une fois l'identifiant vérifié (« vérifier d'abord »).

import 'dart:async';

import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:dio/dio.dart';

import '../../theme/spacing.dart';
import '../../theme/colors.dart';
import '../../theme/typography.dart';
import '../../services/auth_service.dart';
import '../../widgets/amiin_logo.dart';
import 'auth_widgets.dart';

enum _Step { identifier, code, password, done }

class RegisterScreen extends StatefulWidget {
  const RegisterScreen({super.key});

  @override
  State<RegisterScreen> createState() => _RegisterScreenState();
}

class _RegisterScreenState extends State<RegisterScreen> {
  static const int _totalSteps = 4;
  static const String _dialCode = '+253';

  _Step _step = _Step.identifier;
  bool _phoneChannel = true; // Téléphone sélectionné par défaut

  final _phoneCtrl   = TextEditingController();
  final _emailCtrl   = TextEditingController();
  final _otpCtrl     = TextEditingController();
  final _passCtrl    = TextEditingController();
  final _confirmCtrl = TextEditingController();

  String  _channel    = 'phone';   // renseigné par le serveur à l'étape 1
  String  _identifier = '';        // identifiant canonique (E.164 / e-mail)
  String? _ticket;                 // jeton d'inscription (après vérif. du code)
  String? _devCode;                // code renvoyé tant que le SMS n'est pas branché

  bool    _loading = false;
  bool    _showPass = false;
  String? _error;

  Timer? _resendTimer;
  int    _resendIn = 0;

  @override
  void dispose() {
    _phoneCtrl.dispose();
    _emailCtrl.dispose();
    _otpCtrl.dispose();
    _passCtrl.dispose();
    _confirmCtrl.dispose();
    _resendTimer?.cancel();
    super.dispose();
  }

  // ── Navigation entre étapes ────────────────────────────────────────────────

  void _goBack() {
    FocusScope.of(context).unfocus();
    setState(() => _error = null);
    switch (_step) {
      case _Step.identifier:
        context.go('/login');
      case _Step.code:
        _resendTimer?.cancel();
        setState(() => _step = _Step.identifier);
      case _Step.password:
        setState(() => _step = _Step.code);
      case _Step.done:
        setState(() => _step = _Step.password);
    }
  }

  void _startResendCountdown() {
    _resendTimer?.cancel();
    setState(() => _resendIn = 60);
    _resendTimer = Timer.periodic(const Duration(seconds: 1), (t) {
      if (!mounted) return;
      setState(() => _resendIn--);
      if (_resendIn <= 0) t.cancel();
    });
  }

  // ── Étape 1 : envoi du code ────────────────────────────────────────────────

  String? _validateIdentifier() {
    if (_phoneChannel) {
      final digits = _phoneCtrl.text.trim();
      if (digits.isEmpty) return 'Entrez votre numéro de téléphone.';
      if (digits.length < 6) return 'Ce numéro semble trop court.';
      return null;
    }
    final email = _emailCtrl.text.trim();
    if (email.isEmpty) return 'Entrez votre adresse e-mail.';
    if (!email.contains('@') || !email.contains('.')) return 'Adresse e-mail invalide.';
    return null;
  }

  Future<void> _sendCode() async {
    final err = _validateIdentifier();
    if (err != null) { setState(() => _error = err); return; }

    final raw = _phoneChannel
        ? '$_dialCode${_phoneCtrl.text.trim()}'
        : _emailCtrl.text.trim();

    setState(() { _loading = true; _error = null; });
    try {
      final res = await authService.signupStart(raw);
      if (!mounted) return;
      setState(() {
        _channel    = res.channel;
        _identifier = res.identifier;
        _devCode    = res.devCode;
        _otpCtrl.clear();
        _step = _Step.code;
      });
      _startResendCountdown();
    } on DioException catch (e) {
      setState(() => _error = authErrorMessage(e));
    } catch (_) {
      setState(() => _error = 'Une erreur inattendue est survenue.');
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _resend() async {
    if (_resendIn > 0) return;
    setState(() { _loading = true; _error = null; });
    try {
      final res = await authService.signupResend(_identifier);
      if (!mounted) return;
      setState(() { _devCode = res.devCode; _otpCtrl.clear(); });
      _startResendCountdown();
    } on DioException catch (e) {
      setState(() => _error = authErrorMessage(e));
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  // ── Étape 2 : vérification du code ─────────────────────────────────────────

  Future<void> _verifyCode(String code) async {
    if (_loading) return;
    FocusScope.of(context).unfocus();
    setState(() { _loading = true; _error = null; });
    try {
      final ticket = await authService.signupVerify(
          identifier: _identifier, code: code);
      if (!mounted) return;
      setState(() { _ticket = ticket; _step = _Step.password; });
    } on DioException catch (e) {
      setState(() { _error = authErrorMessage(e); _otpCtrl.clear(); });
    } catch (_) {
      setState(() { _error = 'Une erreur inattendue est survenue.'; _otpCtrl.clear(); });
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  // ── Étape 3 : mot de passe → écran « compte prêt » ─────────────────────────

  void _submitPassword() {
    final pass = _passCtrl.text;
    if (!AuthPasswordRules.isValid(pass)) {
      setState(() => _error = 'Mot de passe trop faible : 8 caractères, une lettre et un chiffre.');
      return;
    }
    if (_confirmCtrl.text != pass) {
      setState(() => _error = 'Les deux mots de passe ne correspondent pas.');
      return;
    }
    FocusScope.of(context).unfocus();
    setState(() { _error = null; _step = _Step.done; });
  }

  // ── Étape 4 : création effective + ouverture de session ────────────────────

  Future<void> _finish() async {
    final ticket = _ticket;
    if (ticket == null) { setState(() { _error = 'Session expirée.'; _step = _Step.identifier; }); return; }
    setState(() { _loading = true; _error = null; });
    try {
      await authService.signupComplete(
        ticket: ticket,
        identifier: _identifier,
        password: _passCtrl.text,
      );
      // GoRouter redirige vers /home via refreshListenable.
    } on DioException catch (e) {
      setState(() => _error = authErrorMessage(e));
    } catch (_) {
      setState(() => _error = 'Une erreur inattendue est survenue.');
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  // ── Construction ───────────────────────────────────────────────────────────

  @override
  Widget build(BuildContext context) {
    return PopScope(
      canPop: false,
      onPopInvokedWithResult: (didPop, _) { if (!didPop) _goBack(); },
      child: Scaffold(
        backgroundColor: ColorsAmiin.encreNuit,
        body: AuthBackdrop(
          child: SafeArea(
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 24),
              child: Column(
                children: [
                  const SizedBox(height: 8),
                  AuthStepHeader(
                    step: _step.index + 1,
                    total: _totalSteps,
                    onBack: _goBack,
                  ),
                  Expanded(
                    child: SingleChildScrollView(
                      padding: const EdgeInsets.only(top: 28, bottom: 24),
                      child: AnimatedSwitcher(
                        duration: const Duration(milliseconds: 220),
                        child: _buildStep(),
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }

  Widget _buildStep() {
    switch (_step) {
      case _Step.identifier: return _identifierStep();
      case _Step.code:       return _codeStep();
      case _Step.password:   return _passwordStep();
      case _Step.done:       return _doneStep();
    }
  }

  // Titre + sous-titre communs
  Widget _title(String title, String subtitle) => Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(title,
              style: TextStyle(
                fontFamily: FontFamily.geoBold,
                fontSize: 28,
                height: 1.1,
                color: ColorsAmiin.onDark,
              )),
          const SizedBox(height: 10),
          Text(subtitle,
              style: TextStyle(
                fontFamily: FontFamily.sans,
                fontSize: 15,
                height: 1.4,
                color: ColorsAmiin.onDark.withValues(alpha: 0.6),
              )),
        ],
      );

  // ── Étape 1 ────────────────────────────────────────────────────────────────
  Widget _identifierStep() {
    return Column(
      key: const ValueKey('identifier'),
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        const Center(
          child: AmiinLogo(size: 44, variant: AmiinLogoVariant.turquoise),
        ),
        const SizedBox(height: 28),
        _title('Créez votre compte',
            "C'est la seule fois qu'on vous le demande : ensuite vous restez connecté."),
        const SizedBox(height: 28),
        AuthChannelToggle(
          phone: _phoneChannel,
          onChanged: (p) => setState(() { _phoneChannel = p; _error = null; }),
        ),
        const SizedBox(height: 24),
        if (_phoneChannel) ...[
          const AuthFieldLabel('Numéro de téléphone'),
          AuthPhoneField(
            controller: _phoneCtrl,
            dialCode: _dialCode,
            onSubmitted: (_) => _sendCode(),
          ),
          const SizedBox(height: 10),
          _hint('Vous recevez un code par SMS. Il s\'inscrit tout seul.'),
        ] else ...[
          const AuthFieldLabel('Adresse e-mail'),
          AuthDarkField(
            controller: _emailCtrl,
            label: '',
            hint: 'vous@example.com',
            keyboardType: TextInputType.emailAddress,
            textInputAction: TextInputAction.done,
            onFieldSubmitted: (_) => _sendCode(),
          ),
          const SizedBox(height: 10),
          _hint('Vous recevez un code par e-mail.'),
        ],
        const SizedBox(height: 24),
        if (_error != null) ...[ AuthErrorBanner(_error!), const SizedBox(height: 16) ],
        AuthPrimaryButton(label: 'Recevoir le code', loading: _loading, onPressed: _sendCode),
        const SizedBox(height: 18),
        Center(
          child: TextButton(
            onPressed: () => context.go('/login'),
            style: TextButton.styleFrom(foregroundColor: ColorsAmiin.turquoiseMid),
            child: Text("J'ai déjà un compte",
                style: TextStyle(fontFamily: FontFamily.geoMedium, fontSize: 14)),
          ),
        ),
      ],
    );
  }

  // ── Étape 2 ────────────────────────────────────────────────────────────────
  Widget _codeStep() {
    final isPhone = _channel == 'phone';
    final sub = isPhone
        ? 'Envoyé par SMS au $_identifier. Il s\'inscrit tout seul dès que le message arrive.'
        : 'Envoyé par e-mail à $_identifier.';
    return Column(
      key: const ValueKey('code'),
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        _title('Entrez le code reçu', sub),
        const SizedBox(height: 28),
        AuthOtpBoxes(
          controller: _otpCtrl,
          onChanged: (_) { if (_error != null) setState(() => _error = null); },
          onCompleted: _verifyCode,
        ),
        const SizedBox(height: 20),
        if (_devCode != null) _devCodeBanner(_devCode!),
        if (_error != null) ...[ AuthErrorBanner(_error!), const SizedBox(height: 16) ],
        if (_loading)
          const Center(
            child: Padding(
              padding: EdgeInsets.all(8),
              child: SizedBox(width: 22, height: 22,
                  child: CircularProgressIndicator(strokeWidth: 2, color: ColorsAmiin.turquoiseMid)),
            ),
          ),
        const SizedBox(height: 8),
        Center(
          child: _resendIn > 0
              ? Text('Renvoyer le code dans ${_resendIn}s',
                  style: TextStyle(
                    fontFamily: FontFamily.sans, fontSize: 14,
                    color: ColorsAmiin.onDark.withValues(alpha: 0.45)))
              : TextButton(
                  onPressed: _loading ? null : _resend,
                  style: TextButton.styleFrom(foregroundColor: ColorsAmiin.turquoiseMid),
                  child: Text('Renvoyer le code',
                      style: TextStyle(fontFamily: FontFamily.geoMedium, fontSize: 14))),
        ),
        const SizedBox(height: 12),
        Center(
          child: TextButton(
            onPressed: _goBack,
            style: TextButton.styleFrom(foregroundColor: ColorsAmiin.onDark.withValues(alpha: 0.75)),
            child: Text(isPhone ? "Ce n'est pas mon numéro" : "Ce n'est pas la bonne adresse",
                style: TextStyle(fontFamily: FontFamily.geoMedium, fontSize: 14)),
          ),
        ),
      ],
    );
  }

  // ── Étape 3 ────────────────────────────────────────────────────────────────
  Widget _passwordStep() {
    final isPhone = _channel == 'phone';
    return Column(
      key: const ValueKey('password'),
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        _title('Créez votre mot de passe',
            'Vous vous connecterez ensuite avec votre ${isPhone ? 'numéro' : 'e-mail'} et ce mot de passe.'),
        const SizedBox(height: 24),
        const AuthFieldLabel('Votre compte'),
        Container(
          padding: const EdgeInsets.symmetric(horizontal: Spacing.lg, vertical: 15),
          decoration: BoxDecoration(
            color: ColorsAmiin.onDark.withValues(alpha: 0.04),
            borderRadius: BorderRadius.circular(RadiusAmiin.lg),
            border: Border.all(color: ColorsAmiin.onDark.withValues(alpha: 0.1)),
          ),
          child: Row(
            children: [
              Icon(isPhone ? Icons.phone_outlined : Icons.email_outlined,
                  size: 18, color: ColorsAmiin.onDark.withValues(alpha: 0.5)),
              const SizedBox(width: 10),
              Expanded(
                child: Text(_identifier,
                    style: TextStyle(
                      fontFamily: FontFamily.sansMedium, fontSize: 15,
                      color: ColorsAmiin.onDark.withValues(alpha: 0.9))),
              ),
            ],
          ),
        ),
        const SizedBox(height: 20),
        const AuthFieldLabel('Mot de passe'),
        AuthDarkField(
          controller: _passCtrl,
          label: '',
          hint: '8 caractères, lettres et chiffres',
          obscureText: !_showPass,
          textInputAction: TextInputAction.next,
          suffixIcon: IconButton(
            icon: Icon(_showPass ? Icons.visibility_off_outlined : Icons.visibility_outlined,
                size: 18, color: ColorsAmiin.onDark.withValues(alpha: 0.45)),
            onPressed: () => setState(() => _showPass = !_showPass),
          ),
          onChanged: (_) => setState(() {}),
        ),
        const SizedBox(height: 14),
        AuthPasswordRules(_passCtrl.text),
        const SizedBox(height: 18),
        const AuthFieldLabel('Confirmez le mot de passe'),
        AuthDarkField(
          controller: _confirmCtrl,
          label: '',
          hint: 'Tapez-le une deuxième fois',
          obscureText: !_showPass,
          textInputAction: TextInputAction.done,
          onFieldSubmitted: (_) => _submitPassword(),
        ),
        const SizedBox(height: 24),
        if (_error != null) ...[ AuthErrorBanner(_error!), const SizedBox(height: 16) ],
        AuthPrimaryButton(label: 'Enregistrer le mot de passe', loading: _loading, onPressed: _submitPassword),
      ],
    );
  }

  // ── Étape 4 ────────────────────────────────────────────────────────────────
  Widget _doneStep() {
    return Column(
      key: const ValueKey('done'),
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        const SizedBox(height: 8),
        Center(
          child: Container(
            width: 72, height: 72,
            decoration: BoxDecoration(
              shape: BoxShape.circle,
              color: ColorsAmiin.turquoise.withValues(alpha: 0.15),
            ),
            child: const Icon(Icons.check_rounded, size: 40, color: ColorsAmiin.turquoiseMid),
          ),
        ),
        const SizedBox(height: 28),
        _title('Votre compte est prêt',
            'Bienvenue sur Amiin, votre assistant national. Vous pouvez commencer dès maintenant.'),
        const SizedBox(height: 28),
        if (_error != null) ...[ AuthErrorBanner(_error!), const SizedBox(height: 16) ],
        AuthPrimaryButton(label: 'Commencer', loading: _loading, onPressed: _finish),
      ],
    );
  }

  // ── Petits éléments ──────────────────────────────────────────────────────────
  Widget _hint(String text) => Padding(
        padding: const EdgeInsets.only(left: 4),
        child: Text(text,
            style: TextStyle(
              fontFamily: FontFamily.sans, fontSize: 13,
              color: ColorsAmiin.onDark.withValues(alpha: 0.5))),
      );

  Widget _devCodeBanner(String code) => Container(
        margin: const EdgeInsets.only(bottom: 16),
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
        decoration: BoxDecoration(
          color: ColorsAmiin.ocre.withValues(alpha: 0.12),
          borderRadius: BorderRadius.circular(RadiusAmiin.md),
          border: Border.all(color: ColorsAmiin.ocre.withValues(alpha: 0.4)),
        ),
        child: Row(
          children: [
            const Icon(Icons.construction, size: 16, color: ColorsAmiin.ocreMid),
            const SizedBox(width: 8),
            Expanded(
              child: Text('Mode test (SMS non branché) — code : $code',
                  style: TextStyle(
                    fontFamily: FontFamily.sans, fontSize: 13,
                    color: ColorsAmiin.ocreLt)),
            ),
          ],
        ),
      );
}
