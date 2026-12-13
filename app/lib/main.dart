/// Ponto de entrada e navegação principal do Carga App.
library;

import 'package:carga_app/state/carga_store.dart';
import 'package:carga_app/ui/carga_icons.dart';
import 'package:carga_app/ui/config_sheet.dart';
import 'package:carga_app/ui/fiado_screen.dart';
import 'package:carga_app/ui/historico_screen.dart';
import 'package:carga_app/ui/painel_viagem_screen.dart';
import 'package:carga_app/ui/radar_screen.dart';
import 'package:carga_app/ui/theme.dart';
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
    return ListenableBuilder(
      listenable: _store,
      builder: (context, _) {
        return MaterialApp(
          title: 'Carga',
          debugShowCheckedModeBanner: false,
          theme: buildCargaTheme(),
          darkTheme: buildCargaDarkTheme(),
          themeMode: _store.themeMode,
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
      },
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

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: store,
      builder: (context, _) {
        final c = CargaColors.of(context);
        return Scaffold(
          appBar: AppBar(
            titleSpacing: 16,
            title: const CargaBrandMark(key: Key('appbar_brand_mark')),
            actions: [
              Padding(
                padding: const EdgeInsets.only(right: 8),
                child: InkWell(
                  key: const Key('appbar_config_button'),
                  onTap: () => showConfigSheet(context, store),
                  borderRadius: BorderRadius.circular(CargaRadii.sm),
                  child: ConstrainedBox(
                    constraints: const BoxConstraints(minWidth: 48, minHeight: 48),
                    child: Padding(
                      padding: const EdgeInsets.symmetric(horizontal: 10),
                      child: Row(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          CargaIcon(
                            name: CargaIconName.menu,
                            size: 20,
                            color: c.ink,
                          ),
                          const SizedBox(width: 6),
                          Text(
                            'Ajustes',
                            style: TextStyle(
                              fontFamily: CargaTextStyles.fontText,
                              fontSize: 12,
                              fontWeight: FontWeight.w700,
                              color: c.ink,
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
                ),
              ),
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
          bottomNavigationBar: _CargaBottomNav(
            selectedIndex: tabIndex,
            onDestinationSelected: onTabSelected,
          ),
        );
      },
    );
  }
}

class _CargaBottomNav extends StatelessWidget {
  final int selectedIndex;
  final ValueChanged<int> onDestinationSelected;

  const _CargaBottomNav({
    required this.selectedIndex,
    required this.onDestinationSelected,
  });

  static const _items = [
    (label: 'Viagem', icon: CargaIconName.truck),
    (label: 'Radar', icon: CargaIconName.scale),
    (label: 'Histórico', icon: CargaIconName.history),
    (label: 'Fiado', icon: CargaIconName.note),
  ];

  @override
  Widget build(BuildContext context) {
    final c = CargaColors.of(context);
    return DecoratedBox(
      decoration: BoxDecoration(
        color: c.paper,
        border: Border(
          top: BorderSide(color: c.barBorder, width: 1),
        ),
      ),
      child: SafeArea(
        top: false,
        child: SizedBox(
          height: 62,
          child: Row(
            children: [
              for (var i = 0; i < _items.length; i++)
                Expanded(
                  child: _BottomNavButton(
                    label: _items[i].label,
                    icon: _items[i].icon,
                    selected: selectedIndex == i,
                    onTap: () => onDestinationSelected(i),
                  ),
                ),
            ],
          ),
        ),
      ),
    );
  }
}

class _BottomNavButton extends StatelessWidget {
  final String label;
  final CargaIconName icon;
  final bool selected;
  final VoidCallback onTap;

  const _BottomNavButton({
    required this.label,
    required this.icon,
    required this.selected,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    final c = CargaColors.of(context);
    final fg = selected ? c.ink : c.inkMuted;
    return Material(
      color: Colors.transparent,
      child: InkWell(
        onTap: onTap,
        child: Stack(
          alignment: Alignment.topCenter,
          children: [
            Container(
              width: 34,
              height: 3,
              color: selected ? c.accent : Colors.transparent,
            ),
            Center(
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  CargaIcon(name: icon, size: 22, color: fg),
                  const SizedBox(height: 3),
                  Text(
                    label,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: TextStyle(
                      fontFamily: CargaTextStyles.fontText,
                      fontSize: 10.5,
                      fontWeight: FontWeight.w700,
                      color: fg,
                    ),
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}
