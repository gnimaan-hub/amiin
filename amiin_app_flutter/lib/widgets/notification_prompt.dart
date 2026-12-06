// ─── Demande d'autorisation des notifications ────────────────────────────────
// L'app explique d'abord ce qu'elle enverra, puis seulement affiche la demande
// du système. Montrée une seule fois par appareil (après le didacticiel, ou à
// l'accueil s'il est déjà vu) ; ensuite, tout se règle dans
// Paramètres › Notifications, qui signale aussi un refus.

import 'package:flutter/material.dart';

import '../services/notification_service.dart';
import '../services/settings_service.dart';
import '../theme/spacing.dart';
import '../theme/themes.dart';
import '../theme/typography.dart';
import 'button.dart';

/// Montre l'explication si elle n'a jamais été montrée et que les
/// notifications ne sont pas déjà autorisées.
Future<void> maybeAskNotificationPermission(BuildContext context) async {
  if (settingsService.notifPermissionAsked) return;
  final enabled = await notificationService.areEnabled();
  if (enabled == null) return; // navigateur : rien à demander
  if (enabled) {
    settingsService.notifPermissionAsked = true;
    return;
  }
  if (!context.mounted) return;
  settingsService.notifPermissionAsked = true;
  final accept = await showModalBottomSheet<bool>(
    context: context,
    backgroundColor: Colors.transparent,
    isScrollControlled: true,
    builder: (_) => const _PromptSheet(),
  );
  if (accept == true) await requestNotificationPermission();
}

/// Demande du système ; si Android ne l'affiche plus (deux refus), ouvre la
/// page des notifications d'Amiin dans les réglages du téléphone.
Future<bool> requestNotificationPermission() async {
  final granted = await notificationService.requestPermission();
  if (granted) return true;
  await notificationService.openSystemSettings();
  return false;
}

class _PromptSheet extends StatelessWidget {
  const _PromptSheet();

  @override
  Widget build(BuildContext context) {
    final ac = context.ac;
    Widget item(IconData icon, String title, String body) => Padding(
          padding: const EdgeInsets.only(bottom: Spacing.md),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Container(
                width: 36,
                height: 36,
                decoration: BoxDecoration(
                  color: ac.secretariatAccentLight,
                  borderRadius: BorderRadius.circular(RadiusAmiin.sm),
                ),
                child: Icon(icon, size: 18, color: ac.secretariatAccentDark),
              ),
              const SizedBox(width: Spacing.md),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(title, style: TextStyles.cardTitle(context)),
                    const SizedBox(height: 2),
                    Text(body, style: TextStyles.bodyMuted(context)),
                  ],
                ),
              ),
            ],
          ),
        );

    return SafeArea(
      child: Container(
        margin: const EdgeInsets.all(Spacing.md),
        padding: const EdgeInsets.fromLTRB(Spacing.xl, Spacing.xl, Spacing.xl, Spacing.lg),
        decoration: BoxDecoration(
          color: ac.surface,
          borderRadius: BorderRadius.circular(RadiusAmiin.lg),
        ),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text('Ne manquez rien', style: TextStyles.screenTitle(context)),
            const SizedBox(height: Spacing.sm),
            Text(
              'Amiin peut vous prévenir sur ce téléphone. Rien d\'autre, et tout se règle dans Paramètres › Notifications.',
              style: TextStyles.body(context),
            ),
            const SizedBox(height: Spacing.lg),
            item(Icons.event_outlined, 'Vos rendez-vous',
                'Un rappel avant chaque rendez-vous de votre agenda.'),
            item(Icons.assignment_outlined, 'Vos démarches',
                'L\'étape suivante, au moment que vous choisissez.'),
            item(Icons.wb_sunny_outlined, 'Votre journée',
                'Un résumé à 7 h et un conseil pratique vers 17 h.'),
            const SizedBox(height: Spacing.sm),
            AmiinButton(
              label: 'Autoriser les notifications',
              fullWidth: true,
              onPressed: () => Navigator.pop(context, true),
            ),
            const SizedBox(height: Spacing.xs),
            Center(
              child: TextButton(
                onPressed: () => Navigator.pop(context, false),
                child: Text('Plus tard', style: TextStyle(color: ac.midTone)),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
