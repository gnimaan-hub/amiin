// ─── Widgets partagés entre LoginScreen et RegisterScreen ────────────────────

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import '../../theme/spacing.dart';
import '../../theme/colors.dart';
import '../../theme/typography.dart';

class AuthDarkField extends StatelessWidget {
  final TextEditingController controller;
  final String label;
  final String hint;
  final bool obscureText;
  final TextInputType keyboardType;
  final TextInputAction textInputAction;
  final Widget? suffixIcon;
  final String? Function(String?)? validator;
  final void Function(String)? onFieldSubmitted;
  final void Function(String)? onChanged;

  const AuthDarkField({
    super.key,
    required this.controller,
    required this.label,
    required this.hint,
    this.obscureText = false,
    this.keyboardType = TextInputType.text,
    this.textInputAction = TextInputAction.next,
    this.suffixIcon,
    this.validator,
    this.onFieldSubmitted,
    this.onChanged,
  });

  @override
  Widget build(BuildContext context) {
    final borderRadius = BorderRadius.circular(RadiusAmiin.lg);
    final baseBorder = OutlineInputBorder(
      borderRadius: borderRadius,
      borderSide: BorderSide(color: ColorsAmiin.onDark.withValues(alpha: 0.15)),
    );
    final focusBorder = OutlineInputBorder(
      borderRadius: borderRadius,
      borderSide: const BorderSide(color: ColorsAmiin.turquoiseMid, width: 1.5),
    );
    final errorBorder = OutlineInputBorder(
      borderRadius: borderRadius,
      borderSide: const BorderSide(color: ColorsAmiin.corail),
    );

    return TextFormField(
      controller: controller,
      obscureText: obscureText,
      keyboardType: keyboardType,
      textInputAction: textInputAction,
      onFieldSubmitted: onFieldSubmitted,
      onChanged: onChanged,
      validator: validator,
      style: TextStyle(
        fontFamily: FontFamily.sans,
        fontSize: 15,
        color: ColorsAmiin.onDark,
      ),
      decoration: InputDecoration(
        labelText: label,
        hintText: hint,
        labelStyle: TextStyle(
          fontFamily: FontFamily.sans,
          fontSize: 13,
          color: ColorsAmiin.onDark.withValues(alpha: 0.5),
        ),
        hintStyle: TextStyle(
          fontFamily: FontFamily.sans,
          fontSize: 14,
          color: ColorsAmiin.onDark.withValues(alpha: 0.25),
        ),
        filled: true,
        fillColor: ColorsAmiin.onDark.withValues(alpha: 0.06),
        border: baseBorder,
        enabledBorder: baseBorder,
        focusedBorder: focusBorder,
        errorBorder: errorBorder,
        focusedErrorBorder: errorBorder,
        contentPadding: const EdgeInsets.symmetric(horizontal: Spacing.lg, vertical: 14),
        suffixIcon: suffixIcon,
        errorStyle: TextStyle(
          fontFamily: FontFamily.sans,
          fontSize: 11,
          color: ColorsAmiin.corail,
        ),
      ),
    );
  }
}

class AuthPrimaryButton extends StatelessWidget {
  final String label;
  final bool loading;
  final VoidCallback onPressed;

  const AuthPrimaryButton({
    super.key,
    required this.label,
    required this.loading,
    required this.onPressed,
  });

