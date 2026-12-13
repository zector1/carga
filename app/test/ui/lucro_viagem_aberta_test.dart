import 'package:carga_app/data/api_models.dart';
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

Map<String, dynamic> _viagemJson({
  required String id,
  required String status,
  String origem = 'Ceasa SP',
}) =>
    {
      'id': id,
      'owner_id': '5511999990000',
      'data': '2026-12-06',
      'origem': origem,
      'produto': 'Abacaxi Pérola',
      'unidade': 'un',
      'status': status,
    };

Map<String, dynamic> _metricasJson({
  required int totalCompras,
  required int totalVendas,
  int totalGastos = 0,
  required int lucro,
  int estoque = 100,
  int qtdComprada = 100,
  int qtdVendida = 0,
}) =>
    {
      'total_compras_centavos': totalCompras,
      'total_vendas_centavos': totalVendas,
      'total_gastos_centavos': totalGastos,
      'lucro_centavos': lucro,
      'estoque': estoque,
      'qtd_comprada': qtdComprada,
      'qtd_vendida': qtdVendida,
      'qtd_perdida': 0,
      'total_recebido_vendas_centavos': totalVendas,
      'total_fiado_vendas_centavos': 0,
      'custo_medio_unit_centavos': totalCompras ~/ qtdComprada,
      'valor_estoque_custo_centavos': estoque * (totalCompras ~/ qtdComprada),
      'preco_empate_restante_centavos': 0,
      'total_transferencias_saida_centavos': 0,
      'qtd_transferida': 0,
    };

