import 'package:carga_app/data/local_store.dart';
import 'package:carga_app/domain/domain.dart';
import 'package:carga_app/main.dart';
import 'package:carga_app/state/carga_store.dart';
import 'package:carga_app/ui/widgets.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';

void _configurarViewport390x844(WidgetTester tester) {
  tester.view.physicalSize = const Size(390, 844);
  tester.view.devicePixelRatio = 1.0;
  addTearDown(tester.view.reset);
}

Finder _faixaCardFinder() => find.ancestor(
      of: find.text('Faixa por cenário de perda'),
      matching: find.byType(CargaCard),
    );

void main() {
  setUp(() {
    SharedPreferences.setMockInitialValues({});
  });

  group('Radar — rótulos da faixa por cenário de perda', () {
    testWidgets(
      'exibe cabeçalho Lucro estimado e rótulo Prejuízo nos 3 cenários negativos',
      (WidgetTester tester) async {
        _configurarViewport390x844(tester);

        final local = await LocalStore.getInstance();
        final store = CargaStore(localStore: local);
        await store.init();

        await tester.pumpWidget(CargaApp(store: store));
        await tester.pumpAndSettle();

        await tester.tap(find.text('Radar').last);
        await tester.pumpAndSettle();
        await tester.enterText(find.byKey(const Key('radar_qtd_field')), '100');
        await tester.pumpAndSettle();

        // Valores padrão offline: qtd=100, compra=30,00, venda=50,00, rota=2.000,00, perda=6,5%, faixa 3%..10%
        expect(find.text('Faixa por cenário de perda'), findsOneWidget);
        expect(find.text('Lucro estimado'), findsOneWidget);

        final faixaCard = _faixaCardFinder();
        expect(faixaCard, findsOneWidget);
        expect(
          find.descendant(of: faixaCard, matching: find.text('Prejuízo')),
          findsNWidgets(3),
        );
        expect(
          find.descendant(of: faixaCard, matching: find.text('-R\$ 500,00')),
          findsOneWidget,
        );
        expect(
          find.descendant(of: faixaCard, matching: find.text('-R\$ 300,00')),
          findsOneWidget,
        );
        expect(
          find.descendant(of: faixaCard, matching: find.text('-R\$ 150,00')),
          findsOneWidget,
        );
        expect(tester.takeException(), isNull);
      },
    );

    testWidgets(
      'exibe rótulo Lucro 3 vezes na faixa no cenário positivo de referência',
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

        await tester.enterText(find.byKey(const Key('radar_qtd_field')), '3000');
        await tester.enterText(
          find.byKey(const Key('radar_preco_compra_field')),
          '2,15',
        );
        await tester.enterText(
          find.byKey(const Key('radar_preco_venda_field')),
          '3,25',
        );
        await tester.enterText(
          find.byKey(const Key('radar_custo_rota_field')),
          '1.380,00',
        );
        await tester.enterText(find.byKey(const Key('radar_perda_field')), '4');
        await tester.pumpAndSettle();

        expect(find.text('Lucro estimado'), findsOneWidget);

        final faixaCard = _faixaCardFinder();
        expect(faixaCard, findsOneWidget);
        expect(
          find.descendant(of: faixaCard, matching: find.text('Lucro')),
          findsNWidgets(3),
        );
        expect(
          find.descendant(of: faixaCard, matching: find.text('R\$ 1.237,50')),
          findsOneWidget,
        );
        expect(
          find.descendant(of: faixaCard, matching: find.text('R\$ 1.530,00')),
          findsOneWidget,
        );
        expect(
          find.descendant(of: faixaCard, matching: find.text('R\$ 1.725,00')),
          findsOneWidget,
        );
        expect(tester.takeException(), isNull);
      },
    );

    testWidgets(
      'exibe rótulo Empate quando lucro líquido do cenário é zero',
      (WidgetTester tester) async {
        _configurarViewport390x844(tester);

        final local = await LocalStore.getInstance();
        await local.saveParametros(
          Parametros(
            ownerId: '',
            precoVendaEsperadoCentavos: 5000,
            custoRotaCentavos: 175000,
            perdaMinBps: 0,
            perdaMaxBps: 1000,
          ),
        );
        final store = CargaStore(localStore: local);
        await store.init();

        await tester.pumpWidget(CargaApp(store: store));
        await tester.pumpAndSettle();

        await tester.tap(find.text('Radar').last);
        await tester.pumpAndSettle();
        await tester.enterText(find.byKey(const Key('radar_qtd_field')), '100');
        await tester.pumpAndSettle();

        // qtd=100, compra=30,00, venda=50,00, rota=1.750,00, perda=5% (faixa 0%..10%)
        // Conservador (10%): -R$ 250,00 (Prejuízo)
        // Base (5%): R$ 0,00 (Empate)
        // Otimista (0%): R$ 250,00 (Lucro)
        final faixaCard = _faixaCardFinder();
        expect(faixaCard, findsOneWidget);
        expect(
          find.descendant(of: faixaCard, matching: find.text('Prejuízo')),
          findsOneWidget,
        );
        expect(
          find.descendant(of: faixaCard, matching: find.text('Empate')),
          findsOneWidget,
        );
        expect(
          find.descendant(of: faixaCard, matching: find.text('Lucro')),
          findsOneWidget,
        );
        expect(
          find.descendant(of: faixaCard, matching: find.text('-R\$ 250,00')),
          findsOneWidget,
        );
        expect(
          find.descendant(of: faixaCard, matching: find.text('R\$ 0,00')),
          findsOneWidget,
        );
        expect(
          find.descendant(of: faixaCard, matching: find.text('R\$ 250,00')),
          findsOneWidget,
        );
        expect(tester.takeException(), isNull);
      },
    );
  });
}
