/// Tokens visuais e tema claro (branco e verde escuro) do Carga App.
library;

import 'package:material_ui/material_ui.dart';

/// Paleta oficial do Carga App em modo claro.
abstract final class CargaColors {
  static const Color background = Color(0xFFFFFFFF);
  static const Color surfaceSubtle = Color(0xFFF5F7F5);
  static const Color surfaceSoft = Color(0xFFECF2EE);

  static const Color primary = Color(0xFF0F3D2E);
  static const Color secondary = Color(0xFF196146);
  static const Color accentSoft = Color(0xFFE8F2EC);

  static const Color ink = Color(0xFF0E1A15);
  static const Color inkMuted = Color(0xFF4E6158);
  static const Color border = Color(0xFFDCE5DF);

  static const Color positive = Color(0xFF14532D);
  static const Color positiveBg = Color(0xFFE8F2EC);
  static const Color positiveBorder = Color(0xFFC5DDD0);

  static const Color warning = Color(0xFF9A5B13);
  static const Color warningBg = Color(0xFFFEF6EA);
  static const Color warningBorder = Color(0xFFEBD4B3);

  static const Color danger = Color(0xFFB42318);
  static const Color dangerBg = Color(0xFFFDF2F2);
  static const Color dangerBorder = Color(0xFFF3CBC7);
}

/// Estilos tipográficos reutilizáveis com suporte a algarismos tabulares.
abstract final class CargaTextStyles {
  static const List<FontFeature> tabularFeatures = [
    FontFeature.tabularFigures(),
  ];

  static TextStyle tabular(TextStyle base) =>
      base.copyWith(fontFeatures: tabularFeatures);

  static const TextStyle pageTitle = TextStyle(
    fontSize: 20,
    fontWeight: FontWeight.w700,
    color: CargaColors.ink,
    letterSpacing: -0.3,
    height: 1.2,
  );

  static const TextStyle sectionTitle = TextStyle(
    fontSize: 16,
    fontWeight: FontWeight.w600,
    color: CargaColors.ink,
    letterSpacing: -0.2,
    height: 1.3,
  );

  static const TextStyle cardTitle = TextStyle(
    fontSize: 15,
    fontWeight: FontWeight.w600,
    color: CargaColors.ink,
    height: 1.3,
  );

  static const TextStyle body = TextStyle(
    fontSize: 14,
    fontWeight: FontWeight.w400,
    color: CargaColors.ink,
    height: 1.4,
  );

  static const TextStyle bodyMuted = TextStyle(
    fontSize: 13,
    fontWeight: FontWeight.w400,
    color: CargaColors.inkMuted,
    height: 1.35,
  );

  static const TextStyle label = TextStyle(
    fontSize: 12,
    fontWeight: FontWeight.w500,
    color: CargaColors.inkMuted,
    height: 1.3,
  );

  static const TextStyle metricHero = TextStyle(
    fontSize: 26,
    fontWeight: FontWeight.w700,
    color: CargaColors.ink,
    letterSpacing: -0.5,
    height: 1.15,
    fontFeatures: tabularFeatures,
  );

  static const TextStyle metricMedium = TextStyle(
    fontSize: 18,
    fontWeight: FontWeight.w700,
    color: CargaColors.ink,
    letterSpacing: -0.3,
    height: 1.2,
    fontFeatures: tabularFeatures,
  );

  static const TextStyle metricSmall = TextStyle(
    fontSize: 14,
    fontWeight: FontWeight.w600,
    color: CargaColors.ink,
    height: 1.25,
    fontFeatures: tabularFeatures,
  );
}

