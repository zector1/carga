/// Ponto de entrada e navegação principal do Carga App.
library;

import 'package:carga_app/state/carga_store.dart';
import 'package:carga_app/ui/config_sheet.dart';
import 'package:carga_app/ui/fiado_screen.dart';
import 'package:carga_app/ui/historico_screen.dart';
import 'package:carga_app/ui/painel_viagem_screen.dart';
import 'package:carga_app/ui/radar_screen.dart';
import 'package:carga_app/ui/theme.dart';
import 'package:carga_app/ui/widgets.dart';
import 'package:material_ui/material_ui.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  runApp(const CargaApp());
}

/// Aplicação principal do Carga com suporte a [CargaStore] injetável para testes.
class CargaApp extends StatefulWidget {
  final CargaStore? store;

  const CargaApp({super.key, this.store});

  @override
  State<CargaApp> createState() => _CargaAppState();
}

class _CargaAppState extends State<CargaApp> {
  late final CargaStore _store;
  late final bool _ownsStore;
  int _tabIndex = 0;

  @override
  void initState() {
    super.initState();
    _ownsStore = widget.store == null;
    _store = widget.store ?? CargaStore();
    if (!_store.initialized) {
      _store.init();
    }
  }

  @override
  void dispose() {
    if (_ownsStore) {
      _store.dispose();
    }
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Carga',
      debugShowCheckedModeBanner: false,
      theme: buildCargaTheme(),
      home: _CargaShell(
        store: _store,
        tabIndex: _tabIndex,
        onTabSelected: (index) {
          setState(() {
            _tabIndex = index;
          });
        },
      ),
    );
  }
}

class _CargaShell extends StatelessWidget {
  final CargaStore store;
  final int tabIndex;
  final ValueChanged<int> onTabSelected;

  const _CargaShell({
    required this.store,
    required this.tabIndex,
    required this.onTabSelected,
  });

  static const _titulos = [
    'Viagem',
    'Radar',
    'Histórico',
    'Fiado',
  ];

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: store,
      builder: (context, _) {
        final StatusPill statusBadge;
        if (!store.isApiConfigured) {
          statusBadge = StatusPill.neutral('Não configurado');
        } else if (store.isOffline) {
          statusBadge = StatusPill.warning('Offline');
        } else {
          statusBadge = StatusPill.positive('Online');
        }

        return Scaffold(
          appBar: AppBar(
            title: Text(_titulos[tabIndex]),
            actions: [
              Padding(
                padding: const EdgeInsets.only(right: 4),
                child: statusBadge,
              ),
              IconButton(
                key: const Key('appbar_config_button'),
                onPressed: () => showConfigSheet(context, store),
                tooltip: 'Configurações',
                icon: const Icon(Icons.settings_outlined),
              ),
              const SizedBox(width: 4),
            ],
          ),
          body: IndexedStack(
            index: tabIndex,
            children: [
              PainelViagemScreen(
                store: store,
                onGoToRadar: () => onTabSelected(1),
                onGoToFiado: () => onTabSelected(3),
                onOpenConfig: () => showConfigSheet(context, store),
              ),
              RadarScreen(
                store: store,
                onCompraFechada: () => onTabSelected(0),
              ),
              HistoricoScreen(store: store),
              FiadoScreen(store: store),
            ],
          ),
          bottomNavigationBar: Container(
            decoration: const BoxDecoration(
              border: Border(
                top: BorderSide(color: CargaColors.border, width: 1),
              ),
            ),
            child: NavigationBar(
              selectedIndex: tabIndex,
              onDestinationSelected: onTabSelected,
              destinations: const [
                NavigationDestination(
                  icon: Icon(Icons.local_shipping_outlined),
                  selectedIcon: Icon(Icons.local_shipping),
                  label: 'Viagem',
                ),
                NavigationDestination(
                  icon: Icon(Icons.calculate_outlined),
                  selectedIcon: Icon(Icons.calculate),
                  label: 'Radar',
                ),
                NavigationDestination(
                  icon: Icon(Icons.history_outlined),
                  selectedIcon: Icon(Icons.history),
                  label: 'Histórico',
                ),
                NavigationDestination(
                  icon: Icon(Icons.receipt_long_outlined),
                  selectedIcon: Icon(Icons.receipt_long),
                  label: 'Fiado',
                ),
              ],
            ),
          ),
        );
      },
    );
  }
}
