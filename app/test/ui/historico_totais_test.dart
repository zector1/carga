import 'package:carga_app/data/api_models.dart';
import 'package:carga_app/data/local_store.dart';
import 'package:carga_app/state/carga_store.dart';
import 'package:carga_app/ui/historico_screen.dart';
import 'package:carga_app/ui/theme.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';

ViagemHistoricoItem _criarViagemHistorico({
  required String id,
  required String status,
  required int totalComprasCentavos,
  required int totalVendasCentavos,
  int totalGastosCentavos = 0,
  required int lucroCentavos,
}) {
  return ViagemHistoricoItem.fromJson({
    'id': id,
    'owner_id': '5511999990000',
    'data': '2026-12-06',
    'origem': 'Petrolina PE',
    'produto': 'Manga Tommy',
    'unidade': 'cx',
    'status': status,
    'resumo': {
      'total_compras_centavos': totalComprasCentavos,
      'total_vendas_centavos': totalVendasCentavos,
      'total_gastos_centavos': totalGastosCentavos,
      'lucro_centavos': lucroCentavos,
      'estoque': status == 'aberta' ? 100 : 0,
    },
    'metricas': {
      'total_compras_centavos': totalComprasCentavos,
      'total_vendas_centavos': totalVendasCentavos,
      'total_gastos_centavos': totalGastosCentavos,
      'lucro_centavos': lucroCentavos,
      'estoque': status == 'aberta' ? 100 : 0,
      'qtd_comprada': 100,
      'qtd_vendida': status == 'aberta' ? 1 : 100,
      'qtd_perdida': 0,
      'total_recebido_vendas_centavos': totalVendasCentavos,
      'total_fiado_vendas_centavos': 0,
      'custo_medio_unit_centavos': totalComprasCentavos ~/ 100,
      'valor_estoque_custo_centavos': status == 'aberta' ? totalComprasCentavos : 0,
      'preco_empate_restante_centavos': 0,
      'total_transferencias_saida_centavos': 0,
      'qtd_transferida': 0,
    },
    'lancamentos': const [],
  });
}

Future<void> _pumpHistorico(
  WidgetTester tester,
  List<ViagemHistoricoItem> viagens,
) async {
  tester.view.physicalSize = const Size(390, 844);
  tester.view.devicePixelRatio = 1.0;
  addTearDown(tester.view.reset);

  final local = await LocalStore.getInstance();
  await local.saveHistoricoViagens(viagens);
  final store = CargaStore(localStore: local);
  await store.init();

  await tester.pumpWidget(
    MaterialApp(
      theme: buildCargaTheme(),
      home: Scaffold(
        body: HistoricoScreen(store: store),
      ),
    ),
  );
  await tester.pumpAndSettle();
}

void main() {
  setUp(() {
    SharedPreferences.setMockInitialValues({});
  });

  group('HistoricoScreen linha de totais', () {
    testWidgets(
      '1 viagem aberta com compras R\$ 16.020,00 e vendas R\$ 70,00 exibe Investido e Vendas sem saldo negativo no strip',
      (WidgetTester tester) async {
        await _pumpHistorico(tester, [
          _criarViagemHistorico(
            id: 'v-aberta',
            status: 'aberta',
            totalComprasCentavos: 1602000,
            totalVendasCentavos: 7000,
            lucroCentavos: -1595000,
          ),
        ]);

        final strip = find.byKey(const Key('historico_totais_bar'));
        expect(strip, findsOneWidget);
        expect(
          find.descendant(
            of: strip,
            matching: find.text('1 viagem · Investido R\$ 16.020,00'),
          ),
          findsOneWidget,
        );
        expect(
          find.descendant(
            of: strip,
            matching: find.text('Vendas R\$ 70,00'),
          ),
          findsOneWidget,
        );
        expect(
          find.descendant(
            of: strip,
            matching: find.textContaining('-R\$ 15.950,00'),
          ),
          findsNothing,
        );
      },
    );

    testWidgets(
      '1 viagem encerrada com lucro positivo exibe Lucro no strip',
      (WidgetTester tester) async {
        await _pumpHistorico(tester, [
          _criarViagemHistorico(
            id: 'v-lucro',
            status: 'encerrada',
            totalComprasCentavos: 400000,
            totalVendasCentavos: 620000,
            totalGastosCentavos: 70000,
            lucroCentavos: 150000,
          ),
        ]);

        final strip = find.byKey(const Key('historico_totais_bar'));
        expect(strip, findsOneWidget);
        expect(
          find.descendant(
            of: strip,
            matching: find.text('1 viagem · Lucro R\$ 1.500,00'),
          ),
          findsOneWidget,
        );
      },
    );

    testWidgets(
      '1 viagem encerrada com prejuízo exibe Prejuízo no strip',
      (WidgetTester tester) async {
        await _pumpHistorico(tester, [
          _criarViagemHistorico(
            id: 'v-prejuizo',
            status: 'encerrada',
            totalComprasCentavos: 400000,
            totalVendasCentavos: 350000,
            lucroCentavos: -50000,
          ),
        ]);

        final strip = find.byKey(const Key('historico_totais_bar'));
        expect(strip, findsOneWidget);
        expect(
          find.descendant(
            of: strip,
            matching: find.text('1 viagem · Prejuízo R\$ 500,00'),
          ),
          findsOneWidget,
        );
      },
    );
  });
}
