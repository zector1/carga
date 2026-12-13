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
  required String precoCompra,
  required String precoVenda,
  required String custoRota,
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

  group('Radar alerta explícito de teto de compra', () {
    testWidgets(
      'acima do teto (caso PDF): exibe teto R\$ 27,00 e diferença acima do teto',
      (WidgetTester tester) async {
        _configurarViewport390x844(tester);
        await _abrirRadar(tester);

        await _preencherRadar(
          tester,
          qtd: '100',
          perda: '6,5',
          precoCompra: '30,00',
          precoVenda: '50,00',
          custoRota: '2.000,00',
        );

        final alertaFinder = find.byKey(const Key('radar_teto_alerta'));
        expect(alertaFinder, findsOneWidget);
        expect(find.text('R\$ 27,00'), findsOneWidget);
        expect(
          find.descendant(
            of: alertaFinder,
            matching: find.text('Você está pagando R\$ 3,00 acima do teto'),
          ),
          findsOneWidget,
        );
        expect(tester.takeException(), isNull);
      },
    );

    testWidgets(
      'abaixo do teto: exibe teto R\$ 2,66 e margem abaixo do teto de compra',
      (WidgetTester tester) async {
        _configurarViewport390x844(tester);
        await _abrirRadar(tester);

        await _preencherRadar(
          tester,
          qtd: '3000',
          perda: '4',
          precoCompra: '2,15',
          precoVenda: '3,25',
          custoRota: '1.380,00',
        );

        final alertaFinder = find.byKey(const Key('radar_teto_alerta'));
        expect(alertaFinder, findsOneWidget);
        expect(find.text('R\$ 2,66'), findsOneWidget);
        expect(
          find.descendant(
            of: alertaFinder,
            matching: find.text('R\$ 0,51 abaixo do teto de compra'),
          ),
          findsOneWidget,
        );
        expect(tester.takeException(), isNull);
      },
    );

    testWidgets(
      'no limite do teto (diffTetoCentavos == 0): exibe aviso de limite',
      (WidgetTester tester) async {
        _configurarViewport390x844(tester);
        await _abrirRadar(tester);

        await _preencherRadar(
          tester,
          qtd: '100',
          perda: '6,5',
          precoCompra: '27,00',
          precoVenda: '50,00',
          custoRota: '2.000,00',
        );

        final alertaFinder = find.byKey(const Key('radar_teto_alerta'));
        expect(alertaFinder, findsOneWidget);
        expect(find.text('R\$ 27,00'), findsOneWidget);
        expect(
          find.descendant(
            of: alertaFinder,
            matching: find.text('Preço no limite do teto de compra'),
          ),
          findsOneWidget,
        );
        expect(tester.takeException(), isNull);
      },
    );
  });
}
