import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../data/overview_repository.dart';
import '../domain/overview.dart';

class OverviewState {
  const OverviewState({this.loading = true, this.overview, this.error});

  final bool loading;
  final SimulationOverview? overview;
  final String? error;
}

class OverviewViewModel extends Notifier<OverviewState> {
  @override
  OverviewState build() {
    Future.microtask(refresh);
    return const OverviewState();
  }

  Future<void> refresh() async {
    state = const OverviewState(loading: true);
    try {
      final overview = await ref.read(overviewRepositoryProvider).fetch();
      state = OverviewState(loading: false, overview: overview);
    } catch (error) {
      state = OverviewState(loading: false, error: error.toString());
    }
  }
}

final overviewViewModelProvider =
    NotifierProvider<OverviewViewModel, OverviewState>(OverviewViewModel.new);
