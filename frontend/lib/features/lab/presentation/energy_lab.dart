import 'dart:async';
import 'dart:math' as math;

import 'package:dio/dio.dart';
import 'package:flutter/cupertino.dart';
import 'package:flutter/gestures.dart';

import '../../../core/constants/api_constants.dart';

class EnergyLab extends StatefulWidget {
  const EnergyLab({super.key});

  @override
  State<EnergyLab> createState() => _EnergyLabState();
}

class _EnergyLabState extends State<EnergyLab> {
  Brightness? _forced;
  int _tab = 0;
  _Episode? _episode;
  int _index = 0;
  bool _playing = false;
  double _speed = 1;
  String _status = '';
  Timer? _play;
  Timer? _poll;
  String _building = 'Building_1';
  String _controller = 'business_as_usual';

  @override
  void dispose() {
    _play?.cancel();
    _poll?.cancel();
    super.dispose();
  }

  void _toggleTheme() {
    final current = _forced ?? WidgetsBinding.instance.platformDispatcher.platformBrightness;
    setState(() => _forced = current == Brightness.dark ? Brightness.light : Brightness.dark);
  }

  Future<void> _openLatest() async {
    try {
      final response = await Dio(BaseOptions(baseUrl: ApiConstants.baseUrl)).get<Map<String, dynamic>>('/api/episode/latest');
      final episode = _Episode.fromJson(response.data ?? {});
      if (!mounted) return;
      setState(() {
        _episode = episode.steps.isEmpty ? null : episode;
        _index = 0;
        _playing = false;
        _status = episode.steps.isEmpty ? 'not run' : 'completed';
      });
    } catch (error) {
      if (mounted) setState(() => _status = _explain(error));
    }
  }

  Future<void> _start() async {
    _play?.cancel();
    setState(() {
      _playing = false;
      _status = 'running';
    });
    try {
      final dio = Dio(BaseOptions(baseUrl: ApiConstants.baseUrl));
      final started = await dio.post<Map<String, dynamic>>(
        '/api/episode/start',
        data: {'controller': _controller, 'building': _building, 'steps': 24},
      );
      final jobId = started.data?['job_id']?.toString();
      if (jobId == null) {
        setState(() => _status = 'error: job id missing');
        return;
      }
      _poll?.cancel();
      _poll = Timer.periodic(const Duration(seconds: 1), (timer) async {
        try {
          final status = await dio.get<Map<String, dynamic>>('/api/episode/$jobId');
          final name = status.data?['status']?.toString() ?? 'not run';
          if (name == 'running') return;
          timer.cancel();
          if (name == 'completed') {
            await _openLatest();
          } else if (mounted) {
            setState(() => _status = status.data?['message']?.toString() ?? name);
          }
        } catch (error) {
          timer.cancel();
          if (mounted) setState(() => _status = _explain(error));
        }
      });
    } catch (error) {
      if (mounted) setState(() => _status = _explain(error));
    }
  }

  void _needSeries(String control) {
    setState(() => _status = '$control: not run. Önce bölüm açın veya başlatın.');
  }

  void _setPlaying(bool value) {
    if (_episode == null || _episode!.steps.isEmpty) return;
    _play?.cancel();
    setState(() => _playing = value);
    if (!value) return;
    final milliseconds = (700 / _speed).round();
    _play = Timer.periodic(Duration(milliseconds: milliseconds), (timer) {
      if (_episode == null) return;
      if (_index >= _episode!.steps.length - 1) {
        timer.cancel();
        setState(() => _playing = false);
        return;
      }
      setState(() => _index += 1);
    });
  }

