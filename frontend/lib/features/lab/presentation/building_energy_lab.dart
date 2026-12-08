import 'package:dio/dio.dart';
import 'package:flutter/cupertino.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/constants/api_constants.dart';
import '../../results/domain/overview.dart';
import '../../results/presentation/overview_view_model.dart';

class BuildingEnergyLab extends ConsumerStatefulWidget {
  const BuildingEnergyLab({super.key});

  @override
  ConsumerState<BuildingEnergyLab> createState() => _BuildingEnergyLabState();
}

class _BuildingEnergyLabState extends ConsumerState<BuildingEnergyLab> {
  int _index = 0;

  @override
  Widget build(BuildContext context) {
    final state = ref.watch(overviewViewModelProvider);
    final page = switch (_index) {
      0 => _HomePage(state: state),
      1 => _SimulationPage(state: state),
      2 => const _ExperimentsPage(),
      3 => _AnalyticsPage(state: state),
      _ => const _SettingsPage(),
    };
    return ColoredBox(
      color: CupertinoColors.systemGroupedBackground,
      child: Column(
        children: [
          Expanded(child: page),
          CupertinoTabBar(
            currentIndex: _index,
            backgroundColor: CupertinoColors.systemBackground.withValues(alpha: 0.86),
            activeColor: CupertinoColors.activeBlue,
            inactiveColor: CupertinoColors.systemGrey,
            iconSize: 22,
            height: 50,
            onTap: (index) => setState(() => _index = index),
            items: const [
              BottomNavigationBarItem(icon: Icon(CupertinoIcons.house_fill), label: 'Home'),
              BottomNavigationBarItem(icon: Icon(CupertinoIcons.play_circle), label: 'Simulation'),
              BottomNavigationBarItem(icon: Icon(CupertinoIcons.square_list), label: 'Experiments'),
              BottomNavigationBarItem(icon: Icon(CupertinoIcons.chart_bar), label: 'Analytics'),
              BottomNavigationBarItem(icon: Icon(CupertinoIcons.gear), label: 'Settings'),
            ],
          ),
        ],
      ),
    );
  }
}

class _HomePage extends StatefulWidget {
  const _HomePage({required this.state});

  final OverviewState state;

  @override
  State<_HomePage> createState() => _HomePageState();
}

class _HomePageState extends State<_HomePage> {
  int _building = 0;

  @override
  Widget build(BuildContext context) {
    final data = widget.state.overview;
    final names = (data != null && data.buildingNames.isNotEmpty)
        ? data.buildingNames
        : const ['Building_1', 'Building_2', 'Building_3'];
    final selected = names[_building.clamp(0, names.length - 1)];
    return CupertinoPageScaffold(
      backgroundColor: CupertinoColors.systemGroupedBackground,
      child: CustomScrollView(
        slivers: [
          const CupertinoSliverNavigationBar(largeTitle: Text('Home')),
          SliverToBoxAdapter(
            child: Padding(
              padding: const EdgeInsets.fromLTRB(16, 8, 16, 24),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Wrap(
                    spacing: 8,
                    runSpacing: 8,
                    children: [
                      _Pill(text: data?.episodeSteps == null ? 'not run' : '${data!.episodeSteps} adım'),
                      const _Pill(text: 'temsili'),
                      const _Pill(text: 'canlı sensör yok'),
                    ],
                  ),
                  const SizedBox(height: 16),
                  CupertinoSlidingSegmentedControl<int>(
                    groupValue: _building.clamp(0, names.length - 1),
                    children: {
                      for (var i = 0; i < names.length; i++) i: Text(names[i], style: const TextStyle(fontSize: 12)),
                    },
                    onValueChanged: (value) {
                      if (value != null) setState(() => _building = value);
                    },
                  ),
                  const SizedBox(height: 12),
                  Text(selected, style: const TextStyle(fontSize: 13, color: CupertinoColors.systemGrey)),
                  const SizedBox(height: 8),
                  const AspectRatio(aspectRatio: 1.05, child: CustomPaint(painter: _HousePainter())),
                  const SizedBox(height: 8),
                  const Text(
                    'Çizim temsili. Oda sıcaklığı ve batarya doluluğu kayıtta yok; sahte °C ve % yok.',
                    style: TextStyle(color: CupertinoColors.systemGrey, height: 1.35),
                  ),
                  const SizedBox(height: 16),
                  const Row(
                    children: [
                      Icon(CupertinoIcons.play_fill, color: CupertinoColors.systemGrey3),
                      SizedBox(width: 8),
                      Icon(CupertinoIcons.pause_fill, color: CupertinoColors.systemGrey3),
                      SizedBox(width: 12),
                      Expanded(child: CupertinoSlider(value: 0, onChanged: null)),
                    ],
                  ),
                  const Text('Zaman çizelgesi: not run. Kayıtlı adım serisi yok.'),
                  const SizedBox(height: 12),
                  const Text('Bu kayıt gerçek klimayı kontrol etmez.'),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _HousePainter extends CustomPainter {
  const _HousePainter();

  @override
  void paint(Canvas canvas, Size size) {
    final front = Paint()..color = const Color(0xFFF7F4EE);
    final side = Paint()..color = const Color(0xFFE4DDD2);
    final roof = Paint()..color = const Color(0xFFD8CFC2);
    final line = Paint()
      ..color = const Color(0xFFC8BEB0)
      ..style = PaintingStyle.stroke
      ..strokeWidth = 1;
    final glass = Paint()..color = const Color(0xFFD5E2EA);
    final w = size.width;
    final h = size.height;
    final frontRect = RRect.fromRectAndRadius(Rect.fromLTWH(w * 0.16, h * 0.28, w * 0.5, h * 0.5), const Radius.circular(6));
    final sidePath = Path()
      ..moveTo(w * 0.66, h * 0.28)
      ..lineTo(w * 0.84, h * 0.36)
      ..lineTo(w * 0.84, h * 0.82)
      ..lineTo(w * 0.66, h * 0.78)
      ..close();
    final roofPath = Path()
      ..moveTo(w * 0.12, h * 0.3)
      ..lineTo(w * 0.41, h * 0.12)
      ..lineTo(w * 0.7, h * 0.22)
      ..lineTo(w * 0.86, h * 0.32)
      ..lineTo(w * 0.66, h * 0.28)
      ..lineTo(w * 0.16, h * 0.28)
      ..close();
    canvas.drawPath(roofPath, roof);
    canvas.drawPath(roofPath, line);
    canvas.drawRRect(frontRect, front);
    canvas.drawRRect(frontRect, line);
    canvas.drawPath(sidePath, side);
    canvas.drawPath(sidePath, line);
    for (var row = 0; row < 2; row++) {
      for (var col = 0; col < 3; col++) {
        final rect = RRect.fromRectAndRadius(
          Rect.fromLTWH(w * (0.22 + col * 0.14), h * (0.36 + row * 0.18), w * 0.08, h * 0.1),
          const Radius.circular(2),
        );
        canvas.drawRRect(rect, glass);
        canvas.drawRRect(rect, line);
      }
    }
    final label = TextPainter(
      text: const TextSpan(text: 'temsili', style: TextStyle(color: Color(0xFF8A8175), fontSize: 13)),
      textDirection: TextDirection.ltr,
    )..layout();
    label.paint(canvas, Offset(w * 0.16, h * 0.84));
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}

class _SimulationPage extends StatelessWidget {
  const _SimulationPage({required this.state});

  final OverviewState state;

  @override
  Widget build(BuildContext context) {
    final rows = _rows(state.overview);
    return CupertinoPageScaffold(
      backgroundColor: CupertinoColors.systemGroupedBackground,
      child: CustomScrollView(
        slivers: [
          const CupertinoSliverNavigationBar(largeTitle: Text('Simulation')),
          SliverToBoxAdapter(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: rows.isEmpty
                  ? const Text('not run')
                  : Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Text('En az elektrik kazanan değildir. İki sayı ayrıdır.'),
                        const SizedBox(height: 12),
                        for (final row in rows)
                          Padding(
                            padding: const EdgeInsets.only(bottom: 10),
                            child: _Fact(
                              title: _label(row.id),
                              body: 'Elektrik ${_kwh(row.energyKwh)}. Hedefin dışında ${_pct(row.violationRate)}.',
                            ),
                          ),
                        const Text('Belirsizlik filtresi güvenlik kanıtı değildir.'),
                      ],
                    ),
            ),
          ),
        ],
      ),
    );
  }
}

class _ExperimentsPage extends StatefulWidget {
  const _ExperimentsPage();

  @override
  State<_ExperimentsPage> createState() => _ExperimentsPageState();
}

class _ExperimentsPageState extends State<_ExperimentsPage> {
  String _body = 'not run';

  Future<void> _load() async {
    try {
      final response = await Dio(BaseOptions(baseUrl: ApiConstants.baseUrl)).get<Map<String, dynamic>>('/api/lab/categories');
      final raw = response.data?['categories'];
      if (raw is! List || raw.isEmpty) {
        setState(() => _body = 'not run');
        return;
      }
      final lines = <String>[];
      for (final item in raw) {
        if (item is Map) {
          lines.add('${item['id']} ${item['title'] ?? ''}: ${item['status'] ?? 'not run'}');
        }
      }
      setState(() => _body = lines.join('\n'));
    } catch (_) {
      setState(() => _body = 'not run');
    }
  }

  @override
  Widget build(BuildContext context) {
    return CupertinoPageScaffold(
      backgroundColor: CupertinoColors.systemGroupedBackground,
      child: CustomScrollView(
        slivers: [
          const CupertinoSliverNavigationBar(largeTitle: Text('Experiments')),
          SliverToBoxAdapter(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  CupertinoButton.filled(onPressed: _load, child: const Text('Kayıtlı kategoriler')),
                  const SizedBox(height: 12),
                  Text(_body),
                  const SizedBox(height: 12),
                  const Text('Yeni bir bölüm bu ekrandan koşulmaz. metrics.json yazılmadan tamamlandı denmez.'),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _AnalyticsPage extends StatelessWidget {
  const _AnalyticsPage({required this.state});

  final OverviewState state;

  @override
  Widget build(BuildContext context) {
    final rows = _rows(state.overview).where((row) => row.energyKwh != null && row.violationRate != null).toList();
    final front = _pareto(rows);
    return CupertinoPageScaffold(
      backgroundColor: CupertinoColors.systemGroupedBackground,
      child: CustomScrollView(
        slivers: [
          const CupertinoSliverNavigationBar(largeTitle: Text('Analytics')),
          SliverToBoxAdapter(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: rows.isEmpty
                  ? const Text('not run')
                  : Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text('Kayıtlı ${rows.length} nokta.'),
                        const SizedBox(height: 8),
                        Text(front.isEmpty ? 'Pareto: not run' : 'Pareto: ${front.map((row) => _label(row.id)).join(', ')}.'),
                        const SizedBox(height: 8),
                        const Text('İstatistiksel test: not run.'),
                      ],
                    ),
            ),
          ),
        ],
      ),
    );
  }
}

class _SettingsPage extends StatelessWidget {
  const _SettingsPage();

  @override
  Widget build(BuildContext context) {
    return const CupertinoPageScaffold(
      backgroundColor: CupertinoColors.systemGroupedBackground,
      child: CustomScrollView(
        slivers: [
          CupertinoSliverNavigationBar(largeTitle: Text('Settings')),
          SliverToBoxAdapter(
            child: Padding(
              padding: EdgeInsets.all(16),
              child: Text(
                'MAPPO: not run. İstatistiksel test: not run. '
                'Filtre güvenlik kanıtı değildir. Simülasyon saati duvar saati değildir.',
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _Pill extends StatelessWidget {
  const _Pill({required this.text});

  final String text;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
      decoration: BoxDecoration(
        color: CupertinoColors.systemBackground,
        borderRadius: BorderRadius.circular(20),
      ),
      child: Text(text, style: const TextStyle(fontSize: 13)),
    );
  }
}

class _Fact extends StatelessWidget {
  const _Fact({required this.title, required this.body});

  final String title;
  final String body;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(color: CupertinoColors.systemBackground, borderRadius: BorderRadius.circular(12)),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(title, style: const TextStyle(fontSize: 17, fontWeight: FontWeight.w600)),
          const SizedBox(height: 4),
          Text(body),
        ],
      ),
    );
  }
}

List<OverviewRow> _rows(SimulationOverview? data) {
  if (data == null || !data.hasResults) return const [];
  final scenario = data.scenarios.cast<OverviewScenario?>().firstWhere(
        (item) => item!.id == 'nominal',
        orElse: () => data.scenarios.first,
      );
  return scenario?.rows.where((row) => row.energyKwh != null).toList() ?? const [];
}

List<OverviewRow> _pareto(List<OverviewRow> rows) {
  return [
    for (final row in rows)
      if (!rows.any((other) =>
          other != row &&
          other.energyKwh! <= row.energyKwh! &&
          other.violationRate! <= row.violationRate! &&
          (other.energyKwh! < row.energyKwh! || other.violationRate! < row.violationRate!)))
        row,
  ];
}

String _label(String id) {
  return switch (id) {
    'business_as_usual' => 'Soğutma kapalı',
    'basic_rbc' => 'Sabit kural',
    'comfort_price_rbc' => 'Fiyat kuralı',
    'random' => 'Rastgele',
    'independent_sac' => 'Ayrı öğrenen',
    'fixed_constraint_independent_sac' => 'Sınırlı öğrenen',
    'central_sac' => 'Tek model',
    'ctde_ppo' => 'Ortak model',
    'proposed_ctde_ppo_heuristic_filter' => 'Filtreli model',
    _ => id,
  };
}

String _kwh(double? value) {
  if (value == null) return 'not run';
  final digits = value.round().toString();
  final buffer = StringBuffer();
  for (var i = 0; i < digits.length; i++) {
    if (i > 0 && (digits.length - i) % 3 == 0) buffer.write('.');
    buffer.write(digits[i]);
  }
  return '$buffer kWh';
}

String _pct(double? rate) {
  if (rate == null) return 'not run';
  return '%${(rate * 100).toStringAsFixed(1).replaceAll('.', ',')}';
}