/// Constrói o [ThemeData] claro do Carga App sem sombras difusas ou tons roxos.
ThemeData buildCargaTheme() {
  const colorScheme = ColorScheme(
    brightness: Brightness.light,
    primary: CargaColors.primary,
    onPrimary: Color(0xFFFFFFFF),
    primaryContainer: CargaColors.accentSoft,
    onPrimaryContainer: CargaColors.primary,
    secondary: CargaColors.secondary,
    onSecondary: Color(0xFFFFFFFF),
    secondaryContainer: CargaColors.surfaceSoft,
    onSecondaryContainer: CargaColors.ink,
    tertiary: CargaColors.secondary,
    onTertiary: Color(0xFFFFFFFF),
    tertiaryContainer: CargaColors.surfaceSoft,
    onTertiaryContainer: CargaColors.ink,
    error: CargaColors.danger,
    onError: Color(0xFFFFFFFF),
    errorContainer: CargaColors.dangerBg,
    onErrorContainer: CargaColors.danger,
    surface: CargaColors.background,
    onSurface: CargaColors.ink,
    surfaceContainerHighest: CargaColors.surfaceSoft,
    surfaceContainerHigh: CargaColors.surfaceSubtle,
    surfaceContainerLow: CargaColors.surfaceSubtle,
    surfaceContainerLowest: CargaColors.background,
    onSurfaceVariant: CargaColors.inkMuted,
    outline: CargaColors.border,
    outlineVariant: CargaColors.border,
    shadow: Colors.transparent,
    scrim: Color(0x660E1A15),
    inverseSurface: CargaColors.primary,
    onInverseSurface: Color(0xFFFFFFFF),
    inversePrimary: CargaColors.accentSoft,
  );

  return ThemeData(
    useMaterial3: true,
    colorScheme: colorScheme,
    scaffoldBackgroundColor: CargaColors.background,
    canvasColor: CargaColors.background,
    dividerColor: CargaColors.border,
    dividerTheme: const DividerThemeData(
      color: CargaColors.border,
      thickness: 1,
      space: 1,
    ),
    appBarTheme: const AppBarTheme(
      backgroundColor: CargaColors.background,
      foregroundColor: CargaColors.ink,
      surfaceTintColor: Colors.transparent,
      elevation: 0,
      scrolledUnderElevation: 0,
      centerTitle: false,
      titleTextStyle: CargaTextStyles.pageTitle,
      shape: Border(
        bottom: BorderSide(color: CargaColors.border, width: 1),
      ),
    ),
    navigationBarTheme: NavigationBarThemeData(
      height: 68,
      backgroundColor: CargaColors.background,
      surfaceTintColor: Colors.transparent,
      elevation: 0,
      indicatorColor: CargaColors.accentSoft,
      iconTheme: WidgetStateProperty.resolveWith((states) {
        final selected = states.contains(WidgetState.selected);
        return IconThemeData(
          size: 22,
          color: selected ? CargaColors.primary : CargaColors.inkMuted,
        );
      }),
      labelTextStyle: WidgetStateProperty.resolveWith((states) {
        final selected = states.contains(WidgetState.selected);
        return TextStyle(
          fontSize: 12,
          fontWeight: selected ? FontWeight.w600 : FontWeight.w500,
          color: selected ? CargaColors.primary : CargaColors.inkMuted,
        );
      }),
    ),
    cardTheme: CardThemeData(
      color: CargaColors.background,
      surfaceTintColor: Colors.transparent,
      elevation: 0,
      margin: EdgeInsets.zero,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(12),
        side: const BorderSide(color: CargaColors.border, width: 1),
      ),
    ),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        backgroundColor: CargaColors.primary,
        foregroundColor: Colors.white,
        disabledBackgroundColor: CargaColors.surfaceSoft,
        disabledForegroundColor: CargaColors.inkMuted,
        elevation: 0,
        minimumSize: const Size(48, 48),
        padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 12),
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(10),
        ),
        textStyle: const TextStyle(
          fontSize: 14,
          fontWeight: FontWeight.w600,
        ),
      ),
    ),
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: OutlinedButton.styleFrom(
        foregroundColor: CargaColors.primary,
        backgroundColor: CargaColors.background,
        elevation: 0,
        minimumSize: const Size(48, 48),
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
        side: const BorderSide(color: CargaColors.border, width: 1),
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(10),
        ),
        textStyle: const TextStyle(
          fontSize: 14,
          fontWeight: FontWeight.w600,
        ),
      ),
    ),
    textButtonTheme: TextButtonThemeData(
      style: TextButton.styleFrom(
        foregroundColor: CargaColors.secondary,
        minimumSize: const Size(48, 48),
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(10),
        ),
        textStyle: const TextStyle(
          fontSize: 14,
          fontWeight: FontWeight.w600,
        ),
      ),
    ),
    iconButtonTheme: IconButtonThemeData(
      style: IconButton.styleFrom(
        minimumSize: const Size(48, 48),
        foregroundColor: CargaColors.ink,
      ),
    ),
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: CargaColors.background,
      contentPadding: const EdgeInsets.symmetric(horizontal: 14, vertical: 14),
      labelStyle: const TextStyle(
        fontSize: 13,
        color: CargaColors.inkMuted,
        fontWeight: FontWeight.w500,
      ),
      hintStyle: const TextStyle(
        fontSize: 14,
        color: CargaColors.inkMuted,
      ),
      border: OutlineInputBorder(
        borderRadius: BorderRadius.circular(10),
        borderSide: const BorderSide(color: CargaColors.border, width: 1),
      ),
      enabledBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(10),
        borderSide: const BorderSide(color: CargaColors.border, width: 1),
      ),
      focusedBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(10),
        borderSide: const BorderSide(color: CargaColors.primary, width: 1.5),
      ),
      errorBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(10),
        borderSide: const BorderSide(color: CargaColors.danger, width: 1),
      ),
      focusedErrorBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(10),
        borderSide: const BorderSide(color: CargaColors.danger, width: 1.5),
      ),
    ),
    bottomSheetTheme: const BottomSheetThemeData(
      backgroundColor: CargaColors.background,
      surfaceTintColor: Colors.transparent,
      elevation: 0,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(16)),
        side: BorderSide(color: CargaColors.border, width: 1),
      ),
    ),
    snackBarTheme: SnackBarThemeData(
      backgroundColor: CargaColors.primary,
      contentTextStyle: const TextStyle(
        color: Colors.white,
        fontSize: 14,
        fontWeight: FontWeight.w500,
      ),
      behavior: SnackBarBehavior.floating,
      elevation: 0,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(10),
      ),
    ),
  );
}
