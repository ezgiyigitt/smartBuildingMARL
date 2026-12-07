import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_client.dart';
import '../domain/overview.dart';

final overviewRepositoryProvider = Provider<OverviewRepository>((ref) {
  return OverviewRepository();
});

class OverviewRepository {
  OverviewRepository({ApiClient? client}) : _client = client ?? ApiClient();

  final ApiClient _client;

  Future<SimulationOverview> fetch() async {
    final json = await _client.getJson('/api/overview');
    return SimulationOverview.fromJson(json);
  }
}
