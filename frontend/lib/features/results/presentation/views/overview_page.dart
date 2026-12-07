import 'package:flutter/cupertino.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/theme/apple_style.dart';
import '../../domain/overview.dart';
import '../overview_view_model.dart';

const _methodLabels = {
  'business_as_usual': 'Soğutma kapalı',
  'basic_rbc': 'Saat kuralı',
  'comfort_price_rbc': 'Konfor ve fiyat kuralı',
  'random': 'Rastgele komut',
  'independent_sac': 'Her binanın kendi modeli',
  'central_sac': 'Tek merkez model',
  'ctde_ppo': 'Ortak model',
  'fixed_constraint_independent_sac': 'Model ve sıcaklık sınırı',
  'proposed_ctde_ppo_heuristic_filter': 'Ortak model ve filtre',
};

const _methodNotes = {
  'business_as_usual': 'Klima komutu yok. Elektrik düşer, bina ısınır.',
  'basic_rbc': 'Günün saatine göre sabit bir kural.',
  'comfort_price_rbc': 'Sıcaklığa ve elektrik fiyatına bakar.',
  'random': 'Komutlar rastgele seçilir.',
  'independent_sac': 'Üç binanın her biri ayrı öğrenir.',
  'central_sac': 'Tek model bütün binalara birden bakar.',
  'ctde_ppo': 'Paylaşılan bir öğrenen model. MAPPO çalıştırılmadı.',
  'fixed_constraint_independent_sac': 'Öğrenen model, oda çok ısınırsa soğutmayı artırır.',
  'proposed_ctde_ppo_heuristic_filter': 'Ek filtre vardır. Bu bir güvenlik kanıtı değildir.',
};

const _scenarioLabels = {
  'nominal': 'Normal',
  'observation_noise': 'Sensör',
  'missing_observations': 'Eksik',
  'cooling_actuator_fault': 'Yarı güç',
};

const _scenarioDetail = {
  'nominal': 'Sensörler ve soğutma, kayıttaki gibi.',
  'observation_noise': 'Sıcaklık ve fiyat okumalarına küçük gürültü eklendi.',
  'missing_observations': 'Bazı okumalar kayboldu. Son bilinen değer kullanıldı.',
  'cooling_actuator_fault': 'Soğutma komutu yarı güçte uygulandı.',
};

class OverviewPage extends ConsumerStatefulWidget {
  const OverviewPage({super.key});

  @override
  ConsumerState<OverviewPage> createState() => _OverviewPageState();
}

class _OverviewPageState extends ConsumerState<OverviewPage> {
  String _scenarioId = 'nominal';

  @override
  Widget build(BuildContext context) {
    final state = ref.watch(overviewViewModelProvider);
    final overview = state.overview;
    final scenario = _selected(overview);
    final scenarios = overview?.scenarios ?? const <OverviewScenario>[];
    final selectedIndex = scenarios.indexWhere((item) => item.id == scenario?.id);

    return ApplePage(
      title: 'Simülasyon sonuçları',
      children: [
        const Text(
          'Bu ekran gerçek klimayı kontrol etmez. Sayılar daha önce kaydedilmiş bir simülasyondan gelir.',
          style: AppleType.secondaryBody,
        ),
        const SizedBox(height: 8),
        const Text(
          'Düşük elektrik her zaman daha iyi değildir. Soğutma kapalıysa tüketim azalır, bina ısınır. '
          'Ortak modelin filtresi bir güvenlik kanıtı değildir.',
          style: AppleType.footnote,
        ),
        if (overview != null && overview.episodeSteps != null) ...[
          const SizedBox(height: 8),
          Text('${overview.episodeSteps} saatlik kayıtlı koşu.', style: AppleType.footnote),
        ],
        if (state.loading)
          const Padding(
            padding: EdgeInsets.only(top: 28),
            child: Center(child: CupertinoActivityIndicator()),
          ),
        if (state.error != null) const _OfflineNotice(),
        if (overview != null && !overview.hasResults)
          const Padding(
            padding: EdgeInsets.only(top: 16),
            child: Text(
              'Kayıtlı sonuç yok. Bu tabloda uydurma sayı gösterilmez.',
              style: AppleType.secondaryBody,
            ),
          ),
        if (scenario != null) ...[
          const SizedBox(height: 20),
          AppleSegmentedControl(
            labels: [for (final item in scenarios) _scenarioLabels[item.id] ?? item.id],
            selectedIndex: selectedIndex < 0 ? 0 : selectedIndex,
            onChanged: (index) => setState(() => _scenarioId = scenarios[index].id),
          ),
          const AppleSectionLabel('Yöntemler'),
          AppleInsetGroup(
            children: [
              for (final row in scenario.rows)
                _MethodRow(
                  row: row,
                  maxEnergy: _maxEnergy(scenario.rows),
                  showDelta: scenario.id != 'nominal',
                ),
            ],
          ),
          AppleSectionFooter(
            '${_scenarioDetail[scenario.id] ?? ''} '
            'Elektrik, binaların şebekeden çektiği enerjidir. '
            'Hedefin dışında, iç sıcaklığın ayar bandının dışında kaldığı saatlerin payıdır. '
            'Bu bir anket sonucu değildir.'
            '${overview!.statisticalTest == 'not run' ? ' Bu farklar için istatistiksel test yapılmadı.' : ''}',
          ),
        ],
      ],
    );
  }

