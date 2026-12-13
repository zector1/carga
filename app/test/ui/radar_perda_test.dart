import 'package:carga_app/data/local_store.dart';
import 'package:carga_app/main.dart';
import 'package:carga_app/state/carga_store.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';

void _configurarViewport390x844(WidgetTester tester) {
  tester.view.physicalSize = const Size(390, 844);
  tester.view.devicePixelRatio = 1.0;
  addTearDown(tester.view.reset);
}

Future<void> _abrirRadar(WidgetTester tester) async {
  final local = await LocalStore.getInstance();
  final store = CargaStore(localStore: local);
  await store.init();

  await tester.pumpWidget(CargaApp(store: store));
  await tester.pumpAndSettle();

  await tester.tap(find.text('Radar').last);
  await tester.pumpAndSettle();
}

Future<void> _preencherRadar(
  WidgetTester tester, {
  required String qtd,
  required String perda,
  String precoCompra = '30,00',
  String precoVenda = '50,00',
  String custoRota = '2.000,00',
}) async {
  await tester.enterText(find.byKey(const Key('radar_qtd_field')), qtd);
  await tester.enterText(find.byKey(const Key('radar_perda_field')), perda);
  await tester.enterText(
    find.byKey(const Key('radar_preco_compra_field')),
    precoCompra,
  );
  await tester.enterText(
    find.byKey(const Key('radar_preco_venda_field')),
    precoVenda,
  );
  await tester.enterText(
    find.byKey(const Key('radar_custo_rota_field')),
    custoRota,
  );
  await tester.pumpAndSettle();
}

void main() {
  setUp(() {
    SharedPreferences.setMockInitialValues({});
  });

  group('Radar explicação explícita da perda', () {
    testWidgets(
      'caso PDF (qtd = 100, perda 6,5%): exibe 100 un. − 6 perdas = 94 vendáveis',
      (WidgetTester tester) async {
        _configurarViewport390x844(tester);
        await _abrirRadar(tester);

        await _preencherRadar(
          tester,
          qtd: '100',
          perda: '6,5',
        );

        expect(find.text('100 un. − 6 perdas = 94 vendáveis'), findsOneWidget);
        expect(tester.takeException(), isNull);
      },
    );

    testWidgets(
      'caso 1 perda (qtd = 100, perda 1%): exibe singular 1 perda',
      (WidgetTester tester) async {
        _configurarViewport390x844(tester);
        await _abrirRadar(tester);

        await _preencherRadar(
          tester,
          qtd: '100',
          perda: '1',
        );

        expect(find.text('100 un. − 1 perda = 99 vendáveis'), findsOneWidget);
        expect(tester.takeException(), isNull);
      },
    );

    testWidgets(
      'caso 0 perda (qtd = 100, perda 0%): exibe sem perda',
      (WidgetTester tester) async {
        _configurarViewport390x844(tester);
        await _abrirRadar(tester);

        await _preencherRadar(
          tester,
          qtd: '100',
          perda: '0',
        );

        expect(find.text('100 un. sem perda = 100 vendáveis'), findsOneWidget);
        expect(tester.takeException(), isNull);
      },
    );
  });
}
