import 'package:flutter/cupertino.dart';
import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../theme/apple_style.dart';

class ResearchShell extends StatelessWidget {
  const ResearchShell({super.key, required this.child});

  final Widget child;

  static const _items = [
    _NavItem(label: 'Sonuçlar', path: '/', icon: CupertinoIcons.chart_bar),
    _NavItem(label: 'Veri setleri', path: '/datasets', icon: CupertinoIcons.square_stack_3d_up),
  ];

  @override
  Widget build(BuildContext context) {
    final location = GoRouterState.of(context).uri.path;
    final selected = _indexFor(location);
    return ColoredBox(
      color: AppleColors.groupedBackground,
      child: Row(
        children: [
          SizedBox(
            width: 220,
            child: ColoredBox(
              color: AppleColors.sidebar,
              child: Padding(
                padding: const EdgeInsets.fromLTRB(12, 22, 12, 16),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    const Padding(
                      padding: EdgeInsets.fromLTRB(8, 4, 8, 4),
                      child: Text(
                        'Simülasyon',
                        style: TextStyle(
                          fontSize: 22,
                          fontWeight: FontWeight.w700,
                          letterSpacing: 0.2,
                          color: AppleColors.label,
                        ),
                      ),
                    ),
                    const Padding(
                      padding: EdgeInsets.fromLTRB(8, 0, 8, 14),
                      child: Text('Kayıtlı sonuçlar', style: AppleType.footnote),
                    ),
                    for (var index = 0; index < _items.length; index++)
                      _SidebarButton(
                        item: _items[index],
                        selected: index == selected,
                        onTap: () => context.go(_items[index].path),
                      ),
                  ],
                ),
              ),
            ),
          ),
          const ColoredBox(
            color: AppleColors.separator,
            child: SizedBox(width: 0.5, height: double.infinity),
          ),
          Expanded(child: child),
        ],
      ),
    );
  }

  int _indexFor(String location) {
    final match = _items.indexWhere(
      (item) => item.path != '/' && location.startsWith(item.path),
    );
    return match == -1 ? 0 : match;
  }
}

class _NavItem {
  const _NavItem({required this.label, required this.path, required this.icon});

  final String label;
  final String path;
  final IconData icon;
}

class _SidebarButton extends StatefulWidget {
  const _SidebarButton({
    required this.item,
    required this.selected,
    required this.onTap,
  });

  final _NavItem item;
  final bool selected;
  final VoidCallback onTap;

  @override
  State<_SidebarButton> createState() => _SidebarButtonState();
}

class _SidebarButtonState extends State<_SidebarButton> {
  bool _hover = false;

  @override
  Widget build(BuildContext context) {
    final background = widget.selected
        ? AppleColors.systemBlue
        : _hover
        ? const Color(0x14000000)
        : Colors.transparent;
    final foreground = widget.selected ? Colors.white : AppleColors.label;
    final iconColor = widget.selected ? Colors.white : AppleColors.systemBlue;
    return Padding(
      padding: const EdgeInsets.only(bottom: 2),
      child: MouseRegion(
        onEnter: (_) => setState(() => _hover = true),
        onExit: (_) => setState(() => _hover = false),
        child: GestureDetector(
          onTap: widget.onTap,
          behavior: HitTestBehavior.opaque,
          child: DecoratedBox(
            decoration: BoxDecoration(
              color: background,
              borderRadius: BorderRadius.circular(6),
            ),
            child: ConstrainedBox(
              constraints: const BoxConstraints(minHeight: 32),
              child: Padding(
                padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 6),
                child: Row(
                  children: [
                    Icon(widget.item.icon, size: 16, color: iconColor),
                    const SizedBox(width: 8),
                    Text(widget.item.label, style: AppleType.sidebar.copyWith(color: foreground)),
                  ],
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