  @override
  Widget build(BuildContext context) {
    final brightness = _forced ?? WidgetsBinding.instance.platformDispatcher.platformBrightness;
    final frame = _episode == null ? null : _episode!.steps[_index.clamp(0, _episode!.steps.length - 1)];
    return CupertinoApp(
      title: 'Building Energy Lab',
      debugShowCheckedModeBanner: false,
      theme: CupertinoThemeData(brightness: brightness),
      scrollBehavior: const _ClickScrollBehavior(),
      home: Builder(builder: (context) => CupertinoPageScaffold(
        backgroundColor: CupertinoColors.systemGroupedBackground,
        child: Column(
          children: [
            Expanded(
              child: switch (_tab) {
                0 => _HousePage(
                    title: 'Ana',
                    episode: _episode,
                    frame: frame,
                    building: _building,
                    onTheme: _toggleTheme,
                  ),
                1 => _SimulationPage(
                    episode: _episode,
                    frame: frame,
                    building: _building,
                    controller: _controller,
                    status: _status,
                    index: _index,
                    playing: _playing,
                    speed: _speed,
                    onBuilding: (value) => setState(() => _building = value),
                    onController: (value) => setState(() => _controller = value),
                    onStart: _start,
                    onOpen: _openLatest,
                    onPlay: () => _episode == null ? _needSeries('Oynat') : _setPlaying(true),
                    onPause: () => _episode == null ? _needSeries('Durdur') : _setPlaying(false),
                    onReset: () {
                      if (_episode == null) {
                        _needSeries('Başa sar');
                        return;
                      }
                      _setPlaying(false);
                      setState(() => _index = 0);
                    },
                    onSpeed: (value) {
                      if (_episode == null) {
                        _needSeries('Hız');
                        return;
                      }
                      setState(() => _speed = value);
                      if (_playing) _setPlaying(true);
                    },
                    onScrub: (value) {
                      if (_episode == null) {
                        _needSeries('Kaydırma');
                        return;
                      }
                      _setPlaying(false);
                      setState(() => _index = value.round());
                    },
                    onTheme: _toggleTheme,
                  ),
                2 => _TextPage(title: 'Deneyler', onTheme: _toggleTheme, body: 'Mevsim, batarya boyutu, fiyat, karbon ve talep gerilimi bu kısa bölümde yok. Başlat, Simülasyon sekmesindeki kayıtlı kontrolcüleri koşar.'),
                _ => _TextPage(
                    title: 'Analiz',
                    onTheme: _toggleTheme,
                    body: _episode == null
                        ? 'not run'
                        : '${_episode!.stepCount} adım, ${_episode!.controller}. En az elektrik kazanan değildir. İstatistiksel test: not run.',
                  ),
              },
            ),
            CupertinoTabBar(
              currentIndex: _tab,
              backgroundColor: CupertinoColors.systemBackground.resolveFrom(context).withValues(alpha: 0.9),
              activeColor: CupertinoColors.activeBlue,
              inactiveColor: CupertinoColors.systemGrey,
              height: 50,
              iconSize: 22,
              onTap: (index) => setState(() {
                _tab = index;
                _status = switch (index) {
                  0 => 'Ana',
                  1 => 'Simülasyon',
                  2 => 'Deneyler',
                  _ => 'Analiz',
                };
              }),
              items: const [
                BottomNavigationBarItem(icon: Icon(CupertinoIcons.house), label: 'Ana'),
                BottomNavigationBarItem(icon: Icon(CupertinoIcons.play_circle), label: 'Simülasyon'),
                BottomNavigationBarItem(icon: Icon(CupertinoIcons.square_list), label: 'Deneyler'),
                BottomNavigationBarItem(icon: Icon(CupertinoIcons.chart_bar), label: 'Analiz'),
              ],
            ),
          ],
        ),
      )),
    );
  }
}

class _HousePage extends StatelessWidget {
  const _HousePage({required this.title, required this.episode, required this.frame, required this.building, required this.onTheme});

  final String title;
  final _Episode? episode;
  final _Frame? frame;
  final String building;
  final VoidCallback onTheme;

