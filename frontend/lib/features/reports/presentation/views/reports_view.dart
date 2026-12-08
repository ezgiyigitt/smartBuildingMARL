import '../../../../core/widgets/status_page.dart';

class ReportsView extends StatusPage {
  const ReportsView({super.key})
    : super(
        title: 'Raporlar',
        body:
            'Uzun raporlar docs klasöründedir: PHASE5_REPORT.md, PHASE6_REPORT.md ve PHASE7_REPORT.md. '
            'Ana sayfa aynı sayıların kısa halini gösterir. Eksik dosya “koşulmadı” diye yazılır.',
        footnote: 'Bu sayfa deney çalıştırmaz.',
      );
}