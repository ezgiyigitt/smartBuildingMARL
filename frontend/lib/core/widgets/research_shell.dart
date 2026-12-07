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
            width: 240,
            child: ColoredBox(
              color: AppleColors.sidebar,
              child: Padding(
                padding: const EdgeInsets.fromLTRB(12, 28, 12, 16),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    const Padding(
                      padding: EdgeInsets.fromLTRB(10, 0, 10, 16),
                      child: Text('Bina', style: AppleType.sidebar),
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
        ? AppleColors.selection
        : _hover
        ? const Color(0x14000000)
        : Colors.transparent;
    return Padding(
      padding: const EdgeInsets.only(bottom: 2),
      child: MouseRegion(
        onEnter: (_) => setState(() => _hover = true),
        onExit: (_) => setState(() => _hover = false),
        child: Material(
          color: background,
          borderRadius: BorderRadius.circular(8),
          child: InkWell(
            onTap: widget.onTap,
            borderRadius: BorderRadius.circular(8),
            child: ConstrainedBox(
              constraints: const BoxConstraints(minHeight: 36),
              child: Padding(
                padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 8),
                child: Row(
                  children: [
                    Icon(widget.item.icon, size: 18, color: AppleColors.systemBlue),
                    const SizedBox(width: 8),
                    Text(widget.item.label, style: AppleType.sidebar),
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
