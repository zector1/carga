/// Tokens visuais e temas claro/escuro ("Papel de Feira + CEASA de Madrugada") do Carga App.
library;

import 'package:material_ui/material_ui.dart';

/// Paleta dinâmica do Carga App para suporte nativo a modo claro e noturno.
@immutable
class CargaPalette extends ThemeExtension<CargaPalette> {
  final Color ground;
  final Color paper;
  final Color surfaceSubtle;
  final Color surfaceSoft;
  final Color primary;
  final Color ink;
  final Color secondary;
  final Color accent;
  final Color onAccent;
  final Color accentSoft;
  final Color inkMuted;
  final Color border;
  final Color borderSoft;
  final Color inputBorder;
  final Color positive;
  final Color positiveBg;
  final Color positiveBorder;
  final Color warning;
  final Color fiadoBar;
  final Color warningBg;
  final Color warningBorder;
  final Color neutral;
  final Color neutralDark;
  final Color neutralBg;
  final Color danger;
  final Color dangerBg;
  final Color dangerBorder;
  final Color hairlineInk;
  final Color barBorder;

  const CargaPalette({
    required this.ground,
    required this.paper,
    required this.surfaceSubtle,
    required this.surfaceSoft,
    required this.primary,
    required this.ink,
    required this.secondary,
    required this.accent,
    required this.onAccent,
    required this.accentSoft,
    required this.inkMuted,
    required this.border,
    required this.borderSoft,
    required this.inputBorder,
    required this.positive,
    required this.positiveBg,
    required this.positiveBorder,
    required this.warning,
    required this.fiadoBar,
    required this.warningBg,
    required this.warningBorder,
    required this.neutral,
    required this.neutralDark,
    required this.neutralBg,
    required this.danger,
    required this.dangerBg,
    required this.dangerBorder,
    required this.hairlineInk,
    required this.barBorder,
  });

  Color get background => ground;

  static const CargaPalette light = CargaPalette(
    ground: CargaColors.ground,
    paper: CargaColors.paper,
    surfaceSubtle: CargaColors.surfaceSubtle,
    surfaceSoft: CargaColors.surfaceSoft,
    primary: CargaColors.primary,
    ink: CargaColors.ink,
    secondary: CargaColors.secondary,
    accent: CargaColors.accent,
    onAccent: CargaColors.onAccent,
    accentSoft: CargaColors.accentSoft,
    inkMuted: CargaColors.inkMuted,
    border: CargaColors.border,
    borderSoft: CargaColors.borderSoft,
    inputBorder: CargaColors.inputBorder,
    positive: CargaColors.positive,
    positiveBg: CargaColors.positiveBg,
    positiveBorder: CargaColors.positiveBorder,
    warning: CargaColors.warning,
    fiadoBar: CargaColors.fiadoBar,
    warningBg: CargaColors.warningBg,
    warningBorder: CargaColors.warningBorder,
    neutral: CargaColors.neutral,
    neutralDark: CargaColors.neutralDark,
    neutralBg: CargaColors.neutralBg,
    danger: CargaColors.danger,
    dangerBg: CargaColors.dangerBg,
    dangerBorder: CargaColors.dangerBorder,
    hairlineInk: Color(0x380F3D2E),
    barBorder: Color(0x400F3D2E),
  );

