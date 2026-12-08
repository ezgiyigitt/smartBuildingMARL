import 'package:flutter/cupertino.dart';

import '../features/lab/presentation/building_energy_lab.dart';

class SmartBuildingApp extends StatelessWidget {
  const SmartBuildingApp({super.key});

  @override
  Widget build(BuildContext context) {
    final brightness = WidgetsBinding.instance.platformDispatcher.platformBrightness;
    return CupertinoApp(
      title: 'Building Energy Lab',
      theme: CupertinoThemeData(brightness: brightness),
      home: const BuildingEnergyLab(),
      debugShowCheckedModeBanner: false,
    );
  }
}
