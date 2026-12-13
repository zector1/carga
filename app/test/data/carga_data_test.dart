import 'dart:convert';

import 'package:carga_app/data/api_models.dart';
import 'package:carga_app/data/carga_api_client.dart';
import 'package:carga_app/data/local_store.dart';
import 'package:carga_app/domain/domain.dart';
import 'package:carga_app/state/carga_store.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:shared_preferences/shared_preferences.dart';

Map<String, dynamic> _metricasJson({
  int totalCompras = 500000,
  int totalVendas = 700000,
  int totalGastos = 50000,
  int lucro = 150000,
  int estoque = 20,
  int qtdComprada = 100,
  int qtdVendida = 80,
  int qtdPerdida = 0,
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
      'total_recebido_vendas_centavos': 500000,
      'total_fiado_vendas_centavos': 200000,
      'custo_medio_unit_centavos': 5000,
      'valor_estoque_custo_centavos': estoque * 5000,
      'preco_empate_restante_centavos': 0,
      'total_transferencias_saida_centavos': 0,
      'qtd_transferida': 0,
    };

Map<String, dynamic> _viagemJson({
  String id = 'viagem-1',
  String ownerId = '5511999990000',
  String status = 'aberta',
}) =>
    {
      'id': id,
      'owner_id': ownerId,
      'data': '2026-12-06',
      'origem': 'Ceasa SP',
      'produto': 'Banana Nanica',
      'unidade': 'cx',
      'status': status,
      'created_at': '2026-12-06T08:00:00Z',
      'updated_at': '2026-12-06T10:00:00Z',
    };

void main() {
  setUp(() {
    SharedPreferences.setMockInitialValues({});
  });

  group('Hidratação offline e Radar sem rede', () {
    test('init sem cache usa Parametros padrão e simularRadar roda 100% offline',
        () async {
      final prefs = await SharedPreferences.getInstance();
      final store = CargaStore(localStore: LocalStore(prefs));

      await store.init();

      expect(store.initialized, isTrue);
      expect(store.isApiConfigured, isFalse);
      expect(store.parametros.precoVendaEsperadoCentavos, greaterThan(0));
      expect(store.parametros.custoRotaCentavos, greaterThan(0));
      expect(store.viagemAtual, isNull);
      expect(store.historicoViagens, isEmpty);
      expect(store.parceiros, isEmpty);

      final radar = store.simularRadar(
        qtd: 100,
        precoCompraCentavos: 3000,
      );

      expect(radar.investimentoCentavos, 300000);
      expect(
        radar.capitalNecessarioCentavos,
        300000 + store.parametros.custoRotaCentavos,
      );
      expect(radar.cenarios.keys, containsAll(['min', 'esperada', 'max']));
      expect(
        radar.cenarios['min']!.perdaBps,
        store.parametros.perdaMinBps,
      );
      expect(
        radar.cenarios['max']!.perdaBps,
        store.parametros.perdaMaxBps,
      );
    });

    test('init hidrata viagemAtual, historico, fiado, parceiros e lastSyncAt do cache',
        () async {
      final localInit = await LocalStore.getInstance();
      final viagemAtual = ViagemAtualPayload.fromJson({
        'viagem': _viagemJson(),
        'metricas': _metricasJson(),
        'lancamentos': [
          {
            'id': 'comp-1',
            'tipo': 'compra',
            'owner_id': '5511999990000',
            'viagem_id': 'viagem-1',
            'parceiro_id': 'forn-1',
            'parceiro_nome': 'Sitio Boa Vista',
            'quantidade': 100,
            'preco_unit_centavos': 5000,
            'valor_total_centavos': 500000,
            'origem': 'normal',
            'status': 'confirmado',
            'created_at': '2026-12-06T08:05:00Z',
          },
        ],
        'fiado_total_em_aberto_centavos': 200000,
      });
      final historico = [
        ViagemHistoricoItem.fromJson({
          ..._viagemJson(id: 'viagem-0', status: 'encerrada'),
          'resumo': {
            'total_compras_centavos': 400000,
            'total_vendas_centavos': 600000,
            'total_gastos_centavos': 50000,
            'lucro_centavos': 150000,
            'estoque': 0,
          },
          'metricas': _metricasJson(estoque: 0),
        }),
      ];
      final fiado = FiadoPayload.fromJson({
        'total_em_aberto_centavos': 200000,
        'clientes': [
          {
            'parceiro_id': 'cli-1',
            'nome': 'Mercado Central',
            'telefone': '5511988887777',
            'total_vendido_centavos': 350000,
            'total_pago_na_venda_centavos': 100000,
            'total_pagamentos_centavos': 50000,
            'saldo_devedor_centavos': 200000,
            'credito_centavos': 0,
          },
        ],
      });
      final parceiros = [
        Parceiro(
          id: 'forn-1',
          ownerId: '5511999990000',
          tipo: tipoFornecedor,
          nome: 'Sitio Boa Vista',
        ),
        Parceiro(
          id: 'cli-1',
          ownerId: '5511999990000',
          tipo: tipoCliente,
          nome: 'Mercado Central',
        ),
      ];
      final syncTime = DateTime.utc(2026, 12, 6, 12, 0);

      await localInit.saveApiConfig(const ApiConfig(
        baseUrl: 'http://localhost:8000',
        token: 'segredo-123',
        ownerId: '5511999990000',
      ));
      await localInit.saveViagemAtual(viagemAtual);
      await localInit.saveHistoricoViagens(historico);
      await localInit.saveFiado(fiado);
      await localInit.saveParceiros(parceiros);
      await localInit.saveLastSyncAt(syncTime);

      // Novo store sem chamadas HTTP deve hidratar tudo imediatamente
      final store = CargaStore(localStore: localInit);
      await store.init();

      expect(store.config.token, 'segredo-123');
      expect(store.viagemAtual, viagemAtual);
      expect(store.viagemAtual!.lancamentos.single.parceiroNome,
          'Sitio Boa Vista');
      expect(store.historicoViagens, historico);
      expect(store.fiado, fiado);
      expect(store.fiado!.clientes.single.totalPagoCentavos, 150000);
      expect(store.fornecedores.length, 1);
      expect(store.clientes.length, 1);
      expect(store.lastSyncAt, syncTime);
    });
  });

  group('CargaApiClient headers, endpoints e erros', () {
    test('envia Authorization Bearer, X-Owner-Id e Content-Type em chamadas reais',
        () async {
      final captured = <http.Request>[];
      final mockClient = MockClient((request) async {
        captured.add(request);
        if (request.url.path == '/health') {
          return http.Response(jsonEncode({'ok': true, 'db': 'ok'}), 200);
        }
        if (request.url.path == '/api/v1/parceiros') {
          return http.Response(
            jsonEncode({
              'parceiros': [
                {
                  'id': 'forn-1',
                  'owner_id': '5511999990000',
                  'tipo': 'fornecedor',
                  'nome': 'Produtor Joao',
                  'nome_normalizado': 'produtor joao',
                  'apelidos': <String>[],
                  'telefone': null,
                }
              ]
            }),
            200,
          );
        }
        if (request.url.path == '/api/v1/viagens/atual') {
          return http.Response(
            jsonEncode({
              'viagem': _viagemJson(),
              'metricas': _metricasJson(),
              'lancamentos': <dynamic>[],
              'fiado_total_em_aberto_centavos': 12345,
            }),
            200,
          );
        }
        return http.Response('not found', 404);
      });

      final client = CargaApiClient(
        config: const ApiConfig(
          baseUrl: 'http://10.0.2.2:8000/',
          token: 'meu-token-secreto',
          ownerId: '5511999990000',
        ),
        httpClient: mockClient,
      );

      final health = await client.checkHealth();
      final parceiros = await client.listParceiros(tipo: 'fornecedor');
      final atual = await client.getViagemAtual();

      expect(health.ok, isTrue);
      expect(health.db, 'ok');
      expect(parceiros.single.nome, 'Produtor Joao');
      expect(atual.fiadoTotalEmAbertoCentavos, 12345);

      expect(captured.length, 3);
      for (final req in captured) {
        expect(req.headers['Authorization'], 'Bearer meu-token-secreto');
        expect(req.headers['X-Owner-Id'], '5511999990000');
        expect(req.headers['Content-Type'], 'application/json');
      }
      expect(captured[1].url.toString(),
          'http://10.0.2.2:8000/api/v1/parceiros?tipo=fornecedor');
    });

    test('trata 401 e 422 com CargaApiException clara sem vazar token', () async {
      final mock401 = MockClient((_) async {
        return http.Response(
          jsonEncode({'ok': false, 'error': 'unauthorized'}),
          401,
        );
      });
      final client401 = CargaApiClient(
        config: const ApiConfig(
          baseUrl: 'http://localhost:8000',
          token: 'token-super-secreto',
        ),
        httpClient: mock401,
      );

      await expectLater(
        client401.getViagemAtual(),
        throwsA(
          isA<CargaApiException>()
              .having((e) => e.statusCode, 'statusCode', 401)
              .having((e) => e.isUnauthorized, 'isUnauthorized', isTrue)
              .having(
                (e) => e.message.contains('token-super-secreto'),
                'nao contem token',
                isFalse,
              ),
        ),
      );

      final mock422 = MockClient((_) async {
        return http.Response(
          jsonEncode({
            'detail': [
              {
                'loc': ['body', 'quantidade'],
                'msg': 'Input should be greater than 0',
                'type': 'greater_than',
              }
            ]
          }),
          422,
        );
      });
      final client422 = CargaApiClient(
        config: const ApiConfig(
          baseUrl: 'http://localhost:8000',
          token: 'token-valido',
        ),
        httpClient: mock422,
      );

      await expectLater(
        client422.fecharCompra(
          const FecharCompraInput(quantidade: 0, precoUnitCentavos: 1000),
        ),
        throwsA(
          isA<CargaApiException>()
              .having((e) => e.statusCode, 'statusCode', 422)
              .having((e) => e.isValidation, 'isValidation', isTrue)
              .having(
                (e) => e.message,
                'message',
                contains('quantidade: Input should be greater than 0'),
              ),
        ),
      );
    });
  });

  group('CargaStore fallback offline e mutações persistidas', () {
    test('mantém cache anterior e sinaliza isOffline e erroSync em falha de rede',
        () async {
      final local = await LocalStore.getInstance();
      final cachedViagem = ViagemAtualPayload.fromJson({
        'viagem': _viagemJson(),
        'metricas': _metricasJson(),
        'lancamentos': const [],
        'fiado_total_em_aberto_centavos': 9000,
      });
      await local.saveApiConfig(const ApiConfig(
        baseUrl: 'http://localhost:8000',
        token: 'abc',
        ownerId: '5511999990000',
      ));
      await local.saveViagemAtual(cachedViagem);

      final failingClient = MockClient((_) async {
        throw http.ClientException('Connection refused');
      });

      final store = CargaStore(localStore: local, httpClient: failingClient);
      await store.init();

      final ok = await store.sincronizarTudo();

      expect(ok, isFalse);
      expect(store.isOffline, isTrue);
      expect(store.erroSync, isNotNull);
      expect(store.viagemAtual, cachedViagem);
      expect(store.isSyncing, isFalse);
    });

    test('fecharCompra, cadastrarFornecedor e salvarParametros atualizam estado e SharedPreferences',
        () async {
      final local = await LocalStore.getInstance();
      await local.saveApiConfig(const ApiConfig(
        baseUrl: 'http://localhost:8000',
        token: 'tok-ok',
        ownerId: '5511999990000',
      ));

      final mockClient = MockClient((request) async {
        if (request.method == 'PUT' &&
            request.url.path == '/api/v1/parametros') {
          final body = jsonDecode(request.body) as Map<String, dynamic>;
          return http.Response(
            jsonEncode({
              'id': 'param-1',
              'owner_id': '5511999990000',
              'configurado': true,
              ...body,
            }),
            200,
          );
        }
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
                'parceiro_nome': 'Fazenda Sol',
                'quantidade': qtd,
                'preco_unit_centavos': preco,
                'valor_total_centavos': qtd * preco,
                'origem': 'normal',
                'status': 'confirmado',
                'created_at': '2026-12-06T14:00:00Z',
              },
              'viagem': _viagemJson(),
              'metricas': _metricasJson(
                totalCompras: qtd * preco,
                qtdComprada: qtd,
                estoque: qtd,
              ),
            }),
            201,
          );
        }
        return http.Response('unexpected ${request.method} ${request.url}', 404);
      });

      final store = CargaStore(localStore: local, httpClient: mockClient);
      await store.init();

      final novosParams = Parametros(
        ownerId: '5511999990000',
        precoVendaEsperadoCentavos: 6200,
        custoRotaCentavos: 180000,
        perdaMinBps: 250,
        perdaMaxBps: 900,
      );
      final paramsOk = await store.salvarParametros(novosParams);
      expect(paramsOk, isTrue);
      expect(store.parametros.id, 'param-1');
      expect(store.parametros.precoVendaEsperadoCentavos, 6200);

      final fornecedor = await store.cadastrarFornecedor(
        nome: 'Fazenda Sol',
        telefone: '5511977776666',
      );
      expect(fornecedor, isNotNull);
      expect(fornecedor!.id, 'forn-99');
      expect(store.fornecedores.map((f) => f.nome), contains('Fazenda Sol'));

      final compraResp = await store.fecharCompra(
        input: FecharCompraInput(
          quantidade: 50,
          precoUnitCentavos: 3400,
          parceiroId: fornecedor.id,
          produto: 'Banana Nanica',
          unidade: 'cx',
        ),
      );
      expect(compraResp, isNotNull);
      expect(compraResp!.ok, isTrue);
      expect(store.viagemAtual, isNotNull);
      expect(store.viagemAtual!.viagem!.id, 'viagem-1');
      expect(store.viagemAtual!.metricas!.qtdComprada, 50);
      expect(store.viagemAtual!.lancamentos.single.id, 'comp-77');
      expect(store.historicoViagens.single.viagem.id, 'viagem-1');

      // Reidrata uma segunda instância do store a partir do SharedPreferences
      final storeRecarregado = CargaStore(
        localStore: await LocalStore.getInstance(),
      );
      await storeRecarregado.init();

      expect(storeRecarregado.parametros.precoVendaEsperadoCentavos, 6200);
      expect(storeRecarregado.fornecedores.single.id, 'forn-99');
      expect(storeRecarregado.viagemAtual!.metricas!.qtdComprada, 50);
      expect(storeRecarregado.viagemAtual!.lancamentos.single.id, 'comp-77');
      expect(storeRecarregado.historicoViagens.single.viagem.id, 'viagem-1');
    });

    test('salvarParametros offline persiste localmente mesmo sem API configurada',
        () async {
      final local = await LocalStore.getInstance();
      final store = CargaStore(localStore: local);
      await store.init();

      final custom = Parametros(
        ownerId: '',
        precoVendaEsperadoCentavos: 7000,
        custoRotaCentavos: 150000,
        perdaMinBps: 400,
        perdaMaxBps: 800,
      );
      final synced = await store.salvarParametros(custom);

      expect(synced, isFalse);
      expect(store.isOffline, isTrue);
      expect(store.parametros, custom);
      expect(local.loadParametros(), custom);
    });

    test('abrirViagem envia POST /api/v1/viagens, atualiza estado/cache e trata conflito 409',
        () async {
      final local = await LocalStore.getInstance();
      await local.saveApiConfig(const ApiConfig(
        baseUrl: 'http://localhost:8000',
        token: 'tok-ok',
        ownerId: '5511999990000',
      ));

      var jaExiste = false;
      final mockClient = MockClient((request) async {
        if (request.method == 'POST' &&
            request.url.path == '/api/v1/viagens') {
          final body = jsonDecode(request.body) as Map<String, dynamic>;
          final encerrarAnterior = (body['encerrar_anterior'] as bool?) ?? false;
          if (jaExiste && !encerrarAnterior) {
            return http.Response(
              jsonEncode({'error': 'viagem_ja_aberta'}),
              409,
            );
          }
          jaExiste = true;
          return http.Response(
            jsonEncode({
              'ok': true,
              'viagem': {
                'id': 'viagem-nova',
                'owner_id': '5511999990000',
                'data': '2026-12-06',
                'origem': body['origem'],
                'produto': body['produto'],
                'unidade': body['unidade'],
                'status': 'aberta',
              },
              'metricas': _metricasJson(
                totalCompras: 0,
                qtdComprada: 0,
                estoque: 0,
              ),
            }),
            201,
          );
        }
        return http.Response('unexpected ${request.method} ${request.url}', 404);
      });

      final store = CargaStore(localStore: local, httpClient: mockClient);
      await store.init();

      final aberta = await store.abrirViagem(
        input: const AbrirViagemInput(
          origem: 'CEASA Caruaru',
          produto: 'Tomate',
          unidade: 'cx',
        ),
      );

      expect(aberta, isNotNull);
      expect(aberta!.ok, isTrue);
      expect(store.viagemAtual!.viagem!.id, 'viagem-nova');
      expect(store.viagemAtual!.viagem!.origem, 'CEASA Caruaru');
      expect(store.viagemAtual!.lancamentos, isEmpty);
      expect(store.historicoViagens.first.viagem.id, 'viagem-nova');

      final conflito = await store.abrirViagem(
        input: const AbrirViagemInput(origem: 'CEASA Salvador'),
      );
      expect(conflito, isNull);
      expect(store.ultimoStatusCodeErro, 409);
      expect(store.erroSync, 'Já existe uma viagem aberta.');

      final recarregado = CargaStore(localStore: await LocalStore.getInstance());
      await recarregado.init();
      expect(recarregado.viagemAtual!.viagem!.id, 'viagem-nova');
    });

    test('cache/reidratação de produtos, unidadeParaProduto e salvarUnidadeProduto',
        () async {
      final local = await LocalStore.getInstance();
      await local.saveApiConfig(const ApiConfig(
        baseUrl: 'http://localhost:8000',
        token: 'tok-ok',
        ownerId: '5511999990000',
      ));

      final mockClient = MockClient((request) async {
        if (request.method == 'GET' &&
            request.url.path == '/api/v1/produtos') {
          return http.Response(
            jsonEncode({
              'produtos': [
                {
                  'id': 'prod-1',
                  'owner_id': '5511999990000',
                  'nome': 'Abacaxi',
                  'unidade': 'un',
                },
              ],
            }),
            200,
            headers: {'content-type': 'application/json; charset=utf-8'},
          );
        }
        if (request.method == 'PUT' &&
            request.url.path == '/api/v1/produtos') {
          final body = jsonDecode(request.body) as Map<String, dynamic>;
          return http.Response(
            jsonEncode({
              'ok': true,
              'produto': {
                'id': 'prod-2',
                'owner_id': '5511999990000',
                'nome': body['nome'],
                'unidade': body['unidade'],
              },
            }),
            200,
            headers: {'content-type': 'application/json; charset=utf-8'},
          );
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
        if (request.method == 'GET' &&
            request.url.path == '/api/v1/viagens') {
          return http.Response(jsonEncode({'viagens': const []}), 200);
        }
        if (request.method == 'GET' && request.url.path == '/api/v1/fiado') {
          return http.Response(
            jsonEncode({'total_em_aberto_centavos': 0, 'clientes': const []}),
            200,
          );
        }
        if (request.method == 'GET' &&
            request.url.path == '/api/v1/parceiros') {
          return http.Response(jsonEncode({'parceiros': const []}), 200);
        }
        if (request.method == 'GET' &&
            request.url.path == '/api/v1/parametros') {
          return http.Response(
            jsonEncode({
              'id': null,
              'owner_id': '5511999990000',
              'configurado': false,
              'preco_venda_esperado_centavos': 0,
              'custo_rota_centavos': 0,
              'perda_min_bps': 0,
              'perda_max_bps': 0,
            }),
            200,
          );
        }
        return http.Response('unexpected ${request.method} ${request.url}', 404);
      });

      final store = CargaStore(localStore: local, httpClient: mockClient);
      await store.init();

      final synced = await store.sincronizarTudo();
      expect(synced, isTrue);
      expect(store.produtos.length, 1);
      expect(store.unidadeParaProduto('abacaxi'), 'un');

      final salvo = await store.salvarUnidadeProduto(
        nome: 'Maçã Gala',
        unidade: 'cx',
      );
      expect(salvo, isNotNull);
      expect(salvo!.id, 'prod-2');
      expect(store.unidadeParaProduto('maca gala'), 'cx');

      // Reidrata em novo store sem rede e verifica fallback em viagemAtual/historico
      final storeRecarregado = CargaStore(
        localStore: await LocalStore.getInstance(),
      );
      await storeRecarregado.init();
      expect(storeRecarregado.produtos.length, 2);
      expect(storeRecarregado.unidadeParaProduto('MAÇÃ GALA'), 'cx');

      // Fallback para historicoViagens quando produto não está em _produtos
      await local.saveHistoricoViagens([
        ViagemHistoricoItem.fromJson({
          ..._viagemJson(id: 'v-hist', status: 'encerrada'),
          'produto': 'Cebola Roxa',
          'unidade': 'sc',
          'resumo': {
            'total_compras_centavos': 100000,
            'total_vendas_centavos': 150000,
            'total_gastos_centavos': 10000,
            'lucro_centavos': 40000,
            'estoque': 0,
          },
          'metricas': _metricasJson(estoque: 0),
        }),
      ]);
      final storeComFallback = CargaStore(localStore: local);
      await storeComFallback.init();
      expect(storeComFallback.unidadeParaProduto('cebola roxa'), 'sc');
    });

    test(
        'registrarPagamento envia POST /api/v1/pagamentos, atualiza fiado, viagemAtual e LocalStore',
        () async {
      final local = await LocalStore.getInstance();
      await local.saveApiConfig(const ApiConfig(
        baseUrl: 'http://localhost:8000',
        token: 'tok-ok',
        ownerId: '5511999990000',
      ));
      await local.saveViagemAtual(
        ViagemAtualPayload.fromJson({
          'viagem': _viagemJson(),
          'metricas': _metricasJson(),
          'lancamentos': const [],
          'fiado_total_em_aberto_centavos': 236000,
        }),
      );
      await local.saveFiado(
        FiadoPayload.fromJson({
          'total_em_aberto_centavos': 236000,
          'clientes': [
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

      Map<String, dynamic>? capturedBody;
      final mockClient = MockClient((request) async {
        if (request.method == 'POST' &&
            request.url.path == '/api/v1/pagamentos') {
          capturedBody = jsonDecode(request.body) as Map<String, dynamic>;
          return http.Response(
            jsonEncode({
              'ok': true,
              'pagamento': {
                'id': 'pag-1',
                'owner_id': '5511999990000',
                'venda_id': 'venda-1',
                'parceiro_id': capturedBody!['parceiro_id'],
                'valor_centavos': capturedBody!['valor_centavos'],
                'data': '2026-12-06',
                'origem': capturedBody!['origem'],
                'status': 'confirmado',
              },
              'fiado': {
                'total_em_aberto_centavos': 136000,
                'clientes': [
                  {
                    'parceiro_id': 'cli-1',
                    'nome': 'Mercado Central',
                    'telefone': '5511988887777',
                    'total_vendido_centavos': 400000,
                    'total_pago_na_venda_centavos': 100000,
                    'total_pagamentos_centavos': 164000,
                    'saldo_devedor_centavos': 136000,
                    'credito_centavos': 0,
                  },
                ],
              },
            }),
            201,
          );
        }
        return http.Response('unexpected ${request.method} ${request.url}', 404);
      });

      final store = CargaStore(localStore: local, httpClient: mockClient);
      await store.init();

      final resp = await store.registrarPagamento(
        parceiroId: 'cli-1',
        valorCentavos: 100000,
        origem: origemPix,
      );

      expect(resp, isNotNull);
      expect(resp!.ok, isTrue);
      expect(resp.pagamento.id, 'pag-1');
      expect(resp.pagamento.origem, origemPix);
      expect(resp.pagamento.valorCentavos, 100000);
      expect(capturedBody, {
        'parceiro_id': 'cli-1',
        'valor_centavos': 100000,
        'origem': 'pix',
      });

      expect(store.fiado, isNotNull);
      expect(store.fiado!.totalEmAbertoCentavos, 136000);
      expect(store.fiado!.clientes.single.saldoDevedorCentavos, 136000);
      expect(store.fiado!.clientes.single.totalPagamentosCentavos, 164000);
      expect(store.viagemAtual!.fiadoTotalEmAbertoCentavos, 136000);
      expect(store.isOffline, isFalse);
      expect(store.lastSyncAt, isNotNull);

      final storeRecarregado = CargaStore(
        localStore: await LocalStore.getInstance(),
      );
      await storeRecarregado.init();
      expect(storeRecarregado.fiado!.totalEmAbertoCentavos, 136000);
      expect(storeRecarregado.viagemAtual!.fiadoTotalEmAbertoCentavos, 136000);
    });
  });
}
