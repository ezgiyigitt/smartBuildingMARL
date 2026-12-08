class OverviewRow {
  const OverviewRow({
    required this.id,
    required this.status,
    this.energyKwh,
    this.violationRate,
    this.deltaEnergyKwh,
  });

  final String id;
  final String status;
  final double? energyKwh;
  final double? violationRate;
  final double? deltaEnergyKwh;

  factory OverviewRow.fromJson(Map<String, dynamic> json) {
    return OverviewRow(
      id: json['id'] as String? ?? '',
      status: json['status'] as String? ?? 'not run',
      energyKwh: _asDouble(json['district_energy_kwh']),
      violationRate: _asDouble(json['mean_setpoint_violation_rate']),
      deltaEnergyKwh: _asDouble(json['delta_district_energy_kwh_vs_nominal']),
    );
  }
}

class OverviewScenario {
  const OverviewScenario({
    required this.id,
    required this.status,
    required this.rows,
  });

  final String id;
  final String status;
  final List<OverviewRow> rows;

  factory OverviewScenario.fromJson(Map<String, dynamic> json) {
    final raw = json['rows'];
    final rows = <OverviewRow>[];
    if (raw is List) {
      for (final item in raw) {
        if (item is Map<String, dynamic>) {
          rows.add(OverviewRow.fromJson(item));
        } else if (item is Map) {
          rows.add(OverviewRow.fromJson(Map<String, dynamic>.from(item)));
        }
      }
    }
    return OverviewScenario(
      id: json['id'] as String? ?? '',
      status: json['status'] as String? ?? 'not run',
      rows: rows,
    );
  }
}

class SimulationOverview {
  const SimulationOverview({
    required this.status,
    required this.formalSafetyClaim,
    required this.mappoStatus,
    required this.scenarios,
    this.datasetName,
    this.episodeSteps,
    this.statisticalTest,
    this.buildingNames = const [],
  });

  final String status;
  final bool formalSafetyClaim;
  final String mappoStatus;
  final List<OverviewScenario> scenarios;
  final String? datasetName;
  final int? episodeSteps;
  final String? statisticalTest;
  final List<String> buildingNames;

  bool get hasResults => status != 'not run' && scenarios.isNotEmpty;

  factory SimulationOverview.fromJson(Map<String, dynamic> json) {
    final raw = json['scenarios'];
    final scenarios = <OverviewScenario>[];
    if (raw is List) {
      for (final item in raw) {
        if (item is Map<String, dynamic>) {
          scenarios.add(OverviewScenario.fromJson(item));
        } else if (item is Map) {
          scenarios.add(OverviewScenario.fromJson(Map<String, dynamic>.from(item)));
        }
      }
    }
    return SimulationOverview(
      status: json['status'] as String? ?? 'not run',
      formalSafetyClaim: json['formal_safety_claim'] as bool? ?? false,
      mappoStatus: json['mappo_status'] as String? ?? 'not run',
      scenarios: scenarios,
      datasetName: json['dataset_name'] as String?,
      episodeSteps: json['episode_steps'] as int?,
      statisticalTest: json['statistical_test'] as String?,
      buildingNames: _stringList(json['building_names']),
    );
  }
}

List<String> _stringList(Object? value) {
  if (value is! List) {
    return const [];
  }
  return [for (final item in value) if (item is String) item];
}

double? _asDouble(Object? value) {
  if (value is num) {
    return value.toDouble();
  }
  return null;
}
