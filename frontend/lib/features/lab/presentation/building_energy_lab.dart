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
    final overview = ref.watch(overviewViewModelProvider);
    final page = switch (_index) {
      0 => _HomeTab(state: overview),
      1 => _BuildingTab(state: overview),
      2 => _AnalyticsTab(state: overview),
      3 => const _LabTab(),
      _ => const _MethodTab(),
    };
    return Column(
      children: [
        Expanded(child: page),
        CupertinoTabBar(
          currentIndex: _index,
          onTap: (index) => setState(() => _index = index),
          items: const [
            BottomNavigationBarItem(icon: Icon(CupertinoIcons.house), label: 'Ana'),
            BottomNavigationBarItem(icon: Icon(CupertinoIcons.building_2_fill), label: 'Bina'),
            BottomNavigationBarItem(icon: Icon(CupertinoIcons.chart_bar), label: 'Analiz'),
            BottomNavigationBarItem(icon: Icon(CupertinoIcons.lab_flask), label: 'Lab'),
            BottomNavigationBarItem(icon: Icon(CupertinoIcons.book), label: 'Yöntem'),
          ],
        ),
      ],
    );
  }
}

class _HomeTab extends StatelessWidget {
  const _HomeTab({required this.state});

  final OverviewState state;

  @override
  Widget build(BuildContext context) {
    final data = state.overview;
    return _PhonePage(
      title: 'Building Energy Lab',
      child: state.loading
          ? const Center(child: CupertinoActivityIndicator())
          : data == null || !data.hasResults
              ? Text(state.error ?? 'not run')
              : _HomeBody(data: data),
    );
  }
}

class _HomeBody extends StatelessWidget {
  const _HomeBody({required this.data});

  final SimulationOverview data;

  @override
  Widget build(BuildContext context) {
    final rows = data.scenarios.first.rows.where((row) => row.energyKwh != null).toList();
    if (rows.isEmpty) {
      return const Text('not run');
    }
    rows.sort((a, b) => a.energyKwh!.compareTo(b.energyKwh!));
    final least = rows.first;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const Text('Simülasyon sonuçları'),
        const SizedBox(height: 8),
        Text('${data.episodeSteps ?? 'not run'} simülasyon adımı. Bu kayıt gerçek klimayı kontrol etmez.'),
        const SizedBox(height: 12),
        const _BuildingSketch(),
        const SizedBox(height: 12),
        _Card(
          title: _label(least.id),
          body: 'Elektrik: ${_kwh(least.energyKwh!)}. Düşük elektrik, oda hedefteyse iyidir.',
        ),
        const SizedBox(height: 8),
        _Card(
          title: 'Hedef sıcaklık',
          body: 'Hedefin dışında: ${_pct(least.violationRate)}. Bu iki sayı ayrı ayrıdır.',
        ),
        const SizedBox(height: 8),
        const Text('Belirsizlik filtresi güvenlik kanıtı değildir.'),
      ],
    );
  }
}

class _BuildingTab extends StatelessWidget {
  const _BuildingTab({required this.state});

  final OverviewState state;

  @override
  Widget build(BuildContext context) {
    final names = state.overview?.buildingNames ?? const <String>[];
    return _PhonePage(
      title: 'Üç bina',
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const _BuildingSketch(),
          const SizedBox(height: 12),
          Text(names.isEmpty ? 'Bina adları: not run' : names.join(', ')),
          const SizedBox(height: 8),
          const Text('Çizim süstür. Canlı model değildir. Sensör bağlı değildir.'),
        ],
      ),
    );
  }
}

class _AnalyticsTab extends StatelessWidget {
  const _AnalyticsTab({required this.state});

  final OverviewState state;

  @override
  Widget build(BuildContext context) {
    final rows = state.overview?.scenarios
            .expand((scenario) => scenario.rows)
            .where((row) => row.energyKwh != null && row.violationRate != null)
            .toList() ??
        const <OverviewRow>[];
    final front = _pareto(rows);
    return _PhonePage(
      title: 'Analiz',
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(rows.isEmpty ? 'Grafik: not run' : 'Kayıtlı ${rows.length} nokta. Yeni ölçüm yok.'),
          const SizedBox(height: 8),
          if (front.isEmpty)
            const Text('Pareto: not run')
          else
            Text('Pareto, kayıtlı elektrik ve sapmadan: ${front.map((row) => _label(row.id)).join(', ')}.'),
          const SizedBox(height: 8),
          const Text('Konfor oyu: not run. ASHRAE TSV bu simülasyonun içindeki bir oy değildir.'),
          const SizedBox(height: 8),
          const Text('İstatistiksel test: not run.'),
        ],
      ),
    );
  }
}

class _LabTab extends StatefulWidget {
  const _LabTab();

  @override
  State<_LabTab> createState() => _LabTabState();
}

class _LabTabState extends State<_LabTab> {
  List<Map<String, dynamic>> _categories = const [];
  String _job = 'not run';
  bool _busy = false;

  Future<void> _load() async {
    try {
      final response = await Dio(BaseOptions(baseUrl: ApiConstants.baseUrl)).get<Map<String, dynamic>>('/api/lab/categories');
      final raw = response.data?['categories'];
      if (raw is List) {
        setState(() {
          _categories = [for (final item in raw) if (item is Map) Map<String, dynamic>.from(item)];
        });
      }
    } catch (_) {
      setState(() => _job = 'not run');
    }
  }

