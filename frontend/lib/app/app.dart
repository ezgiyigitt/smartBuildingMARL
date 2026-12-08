import 'package:flutter/cupertino.dart';

import '../features/lab/presentation/building_energy_lab.dart';

class SmartBuildingApp extends StatelessWidget {
  const SmartBuildingApp({super.key});

  @override
  Widget build(BuildContext context) {
    return CupertinoApp(
      title: 'Building Energy Lab',
      theme: const CupertinoThemeData(brightness: Brightness.light),
      home: const BuildingEnergyLab(),
      debugShowCheckedModeBanner: false,
    );
  }
}
