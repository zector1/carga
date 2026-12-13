import 'dart:convert';

import 'package:carga_app/data/api_models.dart';
import 'package:carga_app/data/local_store.dart';
import 'package:carga_app/state/carga_store.dart';
import 'package:carga_app/ui/fiado_screen.dart';
import 'package:carga_app/ui/theme.dart';
import 'package:flutter/services.dart';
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

FiadoPayload _fiadoInicial() => FiadoPayload.fromJson({
      'total_em_aberto_centavos': 236000,
      'clientes': [
        {
          'parceiro_id': 'cli-1',
          'nome': 'Mercado Central',
          'telefone': '(11) 98888-7777',
          'total_vendido_centavos': 400000,
          'total_pago_na_venda_centavos': 100000,
          'total_pagamentos_centavos': 64000,
          'saldo_devedor_centavos': 236000,
          'credito_centavos': 0,
        },
        {
          'parceiro_id': 'cli-2',
          'nome': 'Quitanda da Praça',
          'telefone': '5511977776666',
          'total_vendido_centavos': 120000,
          'total_pago_na_venda_centavos': 120000,
          'total_pagamentos_centavos': 0,
          'saldo_devedor_centavos': 0,
          'credito_centavos': 15000,
        },
        {
          'parceiro_id': 'cli-3',
          'nome': 'Barraca do Zé',
          'total_vendido_centavos': 80000,
          'total_pago_na_venda_centavos': 80000,
          'total_pagamentos_centavos': 0,
          'saldo_devedor_centavos': 0,
          'credito_centavos': 0,
        },
      ],
    });

Widget _envolverTema({
  required ThemeMode themeMode,
  required Widget child,
}) {
  return MaterialApp(
    debugShowCheckedModeBanner: false,
    theme: buildCargaTheme(),
    darkTheme: buildCargaDarkTheme(),
    themeMode: themeMode,
    home: Scaffold(body: child),
  );
}

