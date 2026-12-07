import 'package:flutter/material.dart';

import '../theme/apple_style.dart';

class StatusPage extends StatelessWidget {
  const StatusPage({
    super.key,
    required this.title,
    required this.body,
    this.footnote = 'Bu sayfa deney çalıştırmaz.',
  });

  final String title;
  final String body;
  final String footnote;

  @override
  Widget build(BuildContext context) {
    return ApplePage(
      title: title,
      children: [
        Text(body, style: AppleType.secondaryBody),
        const SizedBox(height: 16),
        Text(footnote, style: AppleType.footnote),
      ],
    );
  }
}