  @override
  Widget build(BuildContext context) {
    return CustomScrollView(
      slivers: [
        SliverToBoxAdapter(child: _TitleBar(title: title, onTheme: onTheme)),
        SliverFillRemaining(
          hasScrollBody: false,
          child: Padding(
            padding: const EdgeInsets.fromLTRB(20, 8, 20, 20),
            child: _HouseStage(episode: episode, frame: frame, building: building),
          ),
        ),
      ],
    );
  }
}

class _SimulationPage extends StatelessWidget {
  const _SimulationPage({
    required this.episode,
    required this.frame,
    required this.building,
    required this.controller,
    required this.status,
    required this.index,
    required this.playing,
    required this.speed,
    required this.onBuilding,
    required this.onController,
    required this.onStart,
    required this.onOpen,
    required this.onPlay,
    required this.onPause,
    required this.onReset,
    required this.onSpeed,
    required this.onScrub,
    required this.onTheme,
  });

  final _Episode? episode;
  final _Frame? frame;
  final String building;
  final String controller;
  final String status;
  final int index;
  final bool playing;
  final double speed;
  final ValueChanged<String> onBuilding;
  final ValueChanged<String> onController;
  final VoidCallback onStart;
  final VoidCallback onOpen;
  final VoidCallback onPlay;
  final VoidCallback onPause;
  final VoidCallback onReset;
  final ValueChanged<double> onSpeed;
  final ValueChanged<double> onScrub;
  final VoidCallback onTheme;

  @override
  Widget build(BuildContext context) {
    final ready = episode != null && episode!.steps.isNotEmpty;
    return CustomScrollView(
      slivers: [
        SliverToBoxAdapter(child: _TitleBar(title: 'Simülasyon', onTheme: onTheme)),
        SliverToBoxAdapter(
          child: Padding(
            padding: const EdgeInsets.fromLTRB(20, 8, 20, 24),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                SizedBox(height: 280, child: _HouseStage(episode: episode, frame: frame, building: building)),
                const SizedBox(height: 16),
                CupertinoSlidingSegmentedControl<String>(
                  groupValue: building,
                  children: const {
                    'Building_1': Text('1'),
                    'Building_2': Text('2'),
                    'Building_3': Text('3'),
                  },
                  onValueChanged: (value) {
                    if (value != null) onBuilding(value);
                  },
                ),
                const SizedBox(height: 12),
                CupertinoButton(padding: EdgeInsets.zero, onPressed: () => _pickController(context), child: Text(_controllerLabel(controller))),
                CupertinoButton.filled(
                  onPressed: status == 'running' ? () {} : onStart,
                  child: Text(status == 'running' ? 'Çalışıyor' : 'Başlat'),
                ),
                Text(status.isEmpty ? 'Hazır' : status),
                const SizedBox(height: 8),
                Row(
                  children: [
                    CupertinoButton(onPressed: onPlay, child: const Icon(CupertinoIcons.play_fill)),
                    CupertinoButton(onPressed: onPause, child: const Icon(CupertinoIcons.pause_fill)),
                    CupertinoButton(onPressed: onReset, child: const Icon(CupertinoIcons.backward_end_fill)),
                    CupertinoButton(onPressed: () => onSpeed(speed == 1 ? 2 : 1), child: Text(speed == 1 ? '1×' : '2×')),
                  ],
                ),
                CupertinoSlider(
                  value: ready ? index.toDouble() : 0,
                  max: ready ? (episode!.steps.length - 1).toDouble() : 1,
                  onChanged: onScrub,
                ),
                if (!ready) const Text('Oynatıcı: not run. Bölüm yazılınca açılır.'),
                CupertinoButton(onPressed: onOpen, child: const Text('Son yazılan bölümü aç')),
              ],
            ),
          ),
        ),
      ],
    );
  }

  void _pickController(BuildContext context) {
    showCupertinoModalPopup<void>(
      context: context,
      builder: (context) => CupertinoActionSheet(
        actions: [
          for (final id in const ['business_as_usual', 'basic_rbc', 'comfort_price_rbc', 'random'])
            CupertinoActionSheetAction(onPressed: () { onController(id); Navigator.pop(context); }, child: Text(_controllerLabel(id))),
        ],
        cancelButton: CupertinoActionSheetAction(onPressed: () => Navigator.pop(context), child: const Text('Vazgeç')),
      ),
    );
  }
}

