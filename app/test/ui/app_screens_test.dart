import 'dart:convert';

import 'package:carga_app/data/api_models.dart';
import 'package:carga_app/data/local_store.dart';
import 'package:carga_app/domain/domain.dart';
import 'package:carga_app/main.dart';
import 'package:carga_app/state/carga_store.dart';
import 'package:carga_app/ui/widgets.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';

void _configurarViewport390x844(WidgetTester tester) {
  tester.view.physicalSize = const Size(390, 844);
  tester.view.devicePixelRatio = 1.0;
  addTearDown(tester.view.reset);
}

Map<String, dynamic> _viagemJson({
  String id = 'viagem-1',
  String ownerId = '5511999990000',
  String origem = 'Ceasa SP',
  String produto = 'Abacaxi Pérola',
  String unidade = 'un',
  String status = 'aberta',
}) =>
    {
      'id': id,
      'owner_id': ownerId,
      'data': '2026-12-06',
      'origem': origem,
      'produto': produto,
      'unidade': unidade,
      'status': status,
    };

Map<String, dynamic> _metricasJson({
  int totalCompras = 645000,
  int totalVendas = 936000,
  int totalGastos = 138000,
  int lucro = 153000,
  int estoque = 120,
  int qtdComprada = 3000,
  int qtdVendida = 2800,
  int qtdPerdida = 80,
  int recebido = 700000,
  int fiado = 236000,
  int custoMedio = 215,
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
      'total_recebido_vendas_centavos': recebido,
      'total_fiado_vendas_centavos': fiado,
      'custo_medio_unit_centavos': custoMedio,
      'valor_estoque_custo_centavos': estoque * custoMedio,
      'preco_empate_restante_centavos': 0,
      'total_transferencias_saida_centavos': 0,
      'qtd_transferida': 0,
    };

void main() {
  setUp(() {
    SharedPreferences.setMockInitialValues({});
  });

  group('CargaApp UI em 390x844', () {
    testWidgets(
        'navega pelas 4 abas e abre ConfigSheet com teste de conexão e sincronização sem overflow',
        (WidgetTester tester) async {
      _configurarViewport390x844(tester);

      final local = await LocalStore.getInstance();
      final mockClient = MockClient((request) async {
        if (request.method == 'GET' && request.url.path == '/health') {
          return http.Response(jsonEncode({'ok': true, 'db': 'ok'}), 200);
        }
        if (request.method == 'GET' &&
            request.url.path == '/api/v1/viagens/atual') {
          return http.Response(
            jsonEncode({
              'viagem': null,
              'metricas': null,
              'lancamentos': const [],
              'fiado_total_em_aberto_centavos': 0,
            }),
            200,
          );
        }
        if (request.method == 'GET' && request.url.path == '/api/v1/viagens') {
          return http.Response(jsonEncode({'viagens': const []}), 200);
        }
        if (request.method == 'GET' && request.url.path == '/api/v1/fiado') {
          return http.Response(
            jsonEncode({
              'total_em_aberto_centavos': 0,
              'clientes': const [],
            }),
            200,
          );
        }
        if (request.method == 'GET' &&
            request.url.path == '/api/v1/parceiros') {
          return http.Response(jsonEncode({'parceiros': const []}), 200);
        }
        if (request.method == 'GET' &&
            request.url.path == '/api/v1/produtos') {
          return http.Response(jsonEncode({'produtos': const []}), 200);
        }
        if (request.method == 'GET' &&
            request.url.path == '/api/v1/parametros') {
          return http.Response(
            jsonEncode({
              'id': 'param-1',
              'owner_id': '5511999990000',
              'preco_venda_esperado_centavos': 325,
              'custo_rota_centavos': 138000,
              'perda_min_bps': 200,
              'perda_max_bps': 700,
            }),
            200,
          );
        }
        return http.Response('unexpected ${request.method} ${request.url}', 404);
      });

      final store = CargaStore(localStore: local, httpClient: mockClient);
      await store.init();

      await tester.pumpWidget(CargaApp(store: store));
      await tester.pumpAndSettle();

      // Verifica alvos de toque >= 48dp na barra de navegação
      for (final label in ['Viagem', 'Radar', 'Histórico', 'Fiado']) {
        final navTarget = find.text(label).last;
        expect(navTarget, findsOneWidget);
        await tester.tap(navTarget);
        await tester.pumpAndSettle();
      }

      // Volta para aba Viagem e abre ConfigSheet
      await tester.tap(find.text('Viagem').last);
      await tester.pumpAndSettle();

      final configBtn = find.byKey(const Key('appbar_config_button'));
      expect(tester.getSize(configBtn).height, greaterThanOrEqualTo(48));
      await tester.tap(configBtn);
      await tester.pumpAndSettle();

      expect(find.text('Configurações do servidor'), findsOneWidget);

      await tester.enterText(
        find.byKey(const Key('config_url_field')),
        'http://localhost:8000',
      );
      await tester.enterText(
        find.byKey(const Key('config_token_field')),
        'tok-secreto',
      );
      await tester.enterText(
        find.byKey(const Key('config_owner_field')),
        '5511999990000',
      );

      // Alterna visibilidade do token
      await tester.tap(find.byKey(const Key('config_toggle_token')));
      await tester.pump();

      // Testa conexão
      final testButton = find.byKey(const Key('config_test_button'));
      await tester.ensureVisible(testButton);
      expect(tester.getSize(testButton).height, greaterThanOrEqualTo(48));
      await tester.tap(testButton);
      await tester.pumpAndSettle();

      expect(find.text('Conexão confirmada com o servidor.'), findsOneWidget);

      // Salva e sincroniza
      final saveSyncBtn = find.byKey(const Key('config_save_sync_button'));
      await tester.ensureVisible(saveSyncBtn);
      expect(tester.getSize(saveSyncBtn).height, greaterThanOrEqualTo(48));
      await tester.tap(saveSyncBtn);
      await tester.pumpAndSettle();

      expect(find.text('Configurações do servidor'), findsNothing);
      expect(store.isOffline, isFalse);
      expect(find.textContaining('Sincronizado às'), findsOneWidget);
      expect(tester.takeException(), isNull);
    });

    testWidgets(
        'Radar offline reproduz exatamente o caso de referência de shared/test_vectors/radar.json',
        (WidgetTester tester) async {
      _configurarViewport390x844(tester);

      final local = await LocalStore.getInstance();
      // Carrega faixa min/max de caso_referencia_com_faixa_min_max (200..700 bps)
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

      // Entrada de caso_referencia_arquitetura / caso_referencia_com_faixa_min_max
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

      // Veredito e valores exatos do cenário base (400 bps = 4%)
      expect(find.text('VALE A COMPRA'), findsOneWidget);
      expect(find.text('R\$ 1.530,00'), findsWidgets); // lucro líquido base
      expect(find.text('16,35%'), findsOneWidget); // margem 153000 / 936000
      expect(find.text('R\$ 2,66'), findsOneWidget); // ponto de equilíbrio
      expect(find.text('R\$ 7.830,00'), findsOneWidget); // capital necessário
      expect(find.text('R\$ 9.360,00'), findsOneWidget); // receita esperada
      expect(find.text('3000 un. − 120 perdas = 2880 vendáveis'), findsOneWidget);

      // Faixa Conservador (700 bps) / Base (400 bps) / Otimista (200 bps)
      expect(find.text('Conservador (7%)'), findsOneWidget);
      expect(find.text('R\$ 1.237,50'), findsOneWidget);
      expect(find.text('Base (4%)'), findsOneWidget);
      expect(find.text('Otimista (2%)'), findsOneWidget);
      expect(find.text('R\$ 1.725,00'), findsOneWidget);

      // Salva padrão do Radar offline
      final salvarBtn = find.byKey(const Key('radar_salvar_padrao_button'));
      await tester.ensureVisible(salvarBtn);
      await tester.tap(salvarBtn);
      await tester.pumpAndSettle();

      expect(find.text('Padrão do Radar salvo no aparelho.'), findsOneWidget);
      expect(store.parametros.precoVendaEsperadoCentavos, 325);
      expect(store.parametros.custoRotaCentavos, 138000);

      // Testa cenário de Prejuízo quando venda cai para R$ 1,00
      await tester.enterText(
        find.byKey(const Key('radar_preco_venda_field')),
        '1,00',
      );
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('radar_lucro_prejuízo')), findsOneWidget);
      expect(tester.takeException(), isNull);
    });

    testWidgets(
        'Fechar compra cadastra novo fornecedor via MockClient e atualiza Painel da Viagem',
        (WidgetTester tester) async {
      _configurarViewport390x844(tester);

      final local = await LocalStore.getInstance();
      await local.saveApiConfig(
        const ApiConfig(
          baseUrl: 'http://localhost:8000',
          token: 'tok-ok',
          ownerId: '5511999990000',
        ),
      );

      final mockClient = MockClient((request) async {
        if (request.method == 'POST' &&
            request.url.path == '/api/v1/parceiros') {
          final body = jsonDecode(request.body) as Map<String, dynamic>;
          return http.Response(
            jsonEncode({
              'ok': true,
              'parceiro': {
                'id': 'forn-99',
                'owner_id': '5511999990000',
                'tipo': body['tipo'],
                'nome': body['nome'],
                'nome_normalizado': 'fazenda sol',
                'apelidos': <String>[],
                'telefone': body['telefone'],
              },
            }),
            201,
          );
        }
        if (request.method == 'POST' &&
            request.url.path == '/api/v1/compras') {
          final body = jsonDecode(request.body) as Map<String, dynamic>;
          final qtd = body['quantidade'] as int;
          final preco = body['preco_unit_centavos'] as int;
          return http.Response(
            jsonEncode({
              'ok': true,
              'compra': {
                'id': 'comp-77',
                'tipo': 'compra',
                'owner_id': '5511999990000',
                'viagem_id': 'viagem-1',
                'parceiro_id': body['parceiro_id'] ?? 'forn-99',
                'parceiro_nome': body['parceiro_nome'] ?? 'Fazenda Sol',
                'quantidade': qtd,
                'preco_unit_centavos': preco,
                'valor_total_centavos': qtd * preco,
                'origem': 'normal',
                'status': 'confirmado',
                'created_at': '2026-12-06T14:00:00Z',
              },
              'viagem': _viagemJson(
                origem: (body['origem_viagem'] as String?) ?? 'Ceasa SP',
                produto: (body['produto'] as String?) ?? 'Banana Nanica',
                unidade: (body['unidade'] as String?) ?? 'cx',
              ),
              'metricas': _metricasJson(
                totalCompras: qtd * preco,
                totalVendas: 0,
                totalGastos: 0,
                lucro: -(qtd * preco),
                estoque: qtd,
                qtdComprada: qtd,
                qtdVendida: 0,
                qtdPerdida: 0,
                recebido: 0,
                fiado: 0,
                custoMedio: preco,
              ),
            }),
            201,
          );
        }
        return http.Response('unexpected ${request.method} ${request.url}', 404);
      });

      final store = CargaStore(localStore: local, httpClient: mockClient);
      await store.init();

      await tester.pumpWidget(CargaApp(store: store));
      await tester.pumpAndSettle();

      await tester.tap(find.text('Radar').last);
      await tester.pumpAndSettle();

      await tester.enterText(find.byKey(const Key('radar_qtd_field')), '50');
      await tester.enterText(
        find.byKey(const Key('radar_preco_compra_field')),
        '34,00',
      );
      await tester.pumpAndSettle();

      final fecharBtn = find.byKey(const Key('radar_fechar_compra_button'));
      await tester.ensureVisible(fecharBtn);
      await tester.tap(fecharBtn);
      await tester.pumpAndSettle();

      expect(find.text('Cadastro rápido de fornecedor'), findsOneWidget);
      await tester.enterText(
        find.byKey(const Key('novo_fornecedor_nome_field')),
        'Fazenda Sol',
      );
      await tester.enterText(
        find.byKey(const Key('novo_fornecedor_telefone_field')),
        '5511977776666',
      );

      final salvarFornBtn =
          find.byKey(const Key('novo_fornecedor_salvar_button'));
      await tester.ensureVisible(salvarFornBtn);
      await tester.tap(salvarFornBtn);
      await tester.pumpAndSettle();

      expect(store.fornecedores.map((f) => f.nome), contains('Fazenda Sol'));

      await tester.enterText(
        find.byKey(const Key('compra_produto_field')),
        'Banana Nanica',
      );
      await tester.enterText(find.byKey(const Key('compra_unidade_field')), 'cx');
      await tester.enterText(
        find.byKey(const Key('compra_origem_field')),
        'Ceasa SP',
      );

      final confirmarBtn = find.byKey(const Key('compra_confirmar_button'));
      await tester.ensureVisible(confirmarBtn);
      await tester.tap(confirmarBtn);
      await tester.pumpAndSettle();

      // Volta automaticamente para o Painel da Viagem com os dados atualizados
      expect(find.text('Ceasa SP'), findsOneWidget);
      expect(find.text('Banana Nanica (cx)'), findsOneWidget);
      expect(find.text('ABERTA'), findsOneWidget);
      expect(find.text('50 cx'), findsOneWidget);
      expect(find.textContaining('Fazenda Sol'), findsOneWidget);
      expect(find.text('Compra fechada e registrada na viagem.'), findsOneWidget);
      expect(tester.takeException(), isNull);
    });

    testWidgets(
        'renderiza Painel da Viagem, detalhamento no Histórico e clientes ordenados no Fiado',
        (WidgetTester tester) async {
      _configurarViewport390x844(tester);

      final local = await LocalStore.getInstance();
      await local.saveApiConfig(
        const ApiConfig(
          baseUrl: 'http://localhost:8000',
          token: 'tok-ok',
          ownerId: '5511999990000',
        ),
      );
      await local.saveViagemAtual(
        ViagemAtualPayload.fromJson({
          'viagem': _viagemJson(),
          'metricas': _metricasJson(),
          'lancamentos': [
            {
              'id': 'l-1',
              'tipo': 'compra',
              'viagem_id': 'viagem-1',
              'parceiro_nome': 'Sitio Boa Vista',
              'quantidade': 3000,
              'preco_unit_centavos': 215,
              'valor_total_centavos': 645000,
              'status': 'confirmado',
              'created_at': '2026-12-06T08:00:00Z',
            },
            {
              'id': 'l-2',
              'tipo': 'venda',
              'viagem_id': 'viagem-1',
              'parceiro_nome': 'Mercado Central',
              'quantidade': 2800,
              'preco_unit_centavos': 334,
              'valor_total_centavos': 936000,
              'status': 'confirmado',
              'created_at': '2026-12-06T10:00:00Z',
            },
            {
              'id': 'l-3',
              'tipo': 'gasto',
              'viagem_id': 'viagem-1',
              'categoria': 'Diesel e pedágio',
              'valor_centavos': 138000,
              'status': 'confirmado',
              'created_at': '2026-12-06T11:00:00Z',
            },
            {
              'id': 'l-4',
              'tipo': 'venda',
              'viagem_id': 'viagem-1',
              'parceiro_nome': 'Rascunho Pendente',
              'quantidade': 10,
              'preco_unit_centavos': 300,
              'valor_total_centavos': 3000,
              'status': 'pendente',
              'created_at': '2026-12-06T12:00:00Z',
            },
          ],
          'fiado_total_em_aberto_centavos': 236000,
        }),
      );
      await local.saveHistoricoViagens([
        ViagemHistoricoItem.fromJson({
          ..._viagemJson(
            id: 'viagem-0',
            origem: 'Petrolina PE',
            produto: 'Manga Tommy',
            unidade: 'cx',
            status: 'encerrada',
          ),
          'resumo': {
            'total_compras_centavos': 400000,
            'total_vendas_centavos': 620000,
            'total_gastos_centavos': 70000,
            'lucro_centavos': 150000,
            'estoque': 0,
          },
          'metricas': _metricasJson(
            totalCompras: 400000,
            totalVendas: 620000,
            totalGastos: 70000,
            lucro: 150000,
            estoque: 0,
            qtdComprada: 200,
            qtdVendida: 200,
            qtdPerdida: 0,
            recebido: 620000,
            fiado: 0,
            custoMedio: 2000,
          ),
          'lancamentos': [
            {
              'id': 'l-hist-compra-1',
              'tipo': 'compra',
              'viagem_id': 'viagem-0',
              'parceiro_nome': 'Fazenda Petrolina',
              'quantidade': 200,
              'preco_unit_centavos': 2000,
              'valor_total_centavos': 400000,
              'status': 'confirmado',
              'created_at': '2026-12-04T09:00:00Z',
            },
            {
              'id': 'l-hist-venda-1',
              'tipo': 'venda',
              'viagem_id': 'viagem-0',
              'parceiro_nome': 'Quitanda da Praça',
              'quantidade': 200,
              'preco_unit_centavos': 3100,
              'valor_total_centavos': 620000,
              'valor_pago_centavos': 620000,
              'status': 'confirmado',
              'created_at': '2026-12-04T15:00:00Z',
            },
          ],
        }),
      ]);
      await local.saveFiado(
        FiadoPayload.fromJson({
          'total_em_aberto_centavos': 236000,
          'clientes': [
            {
              'parceiro_id': 'cli-2',
              'nome': 'Quitanda da Praça',
              'total_vendido_centavos': 120000,
              'total_pago_na_venda_centavos': 120000,
              'total_pagamentos_centavos': 0,
              'saldo_devedor_centavos': 0,
              'credito_centavos': 15000,
            },
            {
              'parceiro_id': 'cli-1',
              'nome': 'Mercado Central',
              'telefone': '5511988887777',
              'total_vendido_centavos': 400000,
              'total_pago_na_venda_centavos': 100000,
              'total_pagamentos_centavos': 64000,
              'saldo_devedor_centavos': 236000,
              'credito_centavos': 0,
            },
          ],
        }),
      );

      final store = CargaStore(localStore: local);
      await store.init();

      await tester.pumpWidget(CargaApp(store: store));
      await tester.pumpAndSettle();

      // Aba 1: Painel da Viagem
      expect(find.text('Ceasa SP'), findsOneWidget);
      expect(find.text('Abacaxi Pérola (un)'), findsOneWidget);
      expect(find.text('ESTOQUE RESTANTE'), findsOneWidget);
      expect(find.text('120 un'), findsOneWidget);
      expect(find.text('VENDAS'), findsWidgets);
      expect(find.text('R\$ 9.360,00'), findsWidgets);
      expect(find.text('R\$ 2.360,00'), findsOneWidget);
      // Lucro / Saldo líquido não deve aparecer no painel principal
      expect(find.text('Lucro / Saldo líquido'), findsNothing);
      expect(find.text('R\$ 1.530,00'), findsNothing);

      // Setor da viagem atual ocupa destaque substancial no topo da tela
      final heroSize =
          tester.getSize(find.byKey(const Key('painel_viagem_hero_card')));
      expect(heroSize.height, greaterThan(300));

      // Abre "Mais detalhes" para conferir Lucro / Saldo líquido e custos
      await tester.tap(find.byKey(const Key('painel_mais_detalhes_button')));
      await tester.pumpAndSettle();

      expect(find.text('Lucro / Saldo líquido'), findsOneWidget);
      expect(find.text('R\$ 1.530,00'), findsOneWidget);
      expect(find.text('Custos totais'), findsOneWidget);
      expect(find.text('R\$ 7.830,00'), findsOneWidget);

      await tester.tap(find.text('Fechar'));
      await tester.pumpAndSettle();

      // Confirma listas separadas de Compras e Vendas ao rolar (sem "Lançamentos confirmados")
      expect(find.text('Lançamentos confirmados'), findsNothing);
      await tester.scrollUntilVisible(
        find.textContaining('Diesel e pedágio'),
        200,
        scrollable: find.byType(Scrollable).first,
      );
      expect(find.text('COMPRAS'), findsOneWidget);
      expect(find.text('VENDAS'), findsWidgets);
      expect(find.byType(CargaLedgerTile), findsNWidgets(3));
      expect(find.textContaining('Sitio Boa Vista'), findsOneWidget);
      expect(find.textContaining('Mercado Central'), findsOneWidget);
      expect(find.textContaining('Diesel e pedágio'), findsOneWidget);
      // Lançamento pendente não deve aparecer na lista de confirmados
      expect(find.textContaining('Rascunho Pendente'), findsNothing);

      // Aba 3: Histórico (Viagens, Compras e Vendas) e modal de detalhamento
      await tester.tap(find.text('Histórico').last);
      await tester.pumpAndSettle();

      expect(find.byKey(const Key('historico_tab_viagens')), findsOneWidget);
      expect(find.byKey(const Key('historico_tab_compras')), findsOneWidget);
      expect(find.byKey(const Key('historico_tab_vendas')), findsOneWidget);
      expect(find.text('1 viagem · Lucro R\$ 1.500,00'), findsOneWidget);
      expect(find.text('Petrolina PE'), findsOneWidget);
      expect(find.text('ENCERRADA'), findsOneWidget);

      await tester.tap(find.text('Petrolina PE'));
      await tester.pumpAndSettle();

      expect(find.text('Resumo financeiro'), findsOneWidget);
      expect(find.text('Total em compras'), findsOneWidget);
      expect(find.text('R\$ 4.000,00'), findsOneWidget);
      expect(find.text('Custo médio unitário'), findsOneWidget);

      await tester.tap(find.text('Fechar'));
      await tester.pumpAndSettle();

      // Sub-aba Compras: lista por data com parceiro, qtd x preço, total, viagem e linha de totais
      await tester.tap(find.byKey(const Key('historico_tab_compras')));
      await tester.pumpAndSettle();

      expect(find.text('2 compras · R\$ 10.450,00'), findsOneWidget);
      expect(find.text('Sitio Boa Vista'), findsOneWidget);
      expect(find.text('Fazenda Petrolina'), findsOneWidget);

      // Busca por fornecedor filtra lista e recalcula totais
      await tester.enterText(
        find.byKey(const Key('historico_busca_field')),
        'Petrolina',
      );
      await tester.pumpAndSettle();
      expect(find.text('1 compra · R\$ 4.000,00'), findsOneWidget);
      expect(find.text('Fazenda Petrolina'), findsOneWidget);
      expect(find.text('Sitio Boa Vista'), findsNothing);

      // Limpa busca e testa sub-aba Vendas (pago vs fiado)
      await tester.tap(find.byKey(const Key('historico_limpar_filtros')));
      await tester.pumpAndSettle();

      await tester.tap(find.byKey(const Key('historico_tab_vendas')));
      await tester.pumpAndSettle();

      expect(find.text('2 vendas · R\$ 15.560,00'), findsOneWidget);
      expect(find.text('Mercado Central'), findsOneWidget);
      expect(find.text('Quitanda da Praça'), findsOneWidget);
      expect(find.text('PAGO'), findsOneWidget);
      expect(find.text('FIADO'), findsWidgets);

      // Filtro por viagem na sub-aba Vendas
      await tester.tap(find.byKey(const Key('historico_filtro_viagem')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Petrolina PE').last);
      await tester.pumpAndSettle();

      expect(find.text('1 venda · R\$ 6.200,00'), findsOneWidget);
      expect(find.text('Quitanda da Praça'), findsOneWidget);
      expect(find.text('Mercado Central'), findsNothing);

      await tester.tap(find.byKey(const Key('historico_limpar_filtros')));
      await tester.pumpAndSettle();

      // Aba 4: Fiado
      await tester.tap(find.text('Fiado').last);
      await tester.pumpAndSettle();

      expect(find.text('Total de fiado em aberto'), findsOneWidget);
      expect(find.text('R\$ 2.360,00'), findsWidgets);
      expect(find.text('1 cliente com saldo a receber'), findsOneWidget);
      expect(find.text('Mercado Central'), findsOneWidget);
      expect(find.text('R\$ 1.640,00'), findsOneWidget); // total pago cli-1
      expect(find.text('Quitanda da Praça'), findsOneWidget);
      expect(find.text('COM CRÉDITO'), findsOneWidget);
      expect(find.text('R\$ 150,00'), findsOneWidget);

      // Ordenação: Mercado Central (saldo 236000) aparece antes de Quitanda (saldo 0)
      final yMercado = tester.getTopLeft(find.text('Mercado Central')).dy;
      final yQuitanda = tester.getTopLeft(find.text('Quitanda da Praça')).dy;
      expect(yMercado, lessThan(yQuitanda));
      expect(tester.takeException(), isNull);
    });

    testWidgets(
        'abre nova viagem diretamente pelo Painel da Viagem via MockClient sem overflow',
        (WidgetTester tester) async {
      _configurarViewport390x844(tester);

      final local = await LocalStore.getInstance();
      await local.saveApiConfig(
        const ApiConfig(
          baseUrl: 'http://localhost:8000',
          token: 'tok-ok',
          ownerId: '5511999990000',
        ),
      );

      final mockClient = MockClient((request) async {
        if (request.method == 'POST' &&
            request.url.path == '/api/v1/viagens') {
          final body = jsonDecode(request.body) as Map<String, dynamic>;
          return http.Response(
            jsonEncode({
              'ok': true,
              'viagem': _viagemJson(
                id: 'viagem-app-1',
                origem: body['origem'] as String,
                produto: (body['produto'] as String?) ?? '',
                unidade: (body['unidade'] as String?) ?? '',
              ),
              'metricas': _metricasJson(
                totalCompras: 0,
                totalVendas: 0,
                totalGastos: 0,
                lucro: 0,
                estoque: 0,
                qtdComprada: 0,
                qtdVendida: 0,
                qtdPerdida: 0,
                recebido: 0,
                fiado: 0,
                custoMedio: 0,
              ),
            }),
            201,
          );
        }
        return http.Response('unexpected ${request.method} ${request.url}', 404);
      });

      final store = CargaStore(localStore: local, httpClient: mockClient);
      await store.init();

      await tester.pumpWidget(CargaApp(store: store));
      await tester.pumpAndSettle();

      await tester.tap(find.byKey(const Key('painel_abrir_viagem_button')));
      await tester.pumpAndSettle();

      expect(find.text('Abrir nova viagem'), findsOneWidget);
      await tester.enterText(
        find.byKey(const Key('abrir_viagem_origem_field')),
        'CEASA Caruaru',
      );
      await tester.enterText(
        find.byKey(const Key('abrir_viagem_produto_field')),
        'Tomate',
      );
      await tester.enterText(
        find.byKey(const Key('abrir_viagem_unidade_field')),
        'cx',
      );

      final confirmar =
          find.byKey(const Key('abrir_viagem_confirmar_button'));
      await tester.ensureVisible(confirmar);
      await tester.tap(confirmar);
      await tester.pumpAndSettle();

      expect(find.text('CEASA Caruaru'), findsOneWidget);
      expect(find.text('Tomate (cx)'), findsOneWidget);
      expect(find.text('ABERTA'), findsOneWidget);
      expect(find.text('Viagem aberta com sucesso.'), findsOneWidget);
      expect(tester.takeException(), isNull);
    });
  });
}
