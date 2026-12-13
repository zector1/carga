import 'package:carga_app/data/api_models.dart';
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

Map<String, dynamic> _metricasJson({
  int totalCompras = 400000,
  int totalVendas = 620000,
  int totalGastos = 70000,
  int lucro = 150000,
  int estoque = 40,
  int qtdComprada = 200,
  int qtdVendida = 150,
  int qtdPerdida = 10,
}) =>
    {
      'total_compras_centavos': totalCompras,
      'total_vendas_centavos': totalVendas,
      'total_gastos_centavos': totalGastos,
      'lucro_centavos': lucro,
      'estoque': estoque,
      'qtd_comprada': qtdComprada,
      'qtd_vendida': qtdVendida,
      'qtd_perdida': qtdPerdida,
      'total_recebido_vendas_centavos': totalVendas,
      'total_fiado_vendas_centavos': 0,
      'custo_medio_unit_centavos': 2000,
      'valor_estoque_custo_centavos': estoque * 2000,
      'preco_empate_restante_centavos': 0,
      'total_transferencias_saida_centavos': 0,
      'qtd_transferida': 0,
    };

void main() {
  setUp(() {
    SharedPreferences.setMockInitialValues({});
  });

  group('Unidade por produto e chips CEASA', () {
    testWidgets(
      'selecionar chip cx no Radar reflete na explicação de perda e no resumo de Fechar compra',
      (WidgetTester tester) async {
        _configurarViewport390x844(tester);

        final local = await LocalStore.getInstance();
        final store = CargaStore(localStore: local);
        await store.init();

        await tester.pumpWidget(CargaApp(store: store));
        await tester.pumpAndSettle();

        await tester.tap(find.text('Radar').last);
        await tester.pumpAndSettle();

        // Default inicial: 200 un. - 13 perdas = 187 vendáveis (6,5% padrão)
        expect(find.text('200 un. − 13 perdas = 187 vendáveis'), findsOneWidget);

        // Seleciona chip 'cx'
        final chipCx = find.descendant(
          of: find.byKey(const Key('radar_unidade_chips')),
          matching: find.text('cx'),
        );
        await tester.ensureVisible(chipCx);
        await tester.tap(chipCx);
        await tester.pumpAndSettle();

        expect(find.text('200 cx − 13 perdas = 187 vendáveis'), findsOneWidget);

        // Abre Fechar compra e confirma resumo usando '200 cx x R$ 30,00'
        final fecharBtn = find.byKey(const Key('radar_fechar_compra_button'));
        await tester.ensureVisible(fecharBtn);
        await tester.tap(fecharBtn);
        await tester.pumpAndSettle();

        expect(find.text('200 cx x R\$ 30,00'), findsOneWidget);
        expect(tester.takeException(), isNull);
      },
    );

    testWidgets(
      'autopreenche unidade ao abrir viagem para produto já cadastrado (Tomate -> cx)',
      (WidgetTester tester) async {
        _configurarViewport390x844(tester);

        final local = await LocalStore.getInstance();
        await local.saveProdutos([
          const Produto(
            id: 'prod-tomate',
            ownerId: '5511999990000',
            nome: 'Tomate',
            unidade: 'cx',
          ),
        ]);

        final store = CargaStore(localStore: local);
        await store.init();

        await tester.pumpWidget(CargaApp(store: store));
        await tester.pumpAndSettle();

        await tester.tap(find.byKey(const Key('painel_abrir_viagem_button')));
        await tester.pumpAndSettle();

        await tester.enterText(
          find.byKey(const Key('abrir_viagem_produto_field')),
          'Tomate',
        );
        await tester.pumpAndSettle();

        final unidadeField = tester.widget<TextField>(
          find.byKey(const Key('abrir_viagem_unidade_field')),
        );
        expect(unidadeField.controller?.text, 'cx');
        expect(tester.takeException(), isNull);
      },
    );

    testWidgets(
      'exibe cx em lançamento de perda com valor 0 no Painel e nas quantidades do Histórico',
      (WidgetTester tester) async {
        _configurarViewport390x844(tester);

        final local = await LocalStore.getInstance();
        final viagemCx = {
          'id': 'viagem-cx-1',
          'owner_id': '5511999990000',
          'data': '2026-12-06',
          'origem': 'CEASA Petrolina',
          'produto': 'Tomate',
          'unidade': 'cx',
          'status': 'aberta',
        };
        final metricas = _metricasJson();

        await local.saveViagemAtual(
          ViagemAtualPayload.fromJson({
            'viagem': viagemCx,
            'metricas': metricas,
            'lancamentos': [
              {
                'id': 'perda-1',
                'tipo': 'perda',
                'viagem_id': 'viagem-cx-1',
                'quantidade': 10,
                'motivo': 'avaria',
                'valor_centavos': 0,
                'status': 'confirmado',
                'created_at': '2026-12-06T12:00:00Z',
              },
            ],
            'fiado_total_em_aberto_centavos': 0,
          }),
        );

        await local.saveHistoricoViagens([
          ViagemHistoricoItem.fromJson({
            ...viagemCx,
            'resumo': {
              'total_compras_centavos': 400000,
              'total_vendas_centavos': 620000,
              'total_gastos_centavos': 70000,
              'lucro_centavos': 150000,
              'estoque': 40,
            },
            'metricas': metricas,
            'lancamentos': const [],
          }),
        ]);

        final store = CargaStore(localStore: local);
        await store.init();

        await tester.pumpWidget(CargaApp(store: store));
        await tester.pumpAndSettle();

        // Painel da viagem: perda com valor == 0 deve mostrar '10 cx', nunca '10 un.'
        await tester.scrollUntilVisible(
          find.text('avaria — 10 cx'),
          200,
          scrollable: find.byType(Scrollable).first,
        );
        expect(find.text('10 cx'), findsOneWidget);
        expect(find.text('10 un.'), findsNothing);

        // Histórico: card mostra '200 cx', '150 cx', '40 cx'
        await tester.tap(find.text('Histórico').last);
        await tester.pumpAndSettle();

        expect(find.text('200 cx'), findsOneWidget);
        expect(find.text('150 cx'), findsOneWidget);
        expect(find.text('40 cx'), findsOneWidget);

        // Modal de detalhe da viagem no Histórico também exibe unidade 'cx'
        await tester.tap(find.text('CEASA Petrolina'));
        await tester.pumpAndSettle();

        expect(find.text('200 cx'), findsWidgets);
        expect(find.text('150 cx'), findsWidgets);
        expect(find.text('10 cx'), findsOneWidget);
        expect(find.text('40 cx'), findsWidgets);
        expect(tester.takeException(), isNull);
      },
    );
  });
}