class _TextPage extends StatelessWidget {
  const _TextPage({required this.title, required this.body, required this.onTheme});

  final String title;
  final String body;
  final VoidCallback onTheme;

  @override
  Widget build(BuildContext context) {
    return CustomScrollView(
      slivers: [
        SliverToBoxAdapter(child: _TitleBar(title: title, onTheme: onTheme)),
        SliverToBoxAdapter(child: Padding(padding: const EdgeInsets.all(20), child: Text(body, style: const TextStyle(fontSize: 17, height: 1.4)))),
      ],
    );
  }
}

class _HouseStage extends StatefulWidget {
  const _HouseStage({required this.episode, required this.frame, required this.building});

  final _Episode? episode;
  final _Frame? frame;
  final String building;

  @override
  State<_HouseStage> createState() => _HouseStageState();
}

class _HouseStageState extends State<_HouseStage> {
  double _yaw = -0.6;
  double _scale = 1;
  final _targets = <String, Offset>{};

  @override
  Widget build(BuildContext context) {
    final step = widget.frame?.buildings[widget.building];
    return Listener(
      onPointerSignal: (event) {
        if (event is PointerScrollEvent) {
          setState(() => _scale = (_scale * (event.scrollDelta.dy > 0 ? 0.92 : 1.08)).clamp(0.85, 2.1));
        }
      },
      child: GestureDetector(
      onPanUpdate: (details) {
        setState(() => _yaw = (_yaw + details.delta.dx * 0.008).clamp(-1.1, 1.1));
      },
      onTapUp: (details) {
        final hit = _targets.entries.where((entry) => (entry.value - details.localPosition).distance < 36);
        if (hit.isEmpty) return;
        final part = hit.first.key;
        final text = _sheetText(part, step, widget.episode?.absent ?? const []);
        showCupertinoModalPopup<void>(
          context: context,
          builder: (context) => CupertinoActionSheet(
            title: Text(part),
            message: Text(text),
            cancelButton: CupertinoActionSheetAction(onPressed: () => Navigator.pop(context), child: const Text('Kapat')),
          ),
        );
      },
      child: CustomPaint(
        painter: _HouseMeshPainter(
          yaw: _yaw,
          scale: _scale,
          step: step,
          targets: _targets,
        ),
        child: const SizedBox.expand(),
      ),
    ),
    );
  }
}

class _TitleBar extends StatelessWidget {
  const _TitleBar({required this.title, required this.onTheme});

  final String title;
  final VoidCallback onTheme;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.fromLTRB(20, 28, 12, 8),
      child: Row(
        children: [
          Expanded(child: Text(title, style: const TextStyle(fontSize: 34, fontWeight: FontWeight.w700))),
          CupertinoButton(onPressed: onTheme, child: const Icon(CupertinoIcons.settings)),
        ],
      ),
    );
  }
}

class _ClickScrollBehavior extends CupertinoScrollBehavior {
  const _ClickScrollBehavior();

  @override
  Set<PointerDeviceKind> get dragDevices => const {
        PointerDeviceKind.touch,
        PointerDeviceKind.stylus,
        PointerDeviceKind.trackpad,
      };
}

String _explain(Object error) {
  if (error is DioException) {
    final uri = error.requestOptions.uri;
    return 'API hatası: ${error.message ?? error.type.name}. $uri';
  }
  return 'API hatası: $error';
}