  static const CargaPalette dark = CargaPalette(
    ground: Color(0xFF0B1A14),
    paper: Color(0xFF12271F),
    surfaceSubtle: Color(0xFF173127),
    surfaceSoft: Color(0xFF152D24),
    primary: Color(0xFFF4EFE4),
    ink: Color(0xFFF4EFE4),
    secondary: Color(0xFF6EE7B7),
    accent: Color(0xFFF28C28),
    onAccent: Color(0xFF192F27),
    accentSoft: Color(0xFF1B382D),
    inkMuted: Color(0xFFA8BCB2),
    border: Color(0xFF27473B),
    borderSoft: Color(0xFF203B31),
    inputBorder: Color(0xFF335C4D),
    positive: Color(0xFF4ADE80),
    positiveBg: Color(0xFF133325),
    positiveBorder: Color(0xFF245B41),
    warning: Color(0xFFFBBF24),
    fiadoBar: Color(0xFFF59E0B),
    warningBg: Color(0xFF2C2210),
    warningBorder: Color(0xFF6B4E1B),
    neutral: Color(0xFF9CA3AF),
    neutralDark: Color(0xFFD1D5DB),
    neutralBg: Color(0x269CA3AF),
    danger: Color(0xFFF87171),
    dangerBg: Color(0xFF331717),
    dangerBorder: Color(0xFF722B2B),
    hairlineInk: Color(0x47A8BCB2),
    barBorder: Color(0x52A8BCB2),
  );

  @override
  CargaPalette copyWith({
    Color? ground,
    Color? paper,
    Color? surfaceSubtle,
    Color? surfaceSoft,
    Color? primary,
    Color? ink,
    Color? secondary,
    Color? accent,
    Color? onAccent,
    Color? accentSoft,
    Color? inkMuted,
    Color? border,
    Color? borderSoft,
    Color? inputBorder,
    Color? positive,
    Color? positiveBg,
    Color? positiveBorder,
    Color? warning,
    Color? fiadoBar,
    Color? warningBg,
    Color? warningBorder,
    Color? neutral,
    Color? neutralDark,
    Color? neutralBg,
    Color? danger,
    Color? dangerBg,
    Color? dangerBorder,
    Color? hairlineInk,
    Color? barBorder,
  }) {
    return CargaPalette(
      ground: ground ?? this.ground,
      paper: paper ?? this.paper,
      surfaceSubtle: surfaceSubtle ?? this.surfaceSubtle,
      surfaceSoft: surfaceSoft ?? this.surfaceSoft,
      primary: primary ?? this.primary,
      ink: ink ?? this.ink,
      secondary: secondary ?? this.secondary,
      accent: accent ?? this.accent,
      onAccent: onAccent ?? this.onAccent,
      accentSoft: accentSoft ?? this.accentSoft,
      inkMuted: inkMuted ?? this.inkMuted,
      border: border ?? this.border,
      borderSoft: borderSoft ?? this.borderSoft,
      inputBorder: inputBorder ?? this.inputBorder,
      positive: positive ?? this.positive,
      positiveBg: positiveBg ?? this.positiveBg,
      positiveBorder: positiveBorder ?? this.positiveBorder,
      warning: warning ?? this.warning,
      fiadoBar: fiadoBar ?? this.fiadoBar,
      warningBg: warningBg ?? this.warningBg,
      warningBorder: warningBorder ?? this.warningBorder,
      neutral: neutral ?? this.neutral,
      neutralDark: neutralDark ?? this.neutralDark,
      neutralBg: neutralBg ?? this.neutralBg,
      danger: danger ?? this.danger,
      dangerBg: dangerBg ?? this.dangerBg,
      dangerBorder: dangerBorder ?? this.dangerBorder,
      hairlineInk: hairlineInk ?? this.hairlineInk,
      barBorder: barBorder ?? this.barBorder,
    );
  }