void main() {
  setUp(() {
    SharedPreferences.setMockInitialValues({});
  });

  group('Funções puras de cobrança no WhatsApp', () {
    test('monta mensagem e URI wa.me para telefone BR com e sem DDI e sem telefone',
        () {
      const cliSemDdi = ClienteFiadoItem(
        parceiroId: 'cli-1',
        nome: 'Mercado Central',
        telefone: '(11) 98888-7777',
        totalVendidoCentavos: 400000,
        totalPagoNaVendaCentavos: 100000,
        totalPagamentosCentavos: 64000,
        saldoDevedorCentavos: 236000,
      );

      final msg = montarMensagemCobrancaFiado(cliSemDdi);
      expect(
        msg,
        'Olá Mercado Central, tudo bem? Passando para lembrar do saldo em aberto de R\$ 2.360,00.',
      );

      final uriSemDdi = construirUriWhatsAppCobranca(cliSemDdi);
      expect(uriSemDdi.scheme, 'https');
      expect(uriSemDdi.host, 'wa.me');
      expect(uriSemDdi.path, '/5511988887777');
      expect(uriSemDdi.queryParameters['text'], msg);

      const cliComDdi = ClienteFiadoItem(
        parceiroId: 'cli-2',
        nome: 'Mercado Central',
        telefone: '+55 (11) 98888-7777',
        totalVendidoCentavos: 236000,
        totalPagoNaVendaCentavos: 0,
        totalPagamentosCentavos: 0,
        saldoDevedorCentavos: 236000,
      );
      final uriComDdi = construirUriWhatsAppCobranca(cliComDdi);
      expect(uriComDdi.path, '/5511988887777');

      const cliSemTelefone = ClienteFiadoItem(
        parceiroId: 'cli-3',
        nome: 'Quitanda Nova',
        totalVendidoCentavos: 50000,
        totalPagoNaVendaCentavos: 0,
        totalPagamentosCentavos: 0,
        saldoDevedorCentavos: 50000,
      );
      final uriSemTel = construirUriWhatsAppCobranca(cliSemTelefone);
      expect(uriSemTel.path, '/');
      expect(
        uriSemTel.queryParameters['text'],
        montarMensagemCobrancaFiado(cliSemTelefone),
      );
    });
  });

  for (final themeMode in [ThemeMode.light, ThemeMode.dark]) {
    final temaLabel = themeMode == ThemeMode.light ? 'claro' : 'escuro';

    group('Ações reais da tela de Fiado ($temaLabel, 390x844)', () {
      testWidgets(
          'registra pagamento via Pix com pré-preenchimento, atualiza saldo para R\$ 0,00 e exibe SnackBar',
          (WidgetTester tester) async {
        _configurarViewport390x844(tester);

        final local = await LocalStore.getInstance();
        await local.saveApiConfig(const ApiConfig(
          baseUrl: 'http://localhost:8000',
          token: 'tok-ok',
          ownerId: '5511999990000',
        ));
        await local.saveFiado(_fiadoInicial());

        Map<String, dynamic>? bodyEnviado;
        final mockClient = MockClient((request) async {
          if (request.method == 'POST' &&
              request.url.path == '/api/v1/pagamentos') {
            bodyEnviado = jsonDecode(request.body) as Map<String, dynamic>;
            return http.Response(
              jsonEncode({
                'ok': true,
                'pagamento': {
                  'id': 'pag-100',
                  'owner_id': '5511999990000',
                  'venda_id': '',
                  'parceiro_id': 'cli-1',
                  'valor_centavos': bodyEnviado!['valor_centavos'],
                  'data': '2026-12-06',
                  'origem': bodyEnviado!['origem'],
                  'status': 'confirmado',
                },
                'fiado': {
                  'total_em_aberto_centavos': 0,
                  'clientes': [
                    {
                      'parceiro_id': 'cli-1',
                      'nome': 'Mercado Central',
                      'telefone': '(11) 98888-7777',
                      'total_vendido_centavos': 400000,
                      'total_pago_na_venda_centavos': 100000,
                      'total_pagamentos_centavos': 300000,
                      'saldo_devedor_centavos': 0,
                      'credito_centavos': 0,
                    },
                    {
                      'parceiro_id': 'cli-2',
                      'nome': 'Quitanda da Praça',
                      'telefone': '5511977776666',
                      'total_vendido_centavos': 120000,
                      'total_pago_na_venda_centavos': 120000,
                      'total_pagamentos_centavos': 0,
                      'saldo_devedor_centavos': 0,
                      'credito_centavos': 15000,
                    },
                    {
                      'parceiro_id': 'cli-3',
                      'nome': 'Barraca do Zé',
                      'total_vendido_centavos': 80000,
                      'total_pago_na_venda_centavos': 80000,
                      'total_pagamentos_centavos': 0,
                      'saldo_devedor_centavos': 0,
                      'credito_centavos': 0,
                    },
                  ],
                },
              }),
              201,
              headers: {'content-type': 'application/json; charset=utf-8'},
            );
          }
          return http.Response(
              'unexpected ${request.method} ${request.url}', 404);
        });

        final store = CargaStore(localStore: local, httpClient: mockClient);
        await store.init();

        await tester.pumpWidget(
          _envolverTema(
            themeMode: themeMode,
            child: FiadoScreen(store: store),
          ),
        );
        await tester.pumpAndSettle();

        // Cliente com dívida exibe ambos os botões; clientes quitado e com crédito não exibem
        expect(
          find.byKey(const Key('fiado_registrar_pagamento_cli-1')),
          findsOneWidget,
        );
        expect(
          find.byKey(const Key('fiado_cobrar_whatsapp_cli-1')),
          findsOneWidget,
        );
        expect(
          find.byKey(const Key('fiado_registrar_pagamento_cli-2')),
          findsNothing,
        );
        expect(
          find.byKey(const Key('fiado_cobrar_whatsapp_cli-2')),
          findsNothing,
        );
        expect(
          find.byKey(const Key('fiado_registrar_pagamento_cli-3')),
          findsNothing,
        );
        expect(
          find.byKey(const Key('fiado_cobrar_whatsapp_cli-3')),
          findsNothing,
        );

        await tester.tap(find.byKey(const Key('fiado_registrar_pagamento_cli-1')));
        await tester.pumpAndSettle();

        // Modal aberto pré-preenchido com o saldo devedor
        final campoValor = tester.widget<TextField>(
          find.byKey(const Key('pagamento_valor_field')),
        );
        expect(campoValor.controller!.text, '2.360,00');

        // Valida valor inválido (0) e depois usa atalho "Quitar tudo"
        await tester.enterText(
          find.byKey(const Key('pagamento_valor_field')),
          '0',
        );
        await tester.tap(find.byKey(const Key('pagamento_confirmar_button')));
        await tester.pumpAndSettle();
        expect(
          find.text('Informe um valor válido maior que zero.'),
          findsOneWidget,
        );
        expect(bodyEnviado, isNull);

        await tester.tap(find.byKey(const Key('pagamento_quitar_tudo_chip')));
        await tester.pumpAndSettle();
        expect(campoValor.controller!.text, '2.360,00');

        // Troca origem para Pix e confirma
        await tester.tap(find.byKey(const Key('pagamento_origem_pix')));
        await tester.pumpAndSettle();

        await tester.tap(find.byKey(const Key('pagamento_confirmar_button')));
        await tester.pumpAndSettle();

        expect(bodyEnviado, {
          'parceiro_id': 'cli-1',
          'valor_centavos': 236000,
          'origem': 'pix',
        });
        expect(find.text('Pagamento registrado com sucesso.'), findsOneWidget);
        expect(find.text('R\$ 0,00'), findsWidgets);
        expect(find.text('0 clientes com saldo a receber'), findsOneWidget);
        expect(
          find.byKey(const Key('fiado_registrar_pagamento_cli-1')),
          findsNothing,
        );
        expect(tester.takeException(), isNull);
      });

      testWidgets(
          'cobra no WhatsApp copiando mensagem, chamando URI wa.me e exibindo SnackBar',
          (WidgetTester tester) async {
        _configurarViewport390x844(tester);

        String? textoCopiado;
        tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(
          SystemChannels.platform,
          (MethodCall methodCall) async {
            if (methodCall.method == 'Clipboard.setData') {
              final args = methodCall.arguments as Map<dynamic, dynamic>;
              textoCopiado = args['text'] as String?;
            }
            return null;
          },
        );
        addTearDown(() {
          tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(
            SystemChannels.platform,
            null,
          );
        });

        final local = await LocalStore.getInstance();
        await local.saveFiado(_fiadoInicial());
        final store = CargaStore(localStore: local);
        await store.init();

        Uri? uriRecebida;
        await tester.pumpWidget(
          _envolverTema(
            themeMode: themeMode,
            child: FiadoScreen(
              store: store,
              onLaunchWhatsApp: (uri) async {
                uriRecebida = uri;
                return true;
              },
            ),
          ),
        );
        await tester.pumpAndSettle();

        await tester.tap(find.byKey(const Key('fiado_cobrar_whatsapp_cli-1')));
        await tester.pumpAndSettle();

        const mensagemEsperada =
            'Olá Mercado Central, tudo bem? Passando para lembrar do saldo em aberto de R\$ 2.360,00.';
        expect(textoCopiado, mensagemEsperada);
        expect(uriRecebida, isNotNull);
        expect(uriRecebida!.scheme, 'https');
        expect(uriRecebida!.host, 'wa.me');
        expect(uriRecebida!.path, '/5511988887777');
        expect(uriRecebida!.queryParameters['text'], mensagemEsperada);
        expect(
          find.text('Cobrança pronta no WhatsApp (mensagem copiada).'),
          findsOneWidget,
        );
        expect(tester.takeException(), isNull);
      });
    });
  }
}
