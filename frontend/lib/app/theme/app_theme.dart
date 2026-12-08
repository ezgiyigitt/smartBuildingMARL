import 'package:flutter/material.dart';

import '../../core/theme/apple_style.dart';

class AppTheme {
  static ThemeData light() {
    return ThemeData(
      useMaterial3: true,
      brightness: Brightness.light,
      fontFamily: 'Segoe UI',
      scaffoldBackgroundColor: AppleColors.groupedBackground,
      canvasColor: AppleColors.groupedBackground,
      splashFactory: NoSplash.splashFactory,
      highlightColor: Colors.transparent,
      dividerColor: AppleColors.separator,
      colorScheme: const ColorScheme.light(
        primary: AppleColors.systemBlue,
        surface: AppleColors.cell,
        onSurface: AppleColors.label,
      ),
    );
  }
}
