// ─── SettingsNotificationsScreen ─────────────────────────────────────────────

import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../../theme/themes.dart';
import '../../theme/spacing.dart';
import '../../theme/typography.dart';
import '../../services/agenda_service.dart';
import '../../services/demarches_service.dart';
import '../../services/notification_service.dart';
import '../../services/settings_service.dart';
import '../../widgets/header.dart';
import '../../widgets/notification_prompt.dart';
import 'settings_widgets.dart';

class SettingsNotificationsScreen extends StatefulWidget {
  const SettingsNotificationsScreen({super.key});

  @override
  State<SettingsNotificationsScreen> createState() =>
      _SettingsNotificationsScreenState();
}

class _SettingsNotificationsScreenState extends State<SettingsNotificationsScreen>
    with WidgetsBindingObserver {
  /// Autorisation du système (null : inconnue, ex. navigateur).
  bool? _allowed;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    _refresh();
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    super.dispose();
  }

  // Retour des réglages du téléphone : l'état a pu changer.
  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed) _refresh();
  }

  Future<void> _refresh() async {
    final v = await notificationService.areEnabled();
    if (mounted) setState(() => _allowed = v);
  }

  Future<void> _authorize() async {
    await requestNotificationPermission();
    await _refresh();
  }

  @override
  Widget build(BuildContext context) {
    final settings = context.watch<SettingsService>();
    final enabled = settings.notifMaster;

    return Scaffold(
      backgroundColor: context.ac.page,
      body: SafeArea(
        child: Column(
          children: [
            const AmiinHeader(title: 'Notifications', back: true),
            Expanded(
              child: SingleChildScrollView(
                padding: const EdgeInsets.all(Spacing.xl),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const SizedBox(height: Spacing.sm),

                    if (_allowed == false) ...[
                      _DeniedBanner(onAuthorize: _authorize),
                      const SizedBox(height: Spacing.lg),
                    ],

                    // ── Maître ────────────────────────────────────────────
                    SettingCard(children: [
                      SettingRow(
                        icon: Icons.notifications_active_outlined,
                        label: 'Activer les notifications',
                        subtitle: 'Contrôle général de toutes les alertes',
                        toggle: true,
                        toggleValue: enabled,
                        onToggle: (v) {
                          settingsService.notifMaster = v;
                          if (v) {
                            agendaService.rescheduleAllReminders();
                            demarchesService.rescheduleAllFollowUps();
                          } else {
                            agendaService.cancelAllReminders();
                            demarchesService.cancelAllFollowUps();
                          }
                          // Résumé et conseil : reprogrammés via settingsService.
                        },
                      ),
                    ]),

                    // ── Rappels ───────────────────────────────────────────
                    const SettingsSection('Rappels'),
                    Opacity(
                      opacity: enabled ? 1.0 : 0.4,
                      child: SettingCard(children: [
                        SettingRow(
                          icon: Icons.calendar_today_outlined,
                          label: 'Rappels agenda',
                          subtitle: 'Avant vos rendez-vous (30 min par défaut)',
                          toggle: true,
                          toggleValue: enabled && settings.notifAgenda,
                          onToggle: enabled
                              ? (v) {
                                  settingsService.notifAgenda = v;
                                  v
                                      ? agendaService.rescheduleAllReminders()
                                      : agendaService.cancelAllReminders();
                                }
                              : null,
                        ),
                        SettingRow(
                          icon: Icons.assignment_outlined,
                          label: 'Rappels de démarches',
                          subtitle: 'Vos rappels d\'étapes et une relance après 3 jours sans progrès',
                          toggle: true,
                          toggleValue: enabled && settings.notifDemarches,
                          onToggle: enabled
                              ? (v) {
                                  settingsService.notifDemarches = v;
                                  v
                                      ? demarchesService.rescheduleAllFollowUps()
                                      : demarchesService.cancelAllFollowUps();
                                }
                              : null,
                        ),
                      ]),
                    ),

                    // ── Quotidien ─────────────────────────────────────────
                    const SettingsSection('Chaque jour'),
                    Opacity(
                      opacity: enabled ? 1.0 : 0.4,
                      child: SettingCard(children: [
                        SettingRow(
                          icon: Icons.wb_sunny_outlined,
                          label: 'Résumé du matin',
                          subtitle: 'À 7 h : vos rendez-vous du jour et démarches en cours',
                          toggle: true,
                          toggleValue: enabled && settings.notifMorningBrief,
                          onToggle: enabled
                              ? (v) => settingsService.notifMorningBrief = v
                              : null,
                        ),
                        SettingRow(
                          icon: Icons.lightbulb_outline,
                          label: 'Conseil du jour',
                          subtitle: 'Vers 17 h : une astuce pour profiter d\'Amiin',
                          toggle: true,
                          toggleValue: enabled && settings.notifDailyTip,
                          onToggle: enabled
                              ? (v) => settingsService.notifDailyTip = v
                              : null,
                        ),
                      ]),
                    ),

                    const SizedBox(height: Spacing.xxxl),
                  ],
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// Notifications refusées au niveau du téléphone : aucun réglage ci-dessous
/// n'a d'effet tant qu'elles ne sont pas autorisées.
class _DeniedBanner extends StatelessWidget {
  const _DeniedBanner({required this.onAuthorize});

  final VoidCallback onAuthorize;

  @override
  Widget build(BuildContext context) {
    final ac = context.ac;
    return Container(
      padding: const EdgeInsets.all(Spacing.lg),
      decoration: BoxDecoration(
        color: ac.alertColorLight,
        borderRadius: BorderRadius.circular(RadiusAmiin.lg),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Icon(Icons.notifications_off_outlined, size: 20, color: ac.alertColor),
              const SizedBox(width: Spacing.sm),
              Expanded(
                child: Text(
                  'Notifications bloquées sur ce téléphone',
                  style: TextStyles.cardTitle(context),
                ),
              ),
            ],
          ),
          const SizedBox(height: Spacing.xs),
          Text(
            'Vous ne recevrez ni rappels ni résumé tant qu\'Amiin n\'est pas autorisé à vous prévenir.',
            style: TextStyles.bodyMuted(context),
          ),
          const SizedBox(height: Spacing.sm),
          Align(
            alignment: Alignment.centerRight,
            child: FilledButton(
              style: FilledButton.styleFrom(
                backgroundColor: ac.alertColor,
                foregroundColor: ac.onAccent,
              ),
              onPressed: onAuthorize,
              child: const Text('Autoriser'),
            ),
          ),
        ],
      ),
    );
  }
}
