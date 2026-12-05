// ─── AmiinMapsSheet ──────────────────────────────────────────────────────────
// Feuille affichée au clic sur une adresse : itinéraire, fiche Google Maps,
// copie de l'adresse. Prévenir l'utilisateur qu'il quitte Amiin fait partie
// du contrat : l'itinéraire et la fiche ouvrent une application tierce.

import 'package:flutter/material.dart';
import '../theme/themes.dart';
import '../theme/spacing.dart';
import '../theme/typography.dart';
import '../services/maps_launcher.dart';
import 'toast.dart';

class AmiinMapsSheet {
  const AmiinMapsSheet._();

  static Future<void> show(BuildContext context, MapsPlace place) {
    return showModalBottomSheet(
      context: context,
      backgroundColor: context.ac.surface,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
      ),
      builder: (ctx) => SafeArea(
        child: Padding(
          padding: const EdgeInsets.fromLTRB(
              Spacing.xl, Spacing.lg, Spacing.xl, Spacing.md),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(place.name,
                  style: TextStyles.screenTitle(ctx).copyWith(fontSize: 16)),
              if (place.addressLine.isNotEmpty)
                Padding(
                  padding: const EdgeInsets.only(top: 2),
                  child: Text(place.addressLine, style: TextStyles.caption(ctx)),
                ),
              if (!place.hasCoordinates)
                Padding(
                  padding: const EdgeInsets.only(top: 6),
                  child: Text(
                      "Ce service n'a pas de coordonnées GPS dans l'annuaire : "
                      'Maps le cherchera par son nom.',
                      style: TextStyles.caption(ctx).copyWith(height: 1.35)),
                ),
              const SizedBox(height: Spacing.md),
              _Action(
                icon: Icons.directions_outlined,
                label: 'Itinéraire',
                subtitle: 'Trajet depuis votre position, dans Google Maps',
                onTap: () => _run(ctx, MapsLauncher.directions(place)),
              ),
              _Action(
                icon: Icons.place_outlined,
                label: 'Voir sur Google Maps',
                subtitle: 'Fiche du lieu : avis, horaires, photos',
                onTap: () => _run(ctx, MapsLauncher.place(place)),
              ),
              _Action(
                icon: Icons.copy_outlined,
                label: "Copier l'adresse",
                subtitle: 'Sans quitter Amiin',
                onTap: () async {
                  await MapsLauncher.copyAddress(place);
                  if (!ctx.mounted) return;
                  Navigator.pop(ctx);
                  AmiinToast.show(context, 'Adresse copiée');
                },
              ),
            ],
          ),
        ),
      ),
    );
  }

  static Future<void> _run(
      BuildContext sheetContext, Future<MapsLaunchResult> action) async {
    // On capture le messenger AVANT de fermer la feuille : son contexte est
    // démonté dès le pop.
    final messengerContext = Navigator.of(sheetContext).context;
    MapsLaunchResult result;
    try {
      result = await action;
    } catch (_) {
      result = MapsLaunchResult.noAppFound;
    }
    if (sheetContext.mounted) Navigator.pop(sheetContext);
    if (!messengerContext.mounted) return;
    switch (result) {
      case MapsLaunchResult.ok:
        return;
      case MapsLaunchResult.noAppFound:
        AmiinToast.show(messengerContext,
            "Aucune application de cartes n'a pu s'ouvrir");
      case MapsLaunchResult.nothingToOpen:
        AmiinToast.show(messengerContext,
            'Adresse trop imprécise pour être ouverte dans Maps');
    }
  }
}

class _Action extends StatelessWidget {
  const _Action({
    required this.icon,
    required this.label,
    required this.subtitle,
    required this.onTap,
  });

  final IconData icon;
  final String label;
  final String subtitle;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final accent = context.ac.infoAccent;
    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(RadiusAmiin.md),
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: 12, horizontal: 4),
        child: Row(
          children: [
            Icon(icon, size: 22, color: accent),
            const SizedBox(width: Spacing.md),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                mainAxisSize: MainAxisSize.min,
                children: [
                  Text(label,
                      style: TextStyles.body(context).copyWith(fontSize: 15)),
                  Text(subtitle, style: TextStyles.caption(context)),
                ],
              ),
            ),
            Icon(Icons.chevron_right, size: 20, color: context.ac.muted),
          ],
        ),
      ),
    );
  }
}
