import 'package:carga_app/main.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';

void main() {
  setUp(() {
    SharedPreferences.setMockInitialValues({});
  });

  testWidgets('CargaApp inicializa em modo offline em 390x844 sem overflows',
      (WidgetTester tester) async {
    tester.view.physicalSize = const Size(390, 844);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(tester.view.reset);

    await tester.pumpWidget(const CargaApp());
    await tester.pumpAndSettle();

    expect(find.text('Carga'), findsOneWidget);
    expect(find.text('Ajustes'), findsOneWidget);
    expect(find.text('Viagem'), findsWidgets);
    expect(
      find.textContaining('Servidor não configurado'),
      findsOneWidget,
    );
    expect(find.text('Nenhuma viagem aberta no momento'), findsOneWidget);

    await tester.tap(find.text('Simular compra no Radar'));
    await tester.pumpAndSettle();

    expect(find.text('Dados da carga'), findsOneWidget);
    expect(find.text('Lucro líquido esperado'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });
}
