import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:provider/provider.dart';
import 'navigation/app_router.dart';
import 'services/auth_service.dart';
import 'services/bootstrap.dart';
import 'services/notification_service.dart';
import 'services/chat_controller.dart';
import 'services/settings_service.dart';
import 'theme/themes.dart';
import 'tutorial/tutorial_overlay.dart';

/// Notification touchée, app ouverte : on va à l'écran concerné si l'app est
/// prête (compte connecté, accueil passé). Sinon la route attend, et
/// l'accueil l'ouvre dès qu'il s'affiche (voir HomeScreen).
bool _openFromNotification(String route) {
  if (!route.startsWith('/')) return true; // charge utile inconnue : ignorée
  if (!isBootstrapped || !authService.isLoggedIn) return false;
  String loc;
  try {
    loc = appRouter.routerDelegate.currentConfiguration.uri.path;
  } catch (_) {
    return false;
  }
  if (loc.isEmpty || loc == '/splash' || loc == '/verify-email') return false;
  appRouter.go(route);
  return true;
}

class MyApp extends StatelessWidget {
  const MyApp({super.key});

  @override
  Widget build(BuildContext context) {
    notificationService.onOpenRoute = _openFromNotification;
    return MultiProvider(
      providers: [
        ChangeNotifierProvider(create: (_) => ChatController()),
        ChangeNotifierProvider.value(value: settingsService),
        ChangeNotifierProvider.value(value: authService),
      ],
      child: Consumer<SettingsService>(
        builder: (context, settings, _) {
          final variant = AmiinThemeVariantExt.fromId(settings.themeVariant);
          return MaterialApp.router(
            title: 'Amiin',
            // Interface en français uniquement pour l'instant (l'anglais est
            // annoncé « Bientôt » dans Réglages › Langue).
            locale: const Locale('fr'),
            supportedLocales: const [Locale('fr'), Locale('en'), Locale('ar')],
            localizationsDelegates: GlobalMaterialLocalizations.delegates,
            // Un seul thème par variante — chaque variante porte sa propre
            // brightness (nuit = dark, les trois autres = light).
            theme: AmiinThemes.forVariant(variant, settings.font),
            routerConfig: appRouter,
            builder: (context, child) {
              final mq = MediaQuery.of(context);
              return MediaQuery(
                data: mq.copyWith(
                  textScaler: TextScaler.linear(settings.textScale),
                  // Réglage « Animations réduites » (ou réglage d'accessibilité
                  // du téléphone) : les widgets qui lisent disableAnimations
                  // coupent leurs mouvements.
                  disableAnimations:
                      mq.disableAnimations || settings.animations != 'full',
                ),
                // Le didacticiel flotte au-dessus de tous les écrans.
                child: TutorialOverlay(child: child!),
              );
            },
          );
        },
      ),
    );
  }
}