  @override
  CargaPalette lerp(covariant ThemeExtension<CargaPalette>? other, double t) {
    if (other is! CargaPalette) return this;
    return CargaPalette(
      ground: Color.lerp(ground, other.ground, t)!,
      paper: Color.lerp(paper, other.paper, t)!,
      surfaceSubtle: Color.lerp(surfaceSubtle, other.surfaceSubtle, t)!,
      surfaceSoft: Color.lerp(surfaceSoft, other.surfaceSoft, t)!,
      primary: Color.lerp(primary, other.primary, t)!,
      ink: Color.lerp(ink, other.ink, t)!,
      secondary: Color.lerp(secondary, other.secondary, t)!,
      accent: Color.lerp(accent, other.accent, t)!,
      onAccent: Color.lerp(onAccent, other.onAccent, t)!,
      accentSoft: Color.lerp(accentSoft, other.accentSoft, t)!,
      inkMuted: Color.lerp(inkMuted, other.inkMuted, t)!,
      border: Color.lerp(border, other.border, t)!,
      borderSoft: Color.lerp(borderSoft, other.borderSoft, t)!,
      inputBorder: Color.lerp(inputBorder, other.inputBorder, t)!,
      positive: Color.lerp(positive, other.positive, t)!,
      positiveBg: Color.lerp(positiveBg, other.positiveBg, t)!,
      positiveBorder: Color.lerp(positiveBorder, other.positiveBorder, t)!,
      warning: Color.lerp(warning, other.warning, t)!,
      fiadoBar: Color.lerp(fiadoBar, other.fiadoBar, t)!,
      warningBg: Color.lerp(warningBg, other.warningBg, t)!,
      warningBorder: Color.lerp(warningBorder, other.warningBorder, t)!,
      neutral: Color.lerp(neutral, other.neutral, t)!,
      neutralDark: Color.lerp(neutralDark, other.neutralDark, t)!,
      neutralBg: Color.lerp(neutralBg, other.neutralBg, t)!,
      danger: Color.lerp(danger, other.danger, t)!,
      dangerBg: Color.lerp(dangerBg, other.dangerBg, t)!,
      dangerBorder: Color.lerp(dangerBorder, other.dangerBorder, t)!,
      hairlineInk: Color.lerp(hairlineInk, other.hairlineInk, t)!,
      barBorder: Color.lerp(barBorder, other.barBorder, t)!,
    );
  }
}

/// Paleta oficial do Carga App em modo claro + resolvedor contextual [of].
abstract final class CargaColors {
  /// Resolve a paleta ativa (claro ou escuro) a partir do [BuildContext].
  static CargaPalette of(BuildContext context) =>
      Theme.of(context).extension<CargaPalette>() ?? CargaPalette.light;

  /// Fundo quente de papel kraft/feira (`color/ground`).
  static const Color ground = Color(0xFFF6F1E7);

  /// Alias de compatibilidade para o fundo principal das telas.
  static const Color background = ground;

  /// Superfície de papel para cartões, campos, barras e folhas (`color/paper`).
  static const Color paper = Color(0xFFFFFBF2);

  /// Superfícies sutis de contraste interno sobre o papel.
  static const Color surfaceSubtle = Color(0xFFEEE8DC);
  static const Color surfaceSoft = Color(0xFFF1ECE1);

  /// Tinta principal verde-floresta (`color/ink`).
  static const Color primary = Color(0xFF0F3D2E);
  static const Color ink = Color(0xFF0F3D2E);
  static const Color secondary = Color(0xFF196146);

  /// Cor de destaque laranja-abacaxi (`color/accent`) usada em ação primária e progresso.
  static const Color accent = Color(0xFFF28C28);
  static const Color onAccent = Color(0xFF192F27);
  static const Color accentSoft = Color(0xFFECE6D9);

  /// Texto secundário e divisórias (`color/text-muted` / `--line`).
  static const Color inkMuted = Color(0xFF4E6158);
  static const Color border = Color(0xFFC9C2B5);
  static const Color borderSoft = Color(0xFFD7D0C4);
  static const Color inputBorder = Color(0xFFADA597);

  /// Status semânticos sem repetição:
  /// Verde = pago / recebido / lucro (`color/status-paid`).
  static const Color positive = Color(0xFF14532D);
  static const Color positiveBg = Color(0xFFEAF2EC);
  static const Color positiveBorder = Color(0xFFB7D2C0);

  /// Âmbar = fiado / a receber (`color/status-fiado`).
  static const Color warning = Color(0xFF916014);
  static const Color fiadoBar = Color(0xFFB7791F);
  static const Color warningBg = Color(0xFFFCF3E3);
  static const Color warningBorder = Color(0xFFD9B67A);

