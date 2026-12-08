import 'package:flutter/material.dart';

/// Visual tokens aligned with Apple's Human Interface Guidelines.
/// The system font is used on purpose: San Francisco is not redistributed.
class AppleColors {
  static const groupedBackground = Color(0xFFF2F2F7);
  static const sidebar = Color(0xFFECECF1);
  static const cell = Color(0xFFFFFFFF);
  static const label = Color(0xFF000000);
  static const secondaryLabel = Color(0x993C3C43);
  static const separator = Color(0x5C3C3C43);
  static const systemBlue = Color(0xFF007AFF);
  static const systemRed = Color(0xFFFF3B30);
  /// UISegmentedControl track: system gray at 12% opacity.
  static const fill = Color(0x1F767680);
  static const selection = Color(0xFFD8D8DE);
  static const track = Color(0xFFE5E5EA);
}

class AppleType {
  static const largeTitle = TextStyle(
    fontSize: 26,
    height: 1.15,
    fontWeight: FontWeight.w700,
    letterSpacing: 0.2,
    color: AppleColors.label,
  );
  static const headline = TextStyle(
    fontSize: 17,
    height: 1.25,
    fontWeight: FontWeight.w600,
    color: AppleColors.label,
  );
  static const body = TextStyle(
    fontSize: 17,
    height: 1.35,
    fontWeight: FontWeight.w400,
    color: AppleColors.label,
  );
  static const secondaryBody = TextStyle(
    fontSize: 17,
    height: 1.35,
    fontWeight: FontWeight.w400,
    color: AppleColors.secondaryLabel,
  );
  static const value = TextStyle(
    fontSize: 17,
    height: 1.2,
    fontWeight: FontWeight.w400,
    color: AppleColors.secondaryLabel,
    fontFeatures: [FontFeature.tabularFigures()],
  );
  static const footnote = TextStyle(
    fontSize: 13,
    height: 1.35,
    fontWeight: FontWeight.w400,
    color: AppleColors.secondaryLabel,
  );
  static const sidebar = TextStyle(
    fontSize: 13,
    height: 1.2,
    fontWeight: FontWeight.w500,
    color: AppleColors.label,
  );
}

class ApplePage extends StatelessWidget {
  const ApplePage({super.key, required this.title, required this.children});

  final String title;
  final List<Widget> children;

  @override
  Widget build(BuildContext context) {
    return ColoredBox(
      color: AppleColors.groupedBackground,
      child: Align(
        alignment: Alignment.topCenter,
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 720),
          child: ListView(
            padding: const EdgeInsets.fromLTRB(20, 24, 20, 32),
            children: [
              Text(title, style: AppleType.largeTitle),
              const SizedBox(height: 8),
              ...children,
            ],
          ),
        ),
      ),
    );
  }
}

class AppleInsetGroup extends StatelessWidget {
  const AppleInsetGroup({super.key, required this.children});

  final List<Widget> children;

  @override
  Widget build(BuildContext context) {
    return DecoratedBox(
      decoration: BoxDecoration(
        color: AppleColors.cell,
        borderRadius: BorderRadius.circular(10),
      ),
      child: ClipRRect(
        borderRadius: BorderRadius.circular(10),
        child: Column(
          children: [
            for (var index = 0; index < children.length; index++) ...[
              if (index > 0)
                const ColoredBox(
                  color: AppleColors.cell,
                  child: Padding(
                    padding: EdgeInsets.only(left: 16),
                    child: ColoredBox(
                      color: AppleColors.separator,
                      child: SizedBox(height: 0.5, width: double.infinity),
                    ),
                  ),
                ),
              children[index],
            ],
          ],
        ),
      ),
    );
  }
}

class AppleSectionLabel extends StatelessWidget {
  const AppleSectionLabel(this.text, {super.key});

  final String text;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.fromLTRB(16, 18, 16, 8),
      child: Text(text, style: AppleType.footnote),
    );
  }
}

class AppleSectionFooter extends StatelessWidget {
  const AppleSectionFooter(this.text, {super.key});

  final String text;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.fromLTRB(16, 8, 16, 0),
      child: Text(text, style: AppleType.footnote),
    );
  }
}

class AppleSegmentedControl extends StatelessWidget {
  const AppleSegmentedControl({
    super.key,
    required this.labels,
    required this.selectedIndex,
    required this.onChanged,
  });

  final List<String> labels;
  final int selectedIndex;
  final ValueChanged<int> onChanged;

  @override
  Widget build(BuildContext context) {
    return DecoratedBox(
      decoration: BoxDecoration(
        color: AppleColors.fill,
        borderRadius: BorderRadius.circular(9),
      ),
      child: Padding(
        padding: const EdgeInsets.all(2),
        child: Row(
          children: [
            for (var index = 0; index < labels.length; index++)
              Expanded(
                child: _Segment(
                  label: labels[index],
                  selected: index == selectedIndex,
                  onTap: () => onChanged(index),
                ),
              ),
          ],
        ),
      ),
    );
  }
}

class _Segment extends StatelessWidget {
  const _Segment({
    required this.label,
    required this.selected,
    required this.onTap,
  });

  final String label;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.all(1),
      child: DecoratedBox(
        decoration: BoxDecoration(
          color: selected ? AppleColors.cell : Colors.transparent,
          borderRadius: BorderRadius.circular(7),
          boxShadow: selected
              ? const [BoxShadow(color: Color(0x14000000), blurRadius: 1, offset: Offset(0, 1))]
              : null,
        ),
        child: GestureDetector(
          onTap: onTap,
          behavior: HitTestBehavior.opaque,
          child: ConstrainedBox(
            constraints: const BoxConstraints(minHeight: 28),
            child: Center(
              child: Padding(
                padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 6),
                child: Text(
                  label,
                  textAlign: TextAlign.center,
                  style: const TextStyle(
                    fontSize: 13,
                    fontWeight: FontWeight.w600,
                    letterSpacing: -0.08,
                    color: AppleColors.label,
                  ),
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
