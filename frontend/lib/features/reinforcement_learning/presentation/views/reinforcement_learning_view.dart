import '../../../../core/widgets/status_page.dart';

class ReinforcementLearningView extends StatusPage {
  const ReinforcementLearningView({super.key})
    : super(
        title: 'Reinforcement learning training',
        body:
            'POST /api/training/start returns a job id and does not run CityLearn. '
            'Retrain with backend/scripts/phase6_train.py. This view does not train.',
      );
}
