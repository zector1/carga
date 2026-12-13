import 'package:carga_app/data/local_store.dart';
import 'package:carga_app/domain/domain.dart';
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

void main() {
  setUp(() {
    SharedPreferences.setMockInitialValues({});
  });

  group('Radar layout em 390x844', () {
    testWidgets(
      'resultado aparece acima de Dados da carga e 100% acima da dobra sem rolagem',
      (WidgetTester tester) async {
        _configurarViewport390x844(tester);

        final local = await LocalStore.getInstance();
        await local.saveParametros(
          Parametros(
            ownerId: '',
            precoVendaEsperadoCentavos: 325,
            custoRotaCentavos: 138000,
            perdaMinBps: 200,
            perdaMaxBps: 700,
          ),
        );
        final store = CargaStore(localStore: local);
        await store.init();

        await tester.pumpWidget(CargaApp(store: store));
        await tester.pumpAndSettle();

        await tester.tap(find.text('Radar').last);
        await tester.pumpAndSettle();

        final resultadoFinder = find.byKey(const Key('radar_resultado_card'));
        final dadosCardFinder = find.byKey(const Key('radar_dados_carga_card'));
        final faixaFinder = find.text('Faixa por cenário de perda');
        final fecharBtnFinder =
            find.byKey(const Key('radar_fechar_compra_button'));
        final salvarBtnFinder =
            find.byKey(const Key('radar_salvar_padrao_button'));

        expect(resultadoFinder, findsOneWidget);
        expect(find.text('Lucro líquido esperado'), findsOneWidget);
        expect(dadosCardFinder, findsOneWidget);
        expect(faixaFinder, findsOneWidget);
        expect(fecharBtnFinder, findsOneWidget);
        expect(salvarBtnFinder, findsOneWidget);

        final resultadoRect = tester.getRect(resultadoFinder);
        final dadosRect = tester.getRect(dadosCardFinder);
        final faixaRect = tester.getRect(faixaFinder);
        final fecharRect = tester.getRect(fecharBtnFinder);

        // Resultado no topo, acima de Dados da carga, e 100% acima da dobra.
        expect(resultadoRect.top, greaterThanOrEqualTo(0));
        expect(resultadoRect.bottom, lessThanOrEqualTo(844));
        expect(resultadoRect.bottom, lessThan(dadosRect.top));

        // Ordem vertical esperada: resultado -> dados -> faixa -> botões.
        expect(dadosRect.bottom, lessThan(faixaRect.top));
        expect(faixaRect.bottom, lessThan(fecharRect.top));

        // Campos principais logo abaixo do resultado, visíveis na primeira tela.
        for (final fieldKey in const [
          Key('radar_qtd_field'),
          Key('radar_perda_field'),
          Key('radar_preco_compra_field'),
          Key('radar_preco_venda_field'),
        ]) {
          final fieldRect = tester.getRect(find.byKey(fieldKey));
          expect(fieldRect.top, greaterThan(resultadoRect.bottom));
          expect(fieldRect.bottom, lessThanOrEqualTo(844));
        }

        expect(tester.takeException(), isNull);
      },
    );

    testWidgets(
      'exibe aviso compacto no topo quando há campos inválidos sem overflow',
      (WidgetTester tester) async {
        _configurarViewport390x844(tester);

        final local = await LocalStore.getInstance();
        final store = CargaStore(localStore: local);
        await store.init();

        await tester.pumpWidget(CargaApp(store: store));
        await tester.pumpAndSettle();

        await tester.tap(find.text('Radar').last);
        await tester.pumpAndSettle();

        await tester.enterText(find.byKey(const Key('radar_qtd_field')), '0');
        await tester.pumpAndSettle();

        final avisoFinder =
            find.byKey(const Key('radar_resultado_invalido_card'));
        final dadosCardFinder = find.byKey(const Key('radar_dados_carga_card'));

        expect(find.byKey(const Key('radar_resultado_card')), findsNothing);
        expect(avisoFinder, findsOneWidget);
        expect(dadosCardFinder, findsOneWidget);

        final avisoRect = tester.getRect(avisoFinder);
        final dadosRect = tester.getRect(dadosCardFinder);
        expect(avisoRect.bottom, lessThan(dadosRect.top));
        expect(avisoRect.bottom, lessThanOrEqualTo(844));
        expect(tester.takeException(), isNull);
      },
    );
  });
}