  OverviewScenario? _selected(SimulationOverview? overview) {
    if (overview == null || overview.scenarios.isEmpty) {
      return null;
    }
    for (final scenario in overview.scenarios) {
      if (scenario.id == _scenarioId) {
        return scenario;
      }
    }
    return overview.scenarios.first;
  }
}

double _maxEnergy(List<OverviewRow> rows) {
  var maxValue = 0.0;
  for (final row in rows) {
    final energy = row.energyKwh ?? 0;
    if (energy > maxValue) {
      maxValue = energy;
    }
  }
  return maxValue;
}

class _MethodRow extends StatelessWidget {
  const _MethodRow({
    required this.row,
    required this.maxEnergy,
    required this.showDelta,
  });

  final OverviewRow row;
  final double maxEnergy;
  final bool showDelta;

  @override
  Widget build(BuildContext context) {
    final energy = row.energyKwh;
    final width = energy == null || maxEnergy <= 0 ? 0.0 : (energy / maxEnergy).clamp(0.0, 1.0);
    return Padding(
      padding: const EdgeInsets.fromLTRB(16, 12, 16, 12),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(_methodLabels[row.id] ?? row.id, style: AppleType.headline),
                    const SizedBox(height: 2),
                    Text(_methodNotes[row.id] ?? '', style: AppleType.footnote),
                  ],
                ),
              ),
              const SizedBox(width: 12),
              Text(row.status == 'not run' ? 'koşulmadı' : _kwh(energy), style: AppleType.value),
            ],
          ),
          const SizedBox(height: 8),
          ClipRRect(
            borderRadius: BorderRadius.circular(2),
            child: SizedBox(
              height: 4,
              child: Stack(
                fit: StackFit.expand,
                children: [
                  const ColoredBox(color: AppleColors.track),
                  FractionallySizedBox(
                    alignment: Alignment.centerLeft,
                    widthFactor: width,
                    child: const ColoredBox(color: AppleColors.systemBlue),
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 6),
          Text('Hedefin dışında: ${_percent(row.violationRate)}', style: AppleType.footnote),
          if (showDelta && row.deltaEnergyKwh != null)
            Text('Normale göre: ${_signedKwh(row.deltaEnergyKwh!)}', style: AppleType.footnote),
        ],
      ),
    );
  }
}

class _OfflineNotice extends StatelessWidget {
  const _OfflineNotice();

  @override
  Widget build(BuildContext context) {
    return const Padding(
      padding: EdgeInsets.only(top: 20),
      child: AppleInsetGroup(
        children: [
          Padding(
            padding: EdgeInsets.all(16),
            child: Text(
              'Sonuçlar yüklenemedi. PowerShell’de proje klasörünü açıp şu komutu çalıştır, '
              'sonra uygulamayı yeniden başlat:\n'
              r'.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload',
              style: AppleType.footnote,
            ),
          ),
        ],
      ),
    );
  }
}

String _kwh(double? value) {
  if (value == null) {
    return 'yok';
  }
  return '${_grouped(value.round())} kWh';
}

String _signedKwh(double value) {
  final rounded = value.round();
  final sign = rounded > 0 ? '+' : '';
  return '$sign${_grouped(rounded)} kWh';
}

String _percent(double? rate) {
  if (rate == null) {
    return 'yok';
  }
  return '%${(rate * 100).toStringAsFixed(1).replaceAll('.', ',')}';
}

String _grouped(int value) {
  final negative = value < 0;
  final digits = value.abs().toString();
  final buffer = StringBuffer();
  for (var i = 0; i < digits.length; i++) {
    if (i > 0 && (digits.length - i) % 3 == 0) {
      buffer.write('.');
    }
    buffer.write(digits[i]);
  }
  return negative ? '-${buffer.toString()}' : buffer.toString();
}
