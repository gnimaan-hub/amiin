// â”€â”€â”€ ServiceDetailScreen â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

import 'package:flutter/material.dart';
import '../../widgets/amiin_svg_icons.dart';
import '../../widgets/horizon_line.dart';
import '../../widgets/toast.dart';
import 'package:flutter_svg/flutter_svg.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../theme/themes.dart';
import '../../theme/spacing.dart';
import '../../theme/typography.dart';
import '../../widgets/header.dart';
import '../../widgets/card.dart';
import '../../services/annuaire_service.dart';
import '../../services/maps_launcher.dart';
import '../../widgets/maps_sheet.dart';
import '../../tutorial/tutorial_anchor.dart';

class ServiceDetailScreen extends StatefulWidget {
  final String serviceId;
  const ServiceDetailScreen({super.key, required this.serviceId});

  @override
  State<ServiceDetailScreen> createState() => _ServiceDetailScreenState();
}

class _ServiceDetailScreenState extends State<ServiceDetailScreen> {
  AmiinService? _service;
  bool _loading = true;
  bool _isFavorite = false;

  @override
  void initState() {
    super.initState();
    _loadService();
  }

  Future<void> _loadService() async {
    try {
      final s = await annuaireService.getService(widget.serviceId);
      if (!mounted) return;
      setState(() {
        _service = s;
        _isFavorite = s.isFavorite ?? false;
        _loading = false;
      });
    } catch (e) {
      if (!mounted) return;
      AmiinToast.show(context, 'Impossible de charger le service');
      setState(() => _loading = false);
    }
  }

  Future<void> _toggleFavorite() async {
    if (_service == null) return;
    final newFavorite = !_isFavorite;
    setState(() => _isFavorite = newFavorite);
    await annuaireService.toggleFavorite(_service!.id, newFavorite);
  }

  Future<void> _launchUrl(String url) async {
    final uri = Uri.parse(url);
    if (await canLaunchUrl(uri)) {
      await launchUrl(uri);
      if (!mounted) return;
    } else {
      if (!mounted) return;
      AmiinToast.show(context, 'Impossible d’ouvrir le lien');
    }
  }

