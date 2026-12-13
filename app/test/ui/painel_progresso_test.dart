import 'package:carga_app/data/api_models.dart';
import 'package:carga_app/data/local_store.dart';
import 'package:carga_app/state/carga_store.dart';
import 'package:carga_app/ui/painel_viagem_screen.dart';
import 'package:carga_app/ui/theme.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';

Future<void> _pumpPainel(
  WidgetTester tester, {
  required int estoque,
  required int qtdComprada,
  required int qtdVendida,
  int qtdPerdida = 0,
}) async {
  tester.view.physicalSize = const Size(390, 844);
  tester.view.devicePixelRatio = 1.0;
  addTearDown(tester.view.reset);

  final local = await LocalStore.getInstance();
  await local.saveViagemAtual(
    ViagemAtualPayload.fromJson({
      'viagem': {
        'id': 'viagem-1',
        'owner_id': '5511999990000',
        'data': '2026-12-06',
        'origem': 'Ceasa SP',
        'produto': 'Abacaxi Pérola',
        'unidade': 'un',
        'status': 'aberta',
      },
      'metricas': {
        'total_compras_centavos': qtdComprada * 215,
        'total_vendas_centavos': qtdVendida * 325,
        'total_gastos_centavos': 0,
        'lucro_centavos': qtdVendida * 325 - qtdComprada * 215,
        'estoque': estoque,
        'qtd_comprada': qtdComprada,
        'qtd_vendida': qtdVendida,
        'qtd_perdida': qtdPerdida,
        'total_recebido_vendas_centavos': qtdVendida * 325,
        'total_fiado_vendas_centavos': 0,
        'custo_medio_unit_centavos': 215,
        'valor_estoque_custo_centavos': estoque * 215,
        'preco_empate_restante_centavos': 0,
        'total_transferencias_saida_centavos': 0,
        'qtd_transferida': 0,
      },
      'lancamentos': const [],
      'fiado_total_em_aberto_centavos': 0,
    }),
  );

  final store = CargaStore(localStore: local);
  await store.init();

  await tester.pumpWidget(
    MaterialApp(
      theme: buildCargaTheme(),
      home: Scaffold(
        body: PainelViagemScreen(
          store: store,
          onGoToRadar: () {},
          onGoToFiado: () {},
          onOpenConfig: () {},
        ),
      ),
    ),
  );
  await tester.pumpAndSettle();
}

void main() {
  setUp(() {
    SharedPreferences.setMockInitialValues({});
  });

  group('PainelViagemScreen barra de progresso de vendas', () {
    testWidgets('8010 comprados e 20 vendidos exibe 0,25% vendido e barra proporcional',
        (WidgetTester tester) async {
      await _pumpPainel(
        tester,
        estoque: 7990,
        qtdComprada: 8010,
        qtdVendida: 20,
      );

      final bar = tester.widget<LinearProgressIndicator>(
        find.byKey(const Key('painel_progresso_vendido_bar')),
      );
      expect(bar.value, isNotNull);
      expect(bar.value!, lessThan(0.01));
      expect(bar.value!, closeTo(20 / 8010, 1e-6));

      expect(
        find.byKey(const Key('painel_progresso_vendido_label')),
        findsOneWidget,
      );
      expect(find.text('0,25% vendido'), findsOneWidget);
      expect(tester.takeException(), isNull);
    });

    testWidgets('3000 comprados e 2800 vendidos com perda 80 exibe 93,33% vendido',
        (WidgetTester tester) async {
      await _pumpPainel(
        tester,
        estoque: 120,
        qtdComprada: 3000,
        qtdVendida: 2800,
        qtdPerdida: 80,
      );

      final bar = tester.widget<LinearProgressIndicator>(
        find.byKey(const Key('painel_progresso_vendido_bar')),
      );
      expect(bar.value, isNotNull);
      expect(bar.value!, closeTo(2800 / 3000, 1e-6));

      expect(
        find.byKey(const Key('painel_progresso_vendido_label')),
        findsOneWidget,
      );
      expect(find.text('93,33% vendido'), findsOneWidget);
      expect(find.text('Compra 3000 / Venda 2800 / Perda 80'), findsOneWidget);
      expect(tester.takeException(), isNull);
    });

    testWidgets('0 vendidos e 100 comprados exibe value 0.0 e 0% vendido',
        (WidgetTester tester) async {
      await _pumpPainel(
        tester,
        estoque: 100,
        qtdComprada: 100,
        qtdVendida: 0,
      );

      final bar = tester.widget<LinearProgressIndicator>(
        find.byKey(const Key('painel_progresso_vendido_bar')),
      );
      expect(bar.value, equals(0.0));

      expect(
        find.byKey(const Key('painel_progresso_vendido_label')),
        findsOneWidget,
      );
      expect(find.text('0% vendido'), findsOneWidget);
      expect(tester.takeException(), isNull);
    });
  });
}