void main() {
  setUp(() {
    SharedPreferences.setMockInitialValues({});
  });

  group('Tratamento não alarmista de resultado financeiro e Radar saudável', () {
    testWidgets(
      'viagem aberta sem vendas exibe Investido R\$ 16.020,00 em Mais detalhes e no Histórico',
      (WidgetTester tester) async {
        _configurarViewport390x844(tester);

        final viagem = _viagemJson(
          id: 'v-sem-vendas',
          status: viagemAberta,
          origem: 'Ceasa SP',
        );
        final metricas = _metricasJson(
          totalCompras: 1602000,
          totalVendas: 0,
          lucro: -1602000,
        );

        final local = await LocalStore.getInstance();
        await local.saveViagemAtual(
          ViagemAtualPayload.fromJson({
            'viagem': viagem,
            'metricas': metricas,
            'lancamentos': const [],
            'fiado_total_em_aberto_centavos': 0,
          }),
        );
        await local.saveHistoricoViagens([
          ViagemHistoricoItem.fromJson({
            ...viagem,
            'resumo': {
              'total_compras_centavos': 1602000,
              'total_vendas_centavos': 0,
              'total_gastos_centavos': 0,
              'lucro_centavos': -1602000,
              'estoque': 100,
            },
            'metricas': metricas,
            'lancamentos': const [],
          }),
        ]);

        final store = CargaStore(localStore: local);
        await store.init();

        await tester.pumpWidget(CargaApp(store: store));
        await tester.pumpAndSettle();

        await tester.tap(find.byKey(const Key('painel_mais_detalhes_button')));
        await tester.pumpAndSettle();

        expect(find.text('Investido'), findsOneWidget);
        expect(find.text('R\$ 16.020,00'), findsWidgets);
        expect(find.text('Nenhuma venda registrada ainda'), findsOneWidget);
        expect(find.textContaining('-R\$ 16.020,00'), findsNothing);
        expect(find.text('Prejuízo'), findsNothing);

        await tester.tap(find.text('Fechar'));
        await tester.pumpAndSettle();

        await tester.tap(find.text('Histórico').last);
        await tester.pumpAndSettle();

        expect(find.text('Investido'), findsOneWidget);
        expect(find.text('R\$ 16.020,00'), findsOneWidget);
        expect(find.textContaining('-R\$ 16.020,00'), findsNothing);
        expect(find.text('Lucro líquido'), findsNothing);

        await tester.tap(find.text('Ceasa SP'));
        await tester.pumpAndSettle();

        expect(find.text('Resumo financeiro'), findsOneWidget);
        expect(find.text('Investido'), findsWidgets);
        expect(find.textContaining('-R\$ 16.020,00'), findsNothing);
        expect(tester.takeException(), isNull);
      },
    );

    testWidgets(
      'viagem aberta com vendas parciais exibe Saldo investido R\$ 15.950,00 neutro',
      (WidgetTester tester) async {
        _configurarViewport390x844(tester);

        final viagem = _viagemJson(
          id: 'v-parcial',
          status: viagemAberta,
          origem: 'Ceasa Campinas',
        );
        final metricas = _metricasJson(
          totalCompras: 1602000,
          totalVendas: 7000,
          lucro: -1595000,
          qtdVendida: 1,
          estoque: 99,
        );

        final local = await LocalStore.getInstance();
        await local.saveViagemAtual(
          ViagemAtualPayload.fromJson({
            'viagem': viagem,
            'metricas': metricas,
            'lancamentos': const [],
            'fiado_total_em_aberto_centavos': 0,
          }),
        );
        await local.saveHistoricoViagens([
          ViagemHistoricoItem.fromJson({
            ...viagem,
            'resumo': {
              'total_compras_centavos': 1602000,
              'total_vendas_centavos': 7000,
              'total_gastos_centavos': 0,
              'lucro_centavos': -1595000,
              'estoque': 99,
            },
            'metricas': metricas,
            'lancamentos': const [],
          }),
        ]);

        final store = CargaStore(localStore: local);
        await store.init();

        await tester.pumpWidget(CargaApp(store: store));
        await tester.pumpAndSettle();

        await tester.tap(find.byKey(const Key('painel_mais_detalhes_button')));
        await tester.pumpAndSettle();

        expect(find.text('Saldo investido'), findsOneWidget);
        expect(find.text('R\$ 15.950,00'), findsOneWidget);
        expect(
          find.text('Investido R\$ 16.020,00 · Vendas R\$ 70,00'),
          findsOneWidget,
        );
        expect(find.textContaining('-R\$ 15.950,00'), findsNothing);
        expect(find.text('Prejuízo'), findsNothing);

        await tester.tap(find.text('Fechar'));
        await tester.pumpAndSettle();

        await tester.tap(find.text('Histórico').last);
        await tester.pumpAndSettle();

        expect(find.text('Saldo investido'), findsOneWidget);
        expect(find.text('R\$ 15.950,00'), findsOneWidget);
        expect(find.textContaining('-R\$ 15.950,00'), findsNothing);
        expect(find.text('Lucro líquido'), findsNothing);

        await tester.tap(find.text('Ceasa Campinas'));
        await tester.pumpAndSettle();

        expect(find.text('Saldo investido'), findsWidgets);
        expect(find.textContaining('-R\$ 15.950,00'), findsNothing);
        expect(tester.takeException(), isNull);
      },
    );

    testWidgets(
      'viagem encerrada com prejuízo exibe Prejuízo R\$ 500,00',
      (WidgetTester tester) async {
        _configurarViewport390x844(tester);

        final viagem = _viagemJson(
          id: 'v-encerrada-prej',
          status: viagemEncerrada,
          origem: 'Petrolina PE',
        );
        final metricas = _metricasJson(
          totalCompras: 400000,
          totalVendas: 350000,
          lucro: -50000,
          estoque: 0,
          qtdVendida: 100,
        );

        final local = await LocalStore.getInstance();
        await local.saveHistoricoViagens([
          ViagemHistoricoItem.fromJson({
            ...viagem,
            'resumo': {
              'total_compras_centavos': 400000,
              'total_vendas_centavos': 350000,
              'total_gastos_centavos': 0,
              'lucro_centavos': -50000,
              'estoque': 0,
            },
            'metricas': metricas,
            'lancamentos': const [],
          }),
        ]);

        final store = CargaStore(localStore: local);
        await store.init();

        await tester.pumpWidget(CargaApp(store: store));
        await tester.pumpAndSettle();

        await tester.tap(find.text('Histórico').last);
        await tester.pumpAndSettle();

        expect(find.text('Prejuízo'), findsOneWidget);
        expect(find.text('R\$ 500,00'), findsOneWidget);

        await tester.tap(find.text('Petrolina PE'));
        await tester.pumpAndSettle();

        expect(find.text('Resumo financeiro'), findsOneWidget);
        expect(find.text('Prejuízo'), findsWidgets);
        expect(find.text('R\$ 500,00'), findsWidgets);
        expect(tester.takeException(), isNull);
      },
    );

    testWidgets(
      'Radar abre por padrão com Vale a compra e mostra Empate quando lucro == 0',
      (WidgetTester tester) async {
        _configurarViewport390x844(tester);

        final local = await LocalStore.getInstance();
        final store = CargaStore(localStore: local);
        await store.init();

        await tester.pumpWidget(CargaApp(store: store));
        await tester.pumpAndSettle();

        await tester.tap(find.text('Radar').last);
        await tester.pumpAndSettle();

        expect(find.text('VALE A COMPRA'), findsOneWidget);
        expect(find.text('PREJUÍZO'), findsNothing);

        // qtd=100, compra=30,00, venda=50,00, rota=1.750,00, perda=5% -> 95 * 50 - 3000 - 1750 = 0
        await tester.enterText(find.byKey(const Key('radar_qtd_field')), '100');
        await tester.enterText(
          find.byKey(const Key('radar_preco_compra_field')),
          '30,00',
        );
        await tester.enterText(
          find.byKey(const Key('radar_preco_venda_field')),
          '50,00',
        );
        await tester.enterText(
          find.byKey(const Key('radar_custo_rota_field')),
          '1.750,00',
        );
        await tester.enterText(find.byKey(const Key('radar_perda_field')), '5');
        await tester.pumpAndSettle();

        final resultadoCard = find.byKey(const Key('radar_resultado_card'));
        expect(resultadoCard, findsOneWidget);
        expect(
          find.descendant(
            of: resultadoCard,
            matching: find.byType(CargaStamp),
          ),
          findsOneWidget,
        );
        expect(
          find.descendant(
            of: resultadoCard,
            matching: find.text('EMPATE'),
          ),
          findsOneWidget,
        );
        expect(find.byKey(const Key('radar_lucro_empate')), findsOneWidget);
        expect(
          find.descendant(
            of: resultadoCard,
            matching: find.text('PREJUÍZO'),
          ),
          findsNothing,
        );
        expect(tester.takeException(), isNull);
      },
    );
  });
}
