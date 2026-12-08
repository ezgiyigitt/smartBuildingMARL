import '../../../../core/widgets/status_page.dart';

class OccupancyForecastingView extends StatusPage {
  const OccupancyForecastingView({super.key})
    : super(
        title: 'Kişi sayısı',
        body:
            'Simülasyondaki kişi sayısı ile anket katılımcıları aynı insanlar değildir. '
            'Bu sayfa tahmin çalıştırmaz. Sayılar ana sayfadadır.',
        footnote: 'Bu sayfa deney çalıştırmaz.',
      );
}