  Future<void> _start() async {
    setState(() => _busy = true);
    try {
      final response = await Dio(BaseOptions(baseUrl: ApiConstants.baseUrl)).post<Map<String, dynamic>>(
        '/api/training/start',
        data: {'script': 'phase6_train'},
      );
      final status = response.data?['status']?.toString() ?? 'not run';
      setState(() => _job = status == 'completed' ? 'not run' : status);
    } catch (_) {
      setState(() => _job = 'not run');
    } finally {
      if (mounted) {
        setState(() => _busy = false);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    return _PhonePage(
      title: 'Deney',
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          CupertinoButton.filled(
            onPressed: _busy ? null : _start,
            child: Text(_busy ? 'Bakılıyor' : 'Kısa iş başlat'),
          ),
          CupertinoButton(onPressed: _load, child: const Text('Kategorileri getir')),
          const SizedBox(height: 8),
          Text('İş durumu: $_job. Tamamlandı yazısı, metrics.json yazılmadan çıkmaz.'),
          const SizedBox(height: 12),
          for (final item in _categories)
            Padding(
              padding: const EdgeInsets.only(bottom: 8),
              child: _Card(
                title: '${item['id']} ${item['title'] ?? ''}',
                body: '${item['status'] ?? 'not run'}. ${item['reason'] ?? ''}',
              ),
            ),
        ],
      ),
    );
  }
}

class _MethodTab extends StatelessWidget {
  const _MethodTab();

  @override
  Widget build(BuildContext context) {
    return const _PhonePage(
      title: 'Yöntem',
      child: Text(
        'Karşılaştırma kayıtları phase5, phase6 ve phase7 dosyalarındadır. '
        'MAPPO: not run. İstatistiksel test: not run. '
        'Filtre resmi bir güvenlik kanıtı değildir. En az elektrik kazanan ilan edilmez.',
      ),
    );
  }
}

class _PhonePage extends StatelessWidget {
  const _PhonePage({required this.title, required this.child});

  final String title;
  final Widget child;

  @override
  Widget build(BuildContext context) {
    final dark = MediaQuery.platformBrightnessOf(context) == Brightness.dark;
    final background = dark ? const Color(0xFF000000) : const Color(0xFFF2F2F7);
    final foreground = dark ? CupertinoColors.white : CupertinoColors.black;
    return CupertinoPageScaffold(
      backgroundColor: background,
      navigationBar: CupertinoNavigationBar(
        middle: Text(title),
        backgroundColor: background.withValues(alpha: 0.9),
      ),
      child: SafeArea(
        child: Align(
          alignment: Alignment.topCenter,
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 393),
            child: ListView(
              padding: const EdgeInsets.all(16),
              children: [
                DefaultTextStyle(
                  style: TextStyle(color: foreground, fontSize: 16, height: 1.35),
                  child: child,
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class _Card extends StatelessWidget {
  const _Card({required this.title, required this.body});

  final String title;
  final String body;

  @override
  Widget build(BuildContext context) {
    final dark = MediaQuery.platformBrightnessOf(context) == Brightness.dark;
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: dark ? const Color(0xFF1C1C1E) : CupertinoColors.white,
        borderRadius: BorderRadius.circular(16),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(title, style: const TextStyle(fontWeight: FontWeight.w600)),
          const SizedBox(height: 4),
          Text(body),
        ],
      ),
    );
  }
}

class _BuildingSketch extends StatelessWidget {
  const _BuildingSketch();

  @override
  Widget build(BuildContext context) {
    return const SizedBox(height: 120, width: double.infinity, child: CustomPaint(painter: _BlocksPainter()));
  }
}

class _BlocksPainter extends CustomPainter {
  const _BlocksPainter();

  @override
  void paint(Canvas canvas, Size size) {
    final paint = Paint()..color = const Color(0xFF8E8E93);
    final widths = [size.width * 0.22, size.width * 0.28, size.width * 0.18];
    final heights = [size.height * 0.55, size.height * 0.8, size.height * 0.45];
    var x = 16.0;
    for (var i = 0; i < 3; i++) {
      canvas.drawRRect(
        RRect.fromRectAndRadius(
          Rect.fromLTWH(x, size.height - heights[i], widths[i], heights[i]),
          const Radius.circular(6),
        ),
        paint,
      );
      x += widths[i] + 12;
    }
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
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
    'independent_sac' => 'Ayrı SAC',
    'fixed_constraint_independent_sac' => 'Sınırlı SAC',
    'central_sac' => 'Merkezi SAC',
    'ctde_ppo' => 'Paylaşılan PPO',
    'proposed_ctde_ppo_heuristic_filter' => 'Filtreli PPO',
    _ => id,
  };
}

String _kwh(double value) {
  final digits = value.round().toString();
  final buffer = StringBuffer();
  for (var i = 0; i < digits.length; i++) {
    if (i > 0 && (digits.length - i) % 3 == 0) {
      buffer.write('.');
    }
    buffer.write(digits[i]);
  }
  return '$buffer kWh';
}

String _pct(double? rate) {
  if (rate == null) {
    return 'not run';
  }
  return '%${(rate * 100).toStringAsFixed(1).replaceAll('.', ',')}';
}
