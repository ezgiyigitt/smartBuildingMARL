import '../../../../core/widgets/status_page.dart';

class ResultsView extends StatusPage {
  const ResultsView({super.key})
    : super(
        title: 'Results and comparisons',
        body:
            'Comparisons bind to GET /api/results/{id} for phase5, phase6, and phase7. '
            'This page does not train. If a file is missing the API returns not run.',
      );
}