String _sheetText(String part, _BuildingStep? step, List<String> absent) {
  if (step == null) return 'not run';
  final lines = <String>[];
  void add(String label, String key, Map<String, double> source) {
    final value = source[key];
    if (value == null) {
      if (absent.contains(key) || true) lines.add('$label: bu kanal bu adımda yok');
    } else {
      lines.add('$label: ${value.toStringAsFixed(3)}');
    }
  }
  if (part == 'Soğutma') {
    add('Komut', 'cooling_device', step.actions);
    add('İç sıcaklık', 'indoor_dry_bulb_temperature', step.observations);
    add('Ayar', 'indoor_dry_bulb_temperature_cooling_set_point', step.observations);
  } else if (part == 'Sıcak su') {
    add('Komut', 'dhw_storage', step.actions);
    add('Doluluk', 'dhw_storage_soc', step.observations);
  } else {
    add('Komut', 'electrical_storage', step.actions);
    add('Doluluk', 'electrical_storage_soc', step.observations);
  }
  final missing = lines.where((line) => line.contains('yok')).length;
  if (missing == lines.length) return 'Bu kanal kayıtta yok.';
  return lines.where((line) => !line.contains('yok')).join('\n');
}

class _Vec {
  const _Vec(this.x, this.y, this.z);
  final double x;
  final double y;
  final double z;
}

class _Tri {
  const _Tri(this.a, this.b, this.c, this.color, {this.part});
  final _Vec a;
  final _Vec b;
  final _Vec c;
  final Color color;
  final String? part;
}

class _HouseMeshPainter extends CustomPainter {
  _HouseMeshPainter({required this.yaw, required this.scale, required this.step, required this.targets});

  final double yaw;
  final double scale;
  final _BuildingStep? step;
  final Map<String, Offset> targets;

  @override
  void paint(Canvas canvas, Size size) {
    targets.clear();
    final cooling = step?.actions['cooling_device'];
    final battery = step?.observations['electrical_storage_soc'];
    final dhw = step?.observations['dhw_storage_soc'];
    final tris = <_Tri>[
      ..._box(const _Vec(-0.9, -1, 0), const _Vec(0.9, 0.35, 0), const Color(0xFFF7F4EE)),
      ..._box(const _Vec(-0.9, 0.35, -0.55), const _Vec(0.9, 1.15, 0), const Color(0xFFE7E1D6)),
      ..._roofMesh(),
      if (cooling != null)
        ..._box(const _Vec(-0.2, 1.15, -0.2), _Vec(0.25, 1.15 + 0.18 + cooling * 0.25, 0.05), Color.lerp(const Color(0xFFC5CED6), const Color(0xFF8A6244), cooling)!, part: 'Soğutma'),
      if (battery != null)
        ..._box(_Vec(-1.25, -1, -0.15), _Vec(-1.0, -1 + 0.15 + battery * 0.7, 0.15), const Color(0xFF3C4450), part: 'Batarya'),
      if (dhw != null)
        ..._box(_Vec(1.05, -1, -0.1), _Vec(1.28, -1 + 0.2 + dhw * 0.8, 0.12), const Color(0xFF9AA1A6), part: 'Sıcak su'),
    ];
    final drawn = <({Path path, Color color, double depth, String? part, Offset center})>[];
    for (final tri in tris) {
      final pa = _project(tri.a, size);
      final pb = _project(tri.b, size);
      final pc = _project(tri.c, size);
      final depth = (_depth(tri.a) + _depth(tri.b) + _depth(tri.c)) / 3;
      drawn.add((
        path: Path()
          ..moveTo(pa.dx, pa.dy)
          ..lineTo(pb.dx, pb.dy)
          ..lineTo(pc.dx, pc.dy)
          ..close(),
        color: tri.color,
        depth: depth,
        part: tri.part,
        center: Offset((pa.dx + pb.dx + pc.dx) / 3, (pa.dy + pb.dy + pc.dy) / 3),
      ));
    }
    drawn.sort((a, b) => b.depth.compareTo(a.depth));
    for (final face in drawn) {
      canvas.drawPath(face.path, Paint()..color = face.color);
      if (face.part != null) targets[face.part!] = face.center;
    }
  }

