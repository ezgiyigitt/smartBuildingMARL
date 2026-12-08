import '../../../../core/widgets/status_page.dart';

class ExperimentsView extends StatusPage {
  const ExperimentsView({super.key})
    : super(
        title: 'Deneyler',
        body:
            'Eğitim bu ekrandan başlamaz. Kayıtlı karşılaştırma ana sayfadaki tablodadır.',
        footnote: 'Bu sayfa deney çalıştırmaz.',
      );
}