  @override
  Widget build(BuildContext context) {
    // Pilule flottante : ombre turquoise diffuse sous le bouton.
    return Container(
      height: 52,
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(RadiusAmiin.full),
        boxShadow: [
          BoxShadow(
            color: ColorsAmiin.turquoise.withValues(alpha: loading ? 0.0 : 0.45),
            blurRadius: 24,
            offset: const Offset(0, 10),
            spreadRadius: -8,
          ),
        ],
      ),
      child: ElevatedButton(
        onPressed: loading ? null : onPressed,
        style: ElevatedButton.styleFrom(
          backgroundColor: ColorsAmiin.turquoise,
          foregroundColor: ColorsAmiin.onTurquoise,
          disabledBackgroundColor: ColorsAmiin.turquoise.withValues(alpha: 0.5),
          elevation: 0,
          shape: const StadiumBorder(),
        ),
        child: loading
            ? const SizedBox(
                width: 20,
                height: 20,
                child: CircularProgressIndicator(
                  strokeWidth: 2,
                  color: ColorsAmiin.onTurquoise,
                ),
              )
            : Text(
                label,
                style: TextStyle(
                  fontFamily: FontFamily.geoMedium,
                  fontSize: 16,
                  letterSpacing: 0.3,
                ),
              ),
      ),
    );
  }
}

class AuthErrorBanner extends StatelessWidget {
  final String message;
  const AuthErrorBanner(this.message, {super.key});

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
      decoration: BoxDecoration(
        color: ColorsAmiin.corail.withValues(alpha: 0.15),
        borderRadius: BorderRadius.circular(RadiusAmiin.md),
        border: Border.all(color: ColorsAmiin.corail.withValues(alpha: 0.4)),
      ),
      child: Row(
        children: [
          const Icon(Icons.error_outline, size: 16, color: ColorsAmiin.corail),
          const SizedBox(width: 8),
          Expanded(
            child: Text(
              message,
              style: TextStyle(
                fontFamily: FontFamily.sans,
                fontSize: 13,
                color: ColorsAmiin.corailLt,
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class AuthDivider extends StatelessWidget {
  const AuthDivider({super.key});

  @override
  Widget build(BuildContext context) {
    return Row(
      children: [
        Expanded(
          child: Divider(
            color: ColorsAmiin.onDark.withValues(alpha: 0.12),
            thickness: 0.5,
          ),
        ),
        Padding(
          padding: const EdgeInsets.symmetric(horizontal: 14),
          child: Text(
            'ou',
            style: TextStyle(
              fontFamily: FontFamily.sans,
              fontSize: 12,
              color: ColorsAmiin.onDark.withValues(alpha: 0.35),
            ),
          ),
        ),
        Expanded(
          child: Divider(
            color: ColorsAmiin.onDark.withValues(alpha: 0.12),
            thickness: 0.5,
          ),
        ),
      ],
    );
  }
}

/// Fond des écrans d'authentification : encre de nuit avec les deux halos
/// diffus de l'accueil (turquoise en haut à droite, ocre en bas à gauche).
class AuthBackdrop extends StatelessWidget {
  final Widget child;
  const AuthBackdrop({super.key, required this.child});

  @override
  Widget build(BuildContext context) {
    Widget glow(Color color, double size, double alpha) => Container(
          width: size,
          height: size,
          decoration: BoxDecoration(
            shape: BoxShape.circle,
            gradient: RadialGradient(colors: [
              color.withValues(alpha: alpha),
              color.withValues(alpha: 0),
            ]),
          ),
        );
    // expand : le fond couvre tout l'écran, pas seulement le formulaire.
    return Stack(
      fit: StackFit.expand,
      children: [
        Positioned.fill(
          child: DecoratedBox(
            decoration: const BoxDecoration(
              gradient: LinearGradient(
                begin: Alignment.topLeft,
                end: Alignment.bottomRight,
                colors: [ColorsAmiin.encreNuit, Color(0xFF1C2E52)],
              ),
            ),
          ),
        ),
        Positioned(top: -140, right: -120, child: glow(ColorsAmiin.turquoise, 380, 0.28)),
        Positioned(bottom: -160, left: -140, child: glow(ColorsAmiin.ocre, 360, 0.12)),
        child,
      ],
    );
  }
}

// ─── En-tête d'assistant (bouton retour + « ÉTAPE n SUR total » + progression) ─
class AuthStepHeader extends StatelessWidget {
  final int step;   // numéro de l'étape courante (1..total)
  final int total;
  final VoidCallback onBack;

  const AuthStepHeader({
    super.key,
    required this.step,
    required this.total,
    required this.onBack,
  });

  @override
  Widget build(BuildContext context) {
    return Column(
      children: [
        Row(
          children: [
            _CircleBackButton(onTap: onBack),
            Expanded(
              child: Text(
                'ÉTAPE $step SUR $total',
                textAlign: TextAlign.center,
                style: TextStyle(
                  fontFamily: FontFamily.geoMedium,
                  fontSize: 12,
                  letterSpacing: 1.2,
                  color: ColorsAmiin.onDark.withValues(alpha: 0.55),
                ),
              ),
            ),
            const SizedBox(width: 40), // symétrie avec le bouton retour
          ],
        ),
        const SizedBox(height: 14),
        Row(
          children: [
            for (var i = 1; i <= total; i++) ...[
              Expanded(
                child: AnimatedContainer(
                  duration: const Duration(milliseconds: 260),
                  curve: Curves.easeOut,
                  height: 4,
                  decoration: BoxDecoration(
                    color: i <= step
                        ? ColorsAmiin.turquoiseMid
                        : ColorsAmiin.onDark.withValues(alpha: 0.12),
                    borderRadius: BorderRadius.circular(2),
                  ),
                ),
              ),
              if (i < total) const SizedBox(width: 6),
            ],
          ],
        ),
      ],
    );
  }
}

class _CircleBackButton extends StatelessWidget {
  final VoidCallback onTap;
  const _CircleBackButton({required this.onTap});

  @override
  Widget build(BuildContext context) {
    return Semantics(
      button: true,
      label: 'Retour',
      child: InkResponse(
        onTap: onTap,
        radius: 24,
        child: Container(
          width: 40,
          height: 40,
          decoration: BoxDecoration(
            shape: BoxShape.circle,
            color: ColorsAmiin.onDark.withValues(alpha: 0.08),
          ),
          child: Icon(Icons.arrow_back_ios_new,
              size: 16, color: ColorsAmiin.onDark.withValues(alpha: 0.8)),
        ),
      ),
    );
  }
}

// ─── Bascule Téléphone / E-mail ──────────────────────────────────────────────
class AuthChannelToggle extends StatelessWidget {
  final bool phone;                 // true = Téléphone sélectionné
  final ValueChanged<bool> onChanged;

  const AuthChannelToggle({super.key, required this.phone, required this.onChanged});

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(4),
      decoration: BoxDecoration(
        color: ColorsAmiin.onDark.withValues(alpha: 0.06),
        borderRadius: BorderRadius.circular(RadiusAmiin.full),
      ),
      child: Row(
        children: [
          _seg('Téléphone', phone, () => onChanged(true)),
          _seg('E-mail', !phone, () => onChanged(false)),
        ],
      ),
    );
  }

  Widget _seg(String label, bool selected, VoidCallback onTap) {
    return Expanded(
      child: GestureDetector(
        behavior: HitTestBehavior.opaque,
        onTap: onTap,
        child: AnimatedContainer(
          duration: const Duration(milliseconds: 200),
          curve: Curves.easeOut,
          height: 40,
          alignment: Alignment.center,
          decoration: BoxDecoration(
            color: selected ? ColorsAmiin.onDark : Colors.transparent,
            borderRadius: BorderRadius.circular(RadiusAmiin.full),
          ),
          child: Text(
            label,
            style: TextStyle(
              fontFamily: FontFamily.geoMedium,
              fontSize: 14,
              color: selected
                  ? ColorsAmiin.encreNuit
                  : ColorsAmiin.onDark.withValues(alpha: 0.6),
            ),
          ),
        ),
      ),
    );
  }
}

// ─── Petit libellé de champ en capitales ─────────────────────────────────────
class AuthFieldLabel extends StatelessWidget {
  final String text;
  const AuthFieldLabel(this.text, {super.key});

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(left: 4, bottom: 8),
      child: Text(
        text.toUpperCase(),
        style: TextStyle(
          fontFamily: FontFamily.geoMedium,
          fontSize: 11,
          letterSpacing: 0.8,
          color: ColorsAmiin.onDark.withValues(alpha: 0.5),
        ),
      ),
    );
  }
}

// ─── Champ numéro de téléphone avec indicatif figé (+253) ─────────────────────
class AuthPhoneField extends StatelessWidget {
  final TextEditingController controller;   // chiffres locaux seulement
  final String dialCode;
  final void Function(String)? onSubmitted;
  final bool autofocus;

  const AuthPhoneField({
    super.key,
    required this.controller,
    this.dialCode = '+253',
    this.onSubmitted,
    this.autofocus = false,
  });

  @override
  Widget build(BuildContext context) {
    final radius = BorderRadius.circular(RadiusAmiin.lg);
    return Container(
      decoration: BoxDecoration(
        color: ColorsAmiin.onDark.withValues(alpha: 0.06),
        borderRadius: radius,
        border: Border.all(color: ColorsAmiin.onDark.withValues(alpha: 0.15)),
      ),
      child: Row(
        children: [
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: Spacing.lg),
            child: Text(
              dialCode,
              style: TextStyle(
                fontFamily: FontFamily.sansMedium,
                fontSize: 16,
                color: ColorsAmiin.onDark,
              ),
            ),
          ),
          Container(width: 1, height: 28,
              color: ColorsAmiin.onDark.withValues(alpha: 0.15)),
          Expanded(
            child: TextField(
              controller: controller,
              autofocus: autofocus,
              keyboardType: TextInputType.phone,
              textInputAction: TextInputAction.done,
              onSubmitted: onSubmitted,
              inputFormatters: [
                FilteringTextInputFormatter.digitsOnly,
                LengthLimitingTextInputFormatter(12),
              ],
              style: TextStyle(
                fontFamily: FontFamily.sans,
                fontSize: 16,
                letterSpacing: 1.5,
                color: ColorsAmiin.onDark,
              ),
              decoration: InputDecoration(
                border: InputBorder.none,
                hintText: '77 00 00 00',
                hintStyle: TextStyle(
                  fontFamily: FontFamily.sans,
                  fontSize: 16,
                  letterSpacing: 1.5,
                  color: ColorsAmiin.onDark.withValues(alpha: 0.25),
                ),
                contentPadding:
                    const EdgeInsets.symmetric(horizontal: Spacing.md, vertical: 15),
              ),
            ),
          ),
        ],
      ),
    );
  }
}

