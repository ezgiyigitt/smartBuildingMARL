import '../../../../core/widgets/status_page.dart';

class ComfortAnalysisView extends StatusPage {
  const ComfortAnalysisView({super.key})
    : super(
        title: 'Konfor',
        body:
            'Bu simülasyonda kimseye “sıcak mısın?” diye sorulmadı. '
            'Ana sayfadaki yüzde, iç sıcaklığın ayar bandının dışında kaldığı saatlerin payıdır. '
            'Tahmin edilen ısıl duyum bir anket sonucu değildir.',
        footnote: 'Bu sayfa deney çalıştırmaz.',
      );
}
