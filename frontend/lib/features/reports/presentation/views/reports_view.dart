import '../../../../core/widgets/status_page.dart';

class ReportsView extends StatusPage {
  const ReportsView({super.key})
    : super(
        title: 'Scientific reports',
        body:
            'Exports read files already on disk via GET /api/reports/{id}/export?format=json|csv|pdf. '
            'This page does not train and does not invent numbers. Missing files are not run.',
      );
}