// ─── Saisie du code à 6 chiffres (cases segmentées, remplissage auto) ─────────
class AuthOtpBoxes extends StatefulWidget {
  final TextEditingController controller;
  final int length;
  final ValueChanged<String>? onChanged;
  final ValueChanged<String>? onCompleted;
  final bool autofocus;

  const AuthOtpBoxes({
    super.key,
    required this.controller,
    this.length = 6,
    this.onChanged,
    this.onCompleted,
    this.autofocus = true,
  });

  @override
  State<AuthOtpBoxes> createState() => _AuthOtpBoxesState();
}

class _AuthOtpBoxesState extends State<AuthOtpBoxes> {
  final _focus = FocusNode();

  @override
  void initState() {
    super.initState();
    widget.controller.addListener(_onChange);
  }

  void _onChange() {
    setState(() {});
    final text = widget.controller.text;
    widget.onChanged?.call(text);
    if (text.length == widget.length) widget.onCompleted?.call(text);
  }

  @override
  void dispose() {
    widget.controller.removeListener(_onChange);
    _focus.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final text = widget.controller.text;
    return GestureDetector(
      onTap: () => _focus.requestFocus(),
      behavior: HitTestBehavior.opaque,
      child: Stack(
        children: [
          Row(
            children: [
              for (var i = 0; i < widget.length; i++) ...[
                Expanded(child: _box(i, text)),
                if (i < widget.length - 1) const SizedBox(width: 10),
              ],
            ],
          ),
          // Champ réel transparent par-dessus les cases : il capte la saisie
          // (et le remplissage automatique du clavier / SMS).
          Positioned.fill(
            child: Opacity(
              opacity: 0,
              child: TextField(
                controller: widget.controller,
                focusNode: _focus,
                autofocus: widget.autofocus,
                keyboardType: TextInputType.number,
                textInputAction: TextInputAction.done,
                showCursor: false,
                enableInteractiveSelection: false,
                inputFormatters: [
                  FilteringTextInputFormatter.digitsOnly,
                  LengthLimitingTextInputFormatter(widget.length),
                ],
                decoration: const InputDecoration(
                    border: InputBorder.none, counterText: ''),
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _box(int index, String text) {
    final filled = index < text.length;
    final active = index == text.length && _focus.hasFocus;
    return AspectRatio(
      aspectRatio: 0.82,
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 150),
        alignment: Alignment.center,
        decoration: BoxDecoration(
          color: ColorsAmiin.onDark.withValues(alpha: 0.06),
          borderRadius: BorderRadius.circular(RadiusAmiin.md),
          border: Border.all(
            color: active
                ? ColorsAmiin.turquoiseMid
                : ColorsAmiin.onDark.withValues(alpha: filled ? 0.3 : 0.12),
            width: active ? 1.5 : 1,
          ),
        ),
        child: Text(
          filled ? text[index] : '',
          style: TextStyle(
            fontFamily: FontFamily.geoMedium,
            fontSize: 24,
            color: ColorsAmiin.onDark,
          ),
        ),
      ),
    );
  }
}

// ─── Règles de mot de passe (coche quand satisfait) ──────────────────────────
class AuthPasswordRules extends StatelessWidget {
  final String password;
  const AuthPasswordRules(this.password, {super.key});

  static bool isValid(String p) =>
      p.length >= 8 &&
      RegExp(r'[A-Za-zÀ-ÿ]').hasMatch(p) &&
      RegExp(r'\d').hasMatch(p);

  @override
  Widget build(BuildContext context) {
    final p = password;
    final rules = <(bool, String)>[
      (p.length >= 8, '8 caractères au moins'),
      (RegExp(r'[A-Za-zÀ-ÿ]').hasMatch(p), 'Au moins une lettre'),
      (RegExp(r'\d').hasMatch(p), 'Au moins un chiffre'),
    ];
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        for (final (ok, label) in rules)
          Padding(
            padding: const EdgeInsets.symmetric(vertical: 3),
            child: Row(
              children: [
                Icon(
                  ok ? Icons.check_circle : Icons.circle_outlined,
                  size: 15,
                  color: ok
                      ? ColorsAmiin.turquoiseMid
                      : ColorsAmiin.onDark.withValues(alpha: 0.3),
                ),
                const SizedBox(width: 8),
                Text(
                  label,
                  style: TextStyle(
                    fontFamily: FontFamily.sans,
                    fontSize: 13,
                    color: ColorsAmiin.onDark
                        .withValues(alpha: ok ? 0.8 : 0.5),
                  ),
                ),
              ],
            ),
          ),
        Padding(
          padding: const EdgeInsets.symmetric(vertical: 3),
          child: Row(
            children: [
              Icon(Icons.info_outline,
                  size: 15, color: ColorsAmiin.onDark.withValues(alpha: 0.3)),
              const SizedBox(width: 8),
              Expanded(
                child: Text(
                  'Pas trop facile à deviner (ni votre numéro)',
                  style: TextStyle(
                    fontFamily: FontFamily.sans,
                    fontSize: 13,
                    color: ColorsAmiin.onDark.withValues(alpha: 0.5),
                  ),
                ),
              ),
            ],
          ),
        ),
      ],
    );
  }
}
