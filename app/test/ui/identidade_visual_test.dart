import 'package:carga_app/data/api_models.dart';
import 'package:carga_app/data/local_store.dart';
import 'package:carga_app/main.dart';
import 'package:carga_app/state/carga_store.dart';
import 'package:carga_app/ui/carga_icons.dart';
import 'package:carga_app/ui/theme.dart';
import 'package:carga_app/ui/widgets.dart';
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

  group('Identidade visual Papel de Feira + Tinta de Carimbo', () {
    testWidgets(
      'renderiza TopBar com BrandMark e botão Ajustes, paleta kraft e dica do WhatsApp sem vendas',
      (WidgetTester tester) async {
        _configurarViewport390x844(tester);

        final local = await LocalStore.getInstance();
        await local.saveViagemAtual(
          ViagemAtualPayload.fromJson({
            'viagem': {
              'id': 'v-1',
              'owner_id': '5511999990000',
              'data': '2026-12-13',
              'origem': 'CEASA',
              'produto': 'Abacaxi',
              'unidade': 'un',
              'status': 'aberta',
            },
            'metricas': {
              'total_compras_centavos': 1602000,
              'total_vendas_centavos': 0,
              'total_gastos_centavos': 0,
              'lucro_centavos': -1602000,
              'estoque': 8010,
              'qtd_comprada': 8010,
              'qtd_vendida': 0,
              'qtd_perdida': 0,
              'total_recebido_vendas_centavos': 0,
              'total_fiado_vendas_centavos': 0,
              'custo_medio_unit_centavos': 200,
              'valor_estoque_custo_centavos': 1602000,
              'preco_empate_restante_centavos': 200,
              'total_transferencias_saida_centavos': 0,
              'qtd_transferida': 0,
            },
            'lancamentos': [
              {
                'id': 'c-1',
                'tipo': 'compra',
                'viagem_id': 'v-1',
                'parceiro_nome': 'João Silva',
                'quantidade': 8010,
                'preco_unit_centavos': 200,
                'valor_total_centavos': 1602000,
                'status': 'confirmado',
                'created_at': '2026-12-13T05:00:00Z',
              },
            ],
            'fiado_total_em_aberto_centavos': 0,
          }),
        );

        final store = CargaStore(localStore: local);
        await store.init();

        await tester.pumpWidget(CargaApp(store: store));
        await tester.pumpAndSettle();

        // Paleta oficial off-white quente no Scaffold
        final scaffold = tester.widget<Scaffold>(find.byType(Scaffold).first);
        final theme = Theme.of(tester.element(find.byType(Scaffold).first));
        expect(theme.scaffoldBackgroundColor, CargaColors.ground);
        expect(scaffold.backgroundColor, isNull);

        // TopBar com logo BrandMark e botão Ajustes (>= 48dp)
        expect(find.byKey(const Key('appbar_brand_mark')), findsOneWidget);
        expect(find.byType(CargaBrandMark), findsOneWidget);
        expect(find.text('Ajustes'), findsOneWidget);
        final ajustesSize =
            tester.getSize(find.byKey(const Key('appbar_config_button')));
        expect(ajustesSize.height, greaterThanOrEqualTo(48));

        // Carimbo ABERTA, divisória tracejada e faixa neutra Investido sem vendas
        expect(find.byType(CargaStamp), findsOneWidget);
        expect(find.text('ABERTA'), findsOneWidget);
        expect(find.byType(ReceiptRule), findsWidgets);
        expect(find.text('INVESTIDO'), findsOneWidget);
        expect(find.text('Viagem aberta, sem vendas'), findsOneWidget);

        // Estado vazio de vendas explicando o fluxo do WhatsApp
        await tester.scrollUntilVisible(
          find.text('Nenhuma venda ainda'),
          200,
          scrollable: find.byType(Scrollable).first,
        );
        expect(find.text('Nenhuma venda ainda'), findsOneWidget);
        expect(
          find.textContaining('vendi 20 abacaxi a 3,50 pro mireu'),
          findsOneWidget,
        );
        expect(find.byType(CargaLedgerTile), findsOneWidget);

        // Navega por todas as 4 abas sem exceção/overflow
        for (final aba in const ['Radar', 'Histórico', 'Fiado', 'Viagem']) {
          await tester.tap(find.text(aba).last);
          await tester.pumpAndSettle();
          expect(tester.takeException(), isNull);
        }
      },
    );

    testWidgets(
      'suporta modo noturno via Ajustes, persiste preferência e navega nas 4 abas sem overflow',
      (WidgetTester tester) async {
        _configurarViewport390x844(tester);

        final local = await LocalStore.getInstance();
        final store = CargaStore(localStore: local);
        await store.init();

        await tester.pumpWidget(CargaApp(store: store));
        await tester.pumpAndSettle();

        expect(store.themeMode, ThemeMode.system);

        await tester.tap(find.byKey(const Key('appbar_config_button')));
        await tester.pumpAndSettle();

        await tester.tap(find.byKey(const Key('config_theme_dark')));
        await tester.pumpAndSettle();

        expect(store.themeMode, ThemeMode.dark);
        expect(local.loadThemeMode(), 'dark');

        await tester.tap(find.byTooltip('Fechar configurações'));
        await tester.pumpAndSettle();

        final theme = Theme.of(tester.element(find.byType(Scaffold).first));
        expect(theme.brightness, Brightness.dark);
        expect(theme.scaffoldBackgroundColor, CargaPalette.dark.ground);
        expect(CargaColors.of(tester.element(find.byType(Scaffold).first)).paper,
            CargaPalette.dark.paper);

        for (final aba in const ['Radar', 'Histórico', 'Fiado', 'Viagem']) {
          await tester.tap(find.text(aba).last);
          await tester.pumpAndSettle();
          expect(tester.takeException(), isNull);
        }
      },
    );

    testWidgets(
      'modo sistema acompanha Brightness.dark do dispositivo automaticamente',
      (WidgetTester tester) async {
        _configurarViewport390x844(tester);
        tester.platformDispatcher.platformBrightnessTestValue = Brightness.dark;
        addTearDown(tester.platformDispatcher.clearPlatformBrightnessTestValue);

        final local = await LocalStore.getInstance();
        final store = CargaStore(localStore: local);
        await store.init();

        await tester.pumpWidget(CargaApp(store: store));
        await tester.pumpAndSettle();

        final theme = Theme.of(tester.element(find.byType(Scaffold).first));
        expect(theme.brightness, Brightness.dark);
        expect(theme.scaffoldBackgroundColor, CargaPalette.dark.ground);
        expect(tester.takeException(), isNull);
      },
    );
  });
}
