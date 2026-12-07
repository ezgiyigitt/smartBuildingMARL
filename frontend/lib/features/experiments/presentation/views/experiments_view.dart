import '../../../../core/widgets/status_page.dart';

class ExperimentsView extends StatusPage {
  const ExperimentsView({super.key})
    : super(
        title: 'Experiment configuration',
        body:
            'Runs already on disk are listed by GET /api/experiments. '
            'The Phase 6 reward is a documented default, not a sensitivity study. This page does not train.',
      );
}