  /// Neutro = investido / viagem aberta sem vendas / offline discreto (`color/status-neutral`).
  static const Color neutral = Color(0xFF6B7280);
  static const Color neutralDark = Color(0xFF59616D);
  static const Color neutralBg = Color(0x146B7280);

  /// Vermelho = apenas prejuízo real (`color/status-loss`).
  static const Color danger = Color(0xFFB42318);
  static const Color dangerBg = Color(0xFFFCECEB);
  static const Color dangerBorder = Color(0xFFE7B8B4);
}

/// Raios retos inspirados em etiquetas e notas de balcão.
abstract final class CargaRadii {
  static const double sm = 4.0;
  static const double md = 6.0;
}

/// Conjunto tipográfico resolvido para o tema ativo (claro ou escuro).
@immutable
class CargaResolvedTextStyles {
  final CargaPalette palette;

  const CargaResolvedTextStyles(this.palette);

  TextStyle get eyebrow => CargaTextStyles.eyebrow.copyWith(color: palette.inkMuted);
  TextStyle get pageTitle => CargaTextStyles.pageTitle.copyWith(color: palette.ink);
  TextStyle get sectionTitle =>
      CargaTextStyles.sectionTitle.copyWith(color: palette.ink);
  TextStyle get cardTitle => CargaTextStyles.cardTitle.copyWith(color: palette.ink);
  TextStyle get body => CargaTextStyles.body.copyWith(color: palette.ink);
  TextStyle get bodyMuted =>
      CargaTextStyles.bodyMuted.copyWith(color: palette.inkMuted);
  TextStyle get label => CargaTextStyles.label.copyWith(color: palette.inkMuted);
  TextStyle get metricHero => CargaTextStyles.metricHero.copyWith(color: palette.ink);
  TextStyle get metricMedium =>
      CargaTextStyles.metricMedium.copyWith(color: palette.ink);
  TextStyle get metricSmall =>
      CargaTextStyles.metricSmall.copyWith(color: palette.ink);
}

/// Estilos tipográficos oficiais (`BarlowCondensed` para números/títulos, `Inter` para texto).
abstract final class CargaTextStyles {
  static const String fontNumber = 'BarlowCondensed';
  static const String fontText = 'Inter';

  static CargaResolvedTextStyles of(BuildContext context) =>
      CargaResolvedTextStyles(CargaColors.of(context));

  static const List<FontFeature> tabularFeatures = [
    FontFeature.tabularFigures(),
  ];

  static TextStyle tabular(TextStyle base) =>
      base.copyWith(fontFeatures: tabularFeatures);

  static const TextStyle eyebrow = TextStyle(
    fontFamily: fontText,
    fontSize: 11,
    fontWeight: FontWeight.w800,
    color: CargaColors.inkMuted,
    letterSpacing: 1.2,
    height: 1.2,
  );

  static const TextStyle pageTitle = TextStyle(
    fontFamily: fontNumber,
    fontSize: 30,
    fontWeight: FontWeight.w800,
    color: CargaColors.ink,
    letterSpacing: -0.3,
    height: 1.05,
  );

  static const TextStyle sectionTitle = TextStyle(
    fontFamily: fontNumber,
    fontSize: 20,
    fontWeight: FontWeight.w700,
    color: CargaColors.ink,
    letterSpacing: -0.2,
    height: 1.2,
  );

  static const TextStyle cardTitle = TextStyle(
    fontFamily: fontText,
    fontSize: 14,
    fontWeight: FontWeight.w700,
    color: CargaColors.ink,
    height: 1.3,
  );

  static const TextStyle body = TextStyle(
    fontFamily: fontText,
    fontSize: 14,
    fontWeight: FontWeight.w400,
    color: CargaColors.ink,
    height: 1.4,
  );

  static const TextStyle bodyMuted = TextStyle(
    fontFamily: fontText,
    fontSize: 13,
    fontWeight: FontWeight.w400,
    color: CargaColors.inkMuted,
    height: 1.35,
  );

