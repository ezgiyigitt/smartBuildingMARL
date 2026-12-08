import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:smart_building_marl/app/app.dart';
import 'package:smart_building_marl/features/results/data/overview_repository.dart';
import 'package:smart_building_marl/features/results/domain/overview.dart';

class _FakeOverviewRepository extends OverviewRepository {
  @override
  Future<SimulationOverview> fetch() async {
    return SimulationOverview.fromJson({
      'status': 'completed',
      'formal_safety_claim': false,
      'mappo_status': 'not run',
      'episode_steps': 719,
      'statistical_test': 'not run',
      'scenarios': [
        {
          'id': 'nominal',
          'status': 'completed',
          'rows': [
            {
              'id': 'business_as_usual',
              'status': 'completed',
              'district_energy_kwh': 1096.9,
              'mean_setpoint_violation_rate': 0.982,
            },
            {
              'id': 'proposed_ctde_ppo_heuristic_filter',
              'status': 'completed',
              'district_energy_kwh': 2502.6,
              'mean_setpoint_violation_rate': 0.112,
            },
          ],
        },
      ],
    });
  }
}

void main() {
  testWidgets('dashboard shows the saved comparison in plain language', (tester) async {
    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          overviewRepositoryProvider.overrideWithValue(_FakeOverviewRepository()),
        ],
        child: const SmartBuildingApp(),
      ),
    );
    await tester.pump();
    await tester.pump();
    await tester.pump();
    expect(find.textContaining('Simülasyon sonuçları'), findsOneWidget);
    expect(find.textContaining('gerçek klimayı kontrol etmez'), findsOneWidget);
    expect(find.text('Soğutma kapalı'), findsOneWidget);
    expect(find.textContaining('1.097 kWh'), findsOneWidget);
    expect(find.textContaining('Hedefin dışında: %98,2'), findsOneWidget);
    expect(find.textContaining('güvenlik kanıtı değildir'), findsWidgets);
  });
}
