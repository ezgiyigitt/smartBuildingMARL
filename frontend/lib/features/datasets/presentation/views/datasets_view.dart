import 'package:flutter/cupertino.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/theme/apple_style.dart';
import '../viewmodels/datasets_view_model.dart';

class DatasetsView extends ConsumerWidget {
  const DatasetsView({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final state = ref.watch(datasetsViewModelProvider);
    return ApplePage(
      title: 'Veri setleri',
      children: [
        const Text(
          'Kullanılmasına izin verilen kaynaklar. Anket dosyaları bu deponun içinde değildir.',
          style: AppleType.secondaryBody,
        ),
        if (state.loading)
          const Padding(
            padding: EdgeInsets.only(top: 28),
            child: Center(child: CupertinoActivityIndicator()),
          ),
        if (state.error != null)
          Padding(
            padding: const EdgeInsets.only(top: 16),
            child: Text(state.error!, style: AppleType.footnote.copyWith(color: AppleColors.systemRed)),
          ),
        if (state.records.isNotEmpty) ...[
          const AppleSectionLabel('Kaynaklar'),
          AppleInsetGroup(
            children: [
              for (final item in state.records)
                Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(item.title, style: AppleType.headline),
                      const SizedBox(height: 4),
                      Text(
                        'Durum: ${item.status}. Rol: ${item.role}.',
                        style: AppleType.footnote,
                      ),
                      Text(
                        item.mergeWithCitylearn
                            ? 'Simülasyon satırlarıyla birleştirilir.'
                            : 'Simülasyon satırlarıyla birleştirilmez.',
                        style: AppleType.footnote,
                      ),
                    ],
                  ),
                ),
            ],
          ),
          const AppleSectionFooter(
            'Anket katılımcıları ile simülasyondaki bina sakinleri aynı kişiler değildir.',
          ),
        ],
      ],
    );
  }
}