  Offset _project(_Vec v, Size size) {
    final x = v.x * math.cos(yaw) + v.z * math.sin(yaw);
    final z = -v.x * math.sin(yaw) + v.z * math.cos(yaw);
    final f = scale * 140 / (3.4 + z);
    return Offset(size.width / 2 + x * f, size.height * 0.72 - v.y * f);
  }

  double _depth(_Vec v) => -v.x * math.sin(yaw) + v.z * math.cos(yaw);

  @override
  bool shouldRepaint(covariant _HouseMeshPainter oldDelegate) => true;
}

List<_Tri> _box(_Vec min, _Vec max, Color color, {String? part}) {
  final a = min;
  final b = _Vec(max.x, min.y, min.z);
  final c = _Vec(max.x, max.y, min.z);
  final d = _Vec(min.x, max.y, min.z);
  final e = _Vec(min.x, min.y, max.z);
  final f = _Vec(max.x, min.y, max.z);
  final g = max;
  final h = _Vec(min.x, max.y, max.z);
  _Tri t(_Vec p, _Vec q, _Vec r) => _Tri(p, q, r, color, part: part);
  return [t(a, b, c), t(a, c, d), t(e, h, g), t(e, g, f), t(d, c, g), t(d, g, h), t(a, e, f), t(a, f, b), t(a, d, h), t(a, h, e), t(b, f, g), t(b, g, c)];
}

List<_Tri> _roofMesh() {
  return _box(const _Vec(-1.05, 1.05, -0.7), const _Vec(1.05, 1.28, 0.15), const Color(0xFFD5CFC4));
}

class _Episode {
  _Episode({required this.controller, required this.steps, required this.absent, required this.stepCount});
  final String controller;
  final List<_Frame> steps;
  final List<String> absent;
  final int stepCount;
  factory _Episode.fromJson(Map<String, dynamic> json) {
    final raw = json['steps'];
    final steps = <_Frame>[];
    if (raw is List) {
      for (final item in raw) {
        if (item is Map) steps.add(_Frame.fromJson(Map<String, dynamic>.from(item)));
      }
    }
    final absent = json['absent_channels'];
    return _Episode(
      controller: json['controller']?.toString() ?? '',
      steps: steps,
      absent: absent is List ? [for (final item in absent) item.toString()] : const [],
      stepCount: steps.length,
    );
  }
}

class _Frame {
  _Frame(this.buildings);
  final Map<String, _BuildingStep> buildings;
  factory _Frame.fromJson(Map<String, dynamic> json) {
    final raw = json['buildings'];
    final buildings = <String, _BuildingStep>{};
    if (raw is Map) {
      raw.forEach((key, value) {
        if (value is Map) buildings[key.toString()] = _BuildingStep.fromJson(Map<String, dynamic>.from(value));
      });
    }
    return _Frame(buildings);
  }
}

class _BuildingStep {
  _BuildingStep(this.observations, this.actions);
  final Map<String, double> observations;
  final Map<String, double> actions;
  factory _BuildingStep.fromJson(Map<String, dynamic> json) {
    return _BuildingStep(_nums(json['observations']), _nums(json['actions']));
  }
}

Map<String, double> _nums(Object? raw) {
  final out = <String, double>{};
  if (raw is Map) {
    raw.forEach((key, value) {
      if (value is num) out[key.toString()] = value.toDouble();
    });
  }
  return out;
}

String _controllerLabel(String id) {
  return switch (id) {
    'business_as_usual' => 'Soğutma kapalı',
    'basic_rbc' => 'Sabit kural',
    'comfort_price_rbc' => 'Fiyat kuralı',
    'random' => 'Rastgele',
    _ => id,
  };
}