  static const TextStyle label = TextStyle(
    fontFamily: fontText,
    fontSize: 12,
    fontWeight: FontWeight.w600,
    color: CargaColors.inkMuted,
    height: 1.3,
  );

  static const TextStyle metricHero = TextStyle(
    fontFamily: fontNumber,
    fontSize: 36,
    fontWeight: FontWeight.w800,
    color: CargaColors.ink,
    letterSpacing: -0.5,
    height: 1.05,
    fontFeatures: tabularFeatures,
  );

  static const TextStyle metricMedium = TextStyle(
    fontFamily: fontNumber,
    fontSize: 24,
    fontWeight: FontWeight.w800,
    color: CargaColors.ink,
    letterSpacing: -0.2,
    height: 1.1,
    fontFeatures: tabularFeatures,
  );

  static const TextStyle metricSmall = TextStyle(
    fontFamily: fontNumber,
    fontSize: 17,
    fontWeight: FontWeight.w700,
    color: CargaColors.ink,
    height: 1.15,
    fontFeatures: tabularFeatures,
  );
}

ThemeData _buildThemeFromPalette({
  required Brightness brightness,
  required CargaPalette palette,
}) {
  final colorScheme = ColorScheme(
    brightness: brightness,
    primary: palette.primary,
    onPrimary: palette.paper,
    primaryContainer: palette.accentSoft,
    onPrimaryContainer: palette.primary,
    secondary: palette.accent,
    onSecondary: palette.onAccent,
    secondaryContainer: palette.surfaceSoft,
    onSecondaryContainer: palette.ink,
    tertiary: palette.secondary,
    onTertiary: palette.paper,
    tertiaryContainer: palette.surfaceSoft,
    onTertiaryContainer: palette.ink,
    error: palette.danger,
    onError: palette.paper,
    errorContainer: palette.dangerBg,
    onErrorContainer: palette.danger,
    surface: palette.paper,
    onSurface: palette.ink,
    surfaceContainerHighest: palette.surfaceSoft,
    surfaceContainerHigh: palette.surfaceSubtle,
    surfaceContainerLow: palette.ground,
    surfaceContainerLowest: palette.paper,
    onSurfaceVariant: palette.inkMuted,
    outline: palette.border,
    outlineVariant: palette.borderSoft,
    shadow: Colors.transparent,
    scrim: const Color(0x8806100C),
    inverseSurface: palette.ink,
    onInverseSurface: palette.paper,
    inversePrimary: palette.accent,
  );

  return ThemeData(
    useMaterial3: true,
    brightness: brightness,
    fontFamily: CargaTextStyles.fontText,
    colorScheme: colorScheme,
    extensions: [palette],
    scaffoldBackgroundColor: palette.ground,
    canvasColor: palette.ground,
    dividerColor: palette.border,
    dividerTheme: DividerThemeData(
      color: palette.border,
      thickness: 1,
      space: 1,
    ),
    appBarTheme: AppBarTheme(
      backgroundColor: palette.paper,
      foregroundColor: palette.ink,
      surfaceTintColor: Colors.transparent,
      elevation: 0,
      scrolledUnderElevation: 0,
      toolbarHeight: 62,
      centerTitle: false,
      titleTextStyle: CargaTextStyles.pageTitle.copyWith(color: palette.ink),
      shape: Border(
        bottom: BorderSide(color: palette.hairlineInk, width: 1),
      ),
    ),
    cardTheme: CardThemeData(
      color: palette.paper,
      surfaceTintColor: Colors.transparent,
      elevation: 0,
      margin: EdgeInsets.zero,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(CargaRadii.sm),
        side: BorderSide(color: palette.borderSoft, width: 1),
      ),
    ),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        backgroundColor: palette.accent,
        foregroundColor: palette.onAccent,
        disabledBackgroundColor: palette.surfaceSubtle,
        disabledForegroundColor: palette.inkMuted,
        elevation: 0,
        minimumSize: const Size(48, 50),
        padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 12),
        side: BorderSide(color: palette.accent, width: 2),
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(CargaRadii.sm),
        ),
        textStyle: const TextStyle(
          fontFamily: CargaTextStyles.fontText,
          fontSize: 15,
          fontWeight: FontWeight.w800,
        ),
      ),
    ),
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: OutlinedButton.styleFrom(
        foregroundColor: palette.ink,
        backgroundColor: Colors.transparent,
        elevation: 0,
        minimumSize: const Size(48, 48),
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
        side: BorderSide(color: palette.ink, width: 1.5),
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(CargaRadii.sm),
        ),
        textStyle: const TextStyle(
          fontFamily: CargaTextStyles.fontText,
          fontSize: 14,
          fontWeight: FontWeight.w700,
        ),
      ),
    ),
    textButtonTheme: TextButtonThemeData(
      style: TextButton.styleFrom(
        foregroundColor: palette.ink,
        minimumSize: const Size(48, 48),
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(CargaRadii.sm),
        ),
        textStyle: const TextStyle(
          fontFamily: CargaTextStyles.fontText,
          fontSize: 13,
          fontWeight: FontWeight.w700,
        ),
      ),
    ),
    iconButtonTheme: IconButtonThemeData(
      style: IconButton.styleFrom(
        minimumSize: const Size(48, 48),
        foregroundColor: palette.ink,
      ),
    ),
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: palette.paper,
      contentPadding: const EdgeInsets.symmetric(horizontal: 12, vertical: 12),
      labelStyle: TextStyle(
        fontFamily: CargaTextStyles.fontText,
        fontSize: 12,
        color: palette.inkMuted,
        fontWeight: FontWeight.w700,
      ),
      hintStyle: TextStyle(
        fontFamily: CargaTextStyles.fontText,
        fontSize: 13,
        color: palette.inkMuted,
      ),
      border: OutlineInputBorder(
        borderRadius: BorderRadius.circular(CargaRadii.sm),
        borderSide: BorderSide(color: palette.inputBorder, width: 1),
      ),
      enabledBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(CargaRadii.sm),
        borderSide: BorderSide(color: palette.inputBorder, width: 1),
      ),
      focusedBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(CargaRadii.sm),
        borderSide: BorderSide(color: palette.ink, width: 1.5),
      ),
      errorBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(CargaRadii.sm),
        borderSide: BorderSide(color: palette.danger, width: 1.2),
      ),
      focusedErrorBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(CargaRadii.sm),
        borderSide: BorderSide(color: palette.danger, width: 1.6),
      ),
    ),
    bottomSheetTheme: BottomSheetThemeData(
      backgroundColor: palette.ground,
      surfaceTintColor: Colors.transparent,
      elevation: 0,
      shape: RoundedRectangleBorder(
        borderRadius: const BorderRadius.vertical(top: Radius.circular(10)),
        side: BorderSide(color: palette.ink, width: 1.5),
      ),
    ),
    snackBarTheme: SnackBarThemeData(
      backgroundColor: palette.ink,
      contentTextStyle: TextStyle(
        fontFamily: CargaTextStyles.fontText,
        color: palette.paper,
        fontSize: 13,
        fontWeight: FontWeight.w700,
      ),
      behavior: SnackBarBehavior.floating,
      elevation: 0,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(CargaRadii.sm),
      ),
    ),
  );
}

/// Constrói o [ThemeData] claro oficial do Carga App ("Papel de Feira + Tinta de Carimbo").
ThemeData buildCargaTheme() => _buildThemeFromPalette(
      brightness: Brightness.light,
      palette: CargaPalette.light,
    );

/// Constrói o [ThemeData] noturno oficial do Carga App ("CEASA de Madrugada").
ThemeData buildCargaDarkTheme() => _buildThemeFromPalette(
      brightness: Brightness.dark,
      palette: CargaPalette.dark,
    );
