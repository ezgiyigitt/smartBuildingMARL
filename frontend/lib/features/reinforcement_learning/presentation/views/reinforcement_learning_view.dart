import '../../../../core/widgets/status_page.dart';

class ReinforcementLearningView extends StatusPage {
  const ReinforcementLearningView({super.key})
    : super(
        title: 'Eğitim',
        body:
            'Bu ekran model eğitmez. Yeniden eğitmek için proje klasöründe '
            'backend\\scripts\\phase6_train.py çalıştırılır. Sonuçlar ana sayfada görünür.',
        footnote: 'Bu sayfa deney çalıştırmaz.',
      );
}