  @override
  Widget build(BuildContext context) {
    if (_loading) {
      return Scaffold(body: Center(child: CircularProgressIndicator(color: context.ac.infoAccent)));
    }
    if (_service == null) return const SizedBox();

    final s = _service!;

    return Scaffold(
      backgroundColor: context.ac.page,
      body: SafeArea(
        child: Column(
          children: [
            AmiinHeader(
              mode: AmiinMode.info,
              title: 'Service',
              back: true,
              rightAction: IconButton(
                icon: SvgPicture.string(
                  AmiinSvgIcons.heart,
                  width: 22,
                  height: 22,
                  colorFilter: ColorFilter.mode(
                    _isFavorite ? context.ac.infoAccent : context.ac.infoAccent.withValues(alpha: 0.4),
                    BlendMode.srcIn,
                  ),
                ),
                onPressed: _toggleFavorite,
              ),
            ),
            Expanded(
              child: SingleChildScrollView(
                padding: const EdgeInsets.all(Spacing.xl),
                child: Column(
                  // stretch : toutes les cartes prennent la largeur de l'écran.
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Text(s.name, style: TextStyles.cardTitle(context).copyWith(fontSize: 24, fontFamily: FontFamily.geo)),
                    const SizedBox(height: 4),
                    Wrap(
                      spacing: 6,
                      runSpacing: 4,
                      children: [
                        if (s.sousCategorie.isNotEmpty)
                          _tagChip(s.sousCategorie, context.ac.infoAccent),
                        if (s.quartier.isNotEmpty)
                          _tagChip(s.quartier, context.ac.infoAccent),
                        if (s.ministry != null)
                          _tagChip(s.ministry!, context.ac.muted),
                      ],
                    ),
                    const SizedBox(height: Spacing.md),
                    AmiinCard(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text('Contact', style: TextStyles.cardTitle(context).copyWith(fontSize: 10, color: context.ac.muted, letterSpacing: 1.2, fontFamily: FontFamily.geoBold)),
                          const SizedBox(height: 8),
                          if (s.phone != null) ...[
                            _contactRow('📞', s.phone!, () => _launchUrl('tel:${s.phone}')),
                            const SizedBox(height: Spacing.sm),
                          ],
                          if (s.email != null) ...[
                            _contactRow('✉️', s.email!, () => _launchUrl('mailto:${s.email}')),
                            const SizedBox(height: Spacing.sm),
                          ],
                          if (s.website != null) ...[
                            _contactRow('🌐', s.website!, () => _launchUrl(s.website!)),
                          ],
                        ],
                      ),
                    ),
                    const SizedBox(height: Spacing.md),
                    TutorialAnchor(
                      id: 'service.address',
                      child: AmiinCard(
                      padding: EdgeInsets.zero,
                      child: InkWell(
                        onTap: () => AmiinMapsSheet.show(context, _place(s)),
                        borderRadius: BorderRadius.circular(RadiusAmiin.lg),
                        child: Padding(
                          padding: const EdgeInsets.all(Spacing.lg),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text('Adresse', style: TextStyles.cardTitle(context).copyWith(fontSize: 10, color: context.ac.muted, letterSpacing: 1.2, fontFamily: FontFamily.geoBold)),
                              const SizedBox(height: 8),
                              Row(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Expanded(
                                    child: Text(
                                      _place(s).addressLine.isEmpty
                                          ? 'Adresse non renseignée'
                                          : _place(s).addressLine,
                                      style: TextStyles.body(context).copyWith(color: context.ac.midTone),
                                    ),
                                  ),
                                  const SizedBox(width: Spacing.sm),
                                  Icon(Icons.directions_outlined, size: 20, color: context.ac.infoAccent),
                                ],
                              ),
                              const SizedBox(height: 6),
                              Text(
                                "Appuyez pour l’itinéraire ou la fiche Google Maps",
                                style: TextStyles.caption(context).copyWith(color: context.ac.infoAccent),
                              ),
                            ],
                          ),
                        ),
                      ),
                    ),
                    ),
                    if (s.hours != null && s.hours!.isNotEmpty) ...[
                      const SizedBox(height: Spacing.md),
                      AmiinCard(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text('Horaires', style: TextStyles.cardTitle(context).copyWith(fontSize: 10, color: context.ac.muted, letterSpacing: 1.2, fontFamily: FontFamily.geoBold)),
                            const SizedBox(height: 8),
                            Text(s.hours!, style: TextStyles.body(context).copyWith(color: context.ac.midTone)),
                          ],
                        ),
                      ),
                    ],
                    if (s.description != null) ...[
                      const SizedBox(height: Spacing.md),
                      AmiinCard(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text('À propos', style: TextStyles.cardTitle(context).copyWith(fontSize: 10, color: context.ac.muted, letterSpacing: 1.2, fontFamily: FontFamily.geoBold)),
                            const SizedBox(height: 8),
                            Text(s.description!, style: TextStyles.body(context).copyWith(color: context.ac.midTone)),
                          ],
                        ),
                      ),
                    ],
                  ],
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }

  /// Lieu passé à Google Maps. Le nom du service est ce qui ouvre la fiche
  /// Google (avis, horaires) ; les coordonnées, quand l'annuaire les a,
  /// garantissent le bon point d'arrivée pour l'itinéraire.
  MapsPlace _place(AmiinService s) => MapsPlace(
        name: s.name,
        street: s.address.street,
        district: s.address.district,
        city: s.address.city,
        lat: s.address.coordinates?['lat'],
        lng: s.address.coordinates?['lng'],
      );

  Widget _contactRow(String icon, String text, VoidCallback onTap) {
    return GestureDetector(
      onTap: onTap,
      child: Row(
        children: [
          Text(icon, style: const TextStyle(fontSize: 15)),
          const SizedBox(width: Spacing.sm),
          Expanded(child: Text(text, style: TextStyles.body(context).copyWith(color: context.ac.infoAccent))),
        ],
      ),
    );
  }

  Widget _tagChip(String label, Color color) => Container(
        padding: const EdgeInsets.symmetric(horizontal: Spacing.sm, vertical: 3),
        decoration: BoxDecoration(
          color: color.withValues(alpha: 0.1),
          borderRadius: BorderRadius.circular(RadiusAmiin.xl),
          border: Border.all(color: color.withValues(alpha: 0.3)),
        ),
        child: Text(label, style: TextStyles.cardTitle(context).copyWith(fontSize: 11, color: color)),
      );

}
