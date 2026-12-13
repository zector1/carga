/// Aba 3: Histórico de viagens, compras e vendas com busca, filtros e totais.
library;

import 'package:carga_app/data/api_models.dart';
import 'package:carga_app/domain/domain.dart';
import 'package:carga_app/state/carga_store.dart';
import 'package:material_ui/material_ui.dart';

import 'carga_icons.dart';
import 'theme.dart';
import 'widgets.dart';

enum _AbaHistorico { viagens, compras, vendas }

enum _FiltroPeriodo { todos, hoje, ultimos7Dias, ultimos30Dias, esteMes }

extension on _FiltroPeriodo {
  String get rotuloCurto => switch (this) {
        _FiltroPeriodo.todos => 'Período',
        _FiltroPeriodo.hoje => 'Hoje',
        _FiltroPeriodo.ultimos7Dias => '7 dias',
        _FiltroPeriodo.ultimos30Dias => '30 dias',
        _FiltroPeriodo.esteMes => 'Este mês',
      };

  String get rotuloCompleto => switch (this) {
        _FiltroPeriodo.todos => 'Todos os períodos',
        _FiltroPeriodo.hoje => 'Hoje',
        _FiltroPeriodo.ultimos7Dias => 'Últimos 7 dias',
        _FiltroPeriodo.ultimos30Dias => 'Últimos 30 dias',
        _FiltroPeriodo.esteMes => 'Este mês',
      };
}

class _EntradaHistorico {
  final LancamentoViagemItem lancamento;
  final Viagem? viagem;
  final DateTime? dataLocal;
  final String dataLabel;

  const _EntradaHistorico({
    required this.lancamento,
    required this.viagem,
    required this.dataLocal,
    required this.dataLabel,
  });

  String get viagemId =>
      lancamento.viagemId.isNotEmpty ? lancamento.viagemId : (viagem?.id ?? '');

  String get viagemOrigem {
    final origem = viagem?.origem.trim() ?? '';
    return origem.isNotEmpty ? origem : 'Viagem';
  }

  String? get viagemUnidade => normalizarUnidade(viagem?.unidade);
}

DateTime? _parseDataLocal(String? iso, String? fallbackDataViagem) {
  if (iso != null && iso.trim().isNotEmpty) {
    final parsed = DateTime.tryParse(iso.trim());
    if (parsed != null) {
      final local = parsed.toLocal();
      return DateTime(local.year, local.month, local.day);
    }
  }
  if (fallbackDataViagem != null && fallbackDataViagem.trim().isNotEmpty) {
    final parsed = DateTime.tryParse(fallbackDataViagem.trim());
    if (parsed != null) {
      return DateTime(parsed.year, parsed.month, parsed.day);
    }
  }
  return null;
}

String _formatarDataBr(DateTime? data, String? fallback) {
  if (data == null) {
    return (fallback != null && fallback.trim().isNotEmpty)
        ? fallback.trim()
        : 'Sem data';
  }
  final dd = data.day.toString().padLeft(2, '0');
  final mm = data.month.toString().padLeft(2, '0');
  return '$dd/$mm/${data.year}';
}

bool _passaNoPeriodo(DateTime? data, _FiltroPeriodo periodo, DateTime agora) {
  if (periodo == _FiltroPeriodo.todos) return true;
  if (data == null) return false;
  final hoje = DateTime(agora.year, agora.month, agora.day);
  return switch (periodo) {
    _FiltroPeriodo.todos => true,
    _FiltroPeriodo.hoje =>
      data.year == hoje.year &&
          data.month == hoje.month &&
          data.day == hoje.day,
    _FiltroPeriodo.ultimos7Dias =>
      !data.isBefore(hoje.subtract(const Duration(days: 6))),
    _FiltroPeriodo.ultimos30Dias =>
      !data.isBefore(hoje.subtract(const Duration(days: 29))),
    _FiltroPeriodo.esteMes =>
      data.year == hoje.year && data.month == hoje.month,
  };
}

/// Tela de histórico com sub-abas Viagens, Compras e Vendas.
class HistoricoScreen extends StatefulWidget {
  final CargaStore store;

  const HistoricoScreen({
    super.key,
    required this.store,
  });

  @override
  State<HistoricoScreen> createState() => _HistoricoScreenState();
}

class _HistoricoScreenState extends State<HistoricoScreen> {
  final _buscaController = TextEditingController();

  _AbaHistorico _abaAtual = _AbaHistorico.viagens;
  _FiltroPeriodo _periodo = _FiltroPeriodo.todos;
  String? _viagemFiltroId;
  String _termoBusca = '';

  @override
  void dispose() {
    _buscaController.dispose();
    super.dispose();
  }

  bool get _temFiltroAtivo =>
      _termoBusca.trim().isNotEmpty ||
      _periodo != _FiltroPeriodo.todos ||
      _viagemFiltroId != null;

  void _limparFiltros() {
    _buscaController.clear();
    setState(() {
      _termoBusca = '';
      _periodo = _FiltroPeriodo.todos;
      _viagemFiltroId = null;
    });
  }

  void _abrirDetalhe(BuildContext context, ViagemHistoricoItem item) {
    showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      builder: (context) => _DetalheViagemSheet(item: item),
    );
  }

  Future<void> _abrirFiltroPeriodo(BuildContext context) async {
    final selecionado = await showModalBottomSheet<_FiltroPeriodo>(
      context: context,
      builder: (context) => _SelecionarPeriodoSheet(atual: _periodo),
    );
    if (selecionado != null && mounted) {
      setState(() {
        _periodo = selecionado;
      });
    }
  }

  Future<void> _abrirFiltroViagem(
    BuildContext context,
    List<Viagem> viagensDisponiveis,
  ) async {
    final selecionado = await showModalBottomSheet<String>(
      context: context,
      builder: (context) => _SelecionarViagemSheet(
        viagens: viagensDisponiveis,
        atualId: _viagemFiltroId,
      ),
    );
    if (selecionado != null && mounted) {
      setState(() {
        _viagemFiltroId = selecionado.isEmpty ? null : selecionado;
      });
    }
  }

  List<Viagem> _coletarViagensParaFiltro() {
    final porId = <String, Viagem>{};
    for (final item in widget.store.historicoViagens) {
      final id = item.viagem.id;
      if (id != null && id.isNotEmpty) {
        porId[id] = item.viagem;
      }
    }
    final atual = widget.store.viagemAtual?.viagem;
    if (atual != null && atual.id != null && atual.id!.isNotEmpty) {
      porId.putIfAbsent(atual.id!, () => atual);
    }
    return porId.values.toList();
  }

  List<_EntradaHistorico> _coletarEntradas(TipoLancamentoViagem tipo) {
    final viagensPorId = <String, Viagem>{};
    final entradasPorId = <String, _EntradaHistorico>{};

    for (final item in widget.store.historicoViagens) {
      final vId = item.viagem.id ?? '';
      if (vId.isNotEmpty) {
        viagensPorId[vId] = item.viagem;
      }
      for (final lanc in item.lancamentos) {
        if (lanc.status != confirmado || lanc.tipo != tipo) continue;
        if (tipo == TipoLancamentoViagem.compra &&
            lanc.origem == origemLancamentoTransferencia) {
          continue;
        }
        final dataLocal = _parseDataLocal(lanc.createdAt, item.viagem.data);
        entradasPorId[lanc.id] = _EntradaHistorico(
          lancamento: lanc,
          viagem: item.viagem,
          dataLocal: dataLocal,
          dataLabel: _formatarDataBr(dataLocal, item.viagem.data),
        );
      }
    }

    final viagemAtualPayload = widget.store.viagemAtual;
    if (viagemAtualPayload != null) {
      final vAtual = viagemAtualPayload.viagem;
      if (vAtual != null && vAtual.id != null && vAtual.id!.isNotEmpty) {
        viagensPorId.putIfAbsent(vAtual.id!, () => vAtual);
      }
      for (final lanc in viagemAtualPayload.lancamentos) {
        if (lanc.status != confirmado || lanc.tipo != tipo) continue;
        if (tipo == TipoLancamentoViagem.compra &&
            lanc.origem == origemLancamentoTransferencia) {
          continue;
        }
        if (entradasPorId.containsKey(lanc.id)) continue;
        final keyViagem =
            lanc.viagemId.isNotEmpty ? lanc.viagemId : (vAtual?.id ?? '');
        final viagemRef = viagensPorId[keyViagem] ?? vAtual;
        final dataLocal = _parseDataLocal(lanc.createdAt, viagemRef?.data);
        entradasPorId[lanc.id] = _EntradaHistorico(
          lancamento: lanc,
          viagem: viagemRef,
          dataLocal: dataLocal,
          dataLabel: _formatarDataBr(dataLocal, viagemRef?.data),
        );
      }
    }

    final lista = entradasPorId.values.toList()
      ..sort((a, b) {
        final cmpCreated = b.lancamento.createdAt.compareTo(
          a.lancamento.createdAt,
        );
        if (cmpCreated != 0) return cmpCreated;
        final da = a.dataLocal;
        final db = b.dataLocal;
        if (da != null && db != null) {
          final cmpData = db.compareTo(da);
          if (cmpData != 0) return cmpData;
        }
        return b.lancamento.id.compareTo(a.lancamento.id);
      });
    return lista;
  }

  bool _casaBusca(String termoNormalizado, Iterable<String?> campos) {
    if (termoNormalizado.isEmpty) return true;
    for (final campo in campos) {
      if (campo == null || campo.trim().isEmpty) continue;
      if (normalizarNome(campo).contains(termoNormalizado)) {
        return true;
      }
    }
    return false;
  }

  @override
  Widget build(BuildContext context) {
    final c = CargaColors.of(context);
    final t = CargaTextStyles.of(context);
    final agora = DateTime.now();
    final termoNorm = normalizarNome(_termoBusca);
    final viagensFiltro = _coletarViagensParaFiltro();
    final viagemFiltroSelecionada = _viagemFiltroId == null
        ? null
        : viagensFiltro.where((v) => v.id == _viagemFiltroId).firstOrNull;

    final todasViagens = widget.store.historicoViagens;
    final viagensFiltradas = todasViagens.where((item) {
      if (_viagemFiltroId != null && item.viagem.id != _viagemFiltroId) {
        return false;
      }
      final dataViagem = _parseDataLocal(null, item.viagem.data);
      if (!_passaNoPeriodo(dataViagem, _periodo, agora)) {
        return false;
      }
      if (termoNorm.isEmpty) return true;
      final parceirosNaViagem = item.lancamentos
          .map((l) => l.parceiroNome)
          .where((n) => n != null && n.trim().isNotEmpty);
      return _casaBusca(termoNorm, [
        item.viagem.origem,
        item.viagem.produto,
        ...parceirosNaViagem,
      ]);
    }).toList();

    final todasCompras = _coletarEntradas(TipoLancamentoViagem.compra);
    final comprasFiltradas = todasCompras.where((e) {
      if (_viagemFiltroId != null && e.viagemId != _viagemFiltroId) {
        return false;
      }
      if (!_passaNoPeriodo(e.dataLocal, _periodo, agora)) {
        return false;
      }
      return _casaBusca(termoNorm, [
        e.lancamento.parceiroNome,
        e.viagem?.origem,
        e.viagem?.produto,
      ]);
    }).toList();

    final todasVendas = _coletarEntradas(TipoLancamentoViagem.venda);
    final vendasFiltradas = todasVendas.where((e) {
      if (_viagemFiltroId != null && e.viagemId != _viagemFiltroId) {
        return false;
      }
      if (!_passaNoPeriodo(e.dataLocal, _periodo, agora)) {
        return false;
      }
      return _casaBusca(termoNorm, [
        e.lancamento.parceiroNome,
        e.viagem?.origem,
        e.viagem?.produto,
      ]);
    }).toList();

    final hintBusca = switch (_abaAtual) {
      _AbaHistorico.viagens => 'Buscar viagem, produto ou parceiro',
      _AbaHistorico.compras => 'Buscar por fornecedor',
      _AbaHistorico.vendas => 'Buscar por cliente',
    };

    return RefreshIndicator(
      color: c.ink,
      backgroundColor: c.paper,
      onRefresh: () async {
        await Future.wait([
          widget.store.atualizarHistorico(),
          widget.store.atualizarViagemAtual(),
        ]);
      },
      child: ListView(
        physics: const AlwaysScrollableScrollPhysics(),
        padding: const EdgeInsets.fromLTRB(16, 14, 16, 24),
        children: [
          Text('CADERNO', style: t.eyebrow),
          const SizedBox(height: 2),
          Text('Histórico', style: t.pageTitle),
          const SizedBox(height: 12),
          _HistoricoSegmentedTabs(
            atual: _abaAtual,
            onChanged: (nova) => setState(() => _abaAtual = nova),
          ),
          const SizedBox(height: 12),
          TextField(
            key: const Key('historico_busca_field'),
            controller: _buscaController,
            onChanged: (valor) => setState(() => _termoBusca = valor),
            textInputAction: TextInputAction.search,
            decoration: InputDecoration(
              hintText: hintBusca,
              prefixIcon: SizedBox(
                width: 44,
                height: 44,
                child: Center(
                  child: CargaIcon(
                    name: CargaIconName.search,
                    size: 19,
                    color: c.inkMuted,
                  ),
                ),
              ),
              prefixIconConstraints: const BoxConstraints(
                minWidth: 44,
                minHeight: 44,
              ),
              suffixIcon: _termoBusca.isNotEmpty
                  ? IconButton(
                      key: const Key('historico_busca_limpar'),
                      onPressed: () {
                        _buscaController.clear();
                        setState(() => _termoBusca = '');
                      },
                      icon: CargaIcon(
                        name: CargaIconName.close,
                        size: 16,
                        color: c.inkMuted,
                      ),
                      tooltip: 'Limpar busca',
                    )
                  : null,
              contentPadding: const EdgeInsets.symmetric(
                horizontal: 12,
                vertical: 12,
              ),
            ),
          ),
          const SizedBox(height: 10),
          Wrap(
            spacing: 8,
            runSpacing: 8,
            crossAxisAlignment: WrapCrossAlignment.center,
            children: [
              _FiltroChipButton(
                key: const Key('historico_filtro_periodo'),
                icon: CargaIconName.filter,
                label: _periodo.rotuloCurto,
                ativo: _periodo != _FiltroPeriodo.todos,
                onTap: () => _abrirFiltroPeriodo(context),
              ),
              _FiltroChipButton(
                key: const Key('historico_filtro_viagem'),
                icon: CargaIconName.truck,
                label: viagemFiltroSelecionada != null
                    ? (viagemFiltroSelecionada.origem.isNotEmpty
                        ? viagemFiltroSelecionada.origem
                        : 'Viagem')
                    : 'Viagem',
                ativo: _viagemFiltroId != null,
                onTap: () => _abrirFiltroViagem(context, viagensFiltro),
              ),
              if (_temFiltroAtivo)
                TextButton(
                  key: const Key('historico_limpar_filtros'),
                  onPressed: _limparFiltros,
                  style: TextButton.styleFrom(
                    minimumSize: const Size(48, 38),
                    padding: const EdgeInsets.symmetric(
                      horizontal: 10,
                      vertical: 6,
                    ),
                  ),
                  child: const Text('Limpar'),
                ),
            ],
          ),
          const SizedBox(height: 12),
          _buildLinhaTotais(
            context,
            viagensFiltradas: viagensFiltradas,
            comprasFiltradas: comprasFiltradas,
            vendasFiltradas: vendasFiltradas,
          ),
          const SizedBox(height: 12),
          switch (_abaAtual) {
            _AbaHistorico.viagens => _buildListaViagens(
                context,
                viagensFiltradas,
                todasViagens.isEmpty,
              ),
            _AbaHistorico.compras => _buildListaEntradas(
                entradas: comprasFiltradas,
                semDadosOriginais: todasCompras.isEmpty,
                isVenda: false,
              ),
            _AbaHistorico.vendas => _buildListaEntradas(
                entradas: vendasFiltradas,
                semDadosOriginais: todasVendas.isEmpty,
                isVenda: true,
              ),
          },
        ],
      ),
    );
  }

  Widget _buildLinhaTotais(
    BuildContext context, {
    required List<ViagemHistoricoItem> viagensFiltradas,
    required List<_EntradaHistorico> comprasFiltradas,
    required List<_EntradaHistorico> vendasFiltradas,
  }) {
    final c = CargaColors.of(context);
    switch (_abaAtual) {
      case _AbaHistorico.viagens:
        var totalLucro = 0;
        var totalInvestido = 0;
        var totalVendas = 0;
        for (final item in viagensFiltradas) {
          totalLucro += item.resumo.lucroCentavos;
          totalInvestido +=
              item.resumo.totalComprasCentavos +
              item.resumo.totalGastosCentavos;
          totalVendas += item.resumo.totalVendasCentavos;
        }
        final todasAbertas =
            viagensFiltradas.isNotEmpty &&
            viagensFiltradas.every(
              (item) => item.viagem.status == viagemAberta,
            );
        final algumaAberta = viagensFiltradas.any(
          (item) => item.viagem.status == viagemAberta,
        );
        final qtd = viagensFiltradas.length;
        final rotulo = qtd == 1 ? '1 viagem' : '$qtd viagens';

        if (viagensFiltradas.isEmpty) {
          return _TotaisStrip(
            textoPrincipal: '$rotulo · Lucro R\$ 0,00',
            corValor: c.ink,
          );
        }
        if (todasAbertas && totalLucro < 0) {
          return _TotaisStrip(
            textoPrincipal:
                '$rotulo · Investido ${formatarBrlCentavos(totalInvestido)}',
            corValor: c.ink,
            detalheDireita: totalVendas > 0
                ? 'Vendas ${formatarBrlCentavos(totalVendas)}'
                : null,
            corDetalheDireita: c.positive,
          );
        }
        if (totalLucro >= 0) {
          return _TotaisStrip(
            textoPrincipal: '$rotulo · Lucro ${formatarBrlCentavos(totalLucro)}',
            corValor: c.positive,
          );
        }
        if (algumaAberta) {
          return _TotaisStrip(
            textoPrincipal: '$rotulo · Saldo ${formatarBrlCentavos(totalLucro)}',
            corValor: c.ink,
          );
        }
        return _TotaisStrip(
          textoPrincipal:
              '$rotulo · Prejuízo ${formatarBrlCentavos(-totalLucro)}',
          corValor: c.danger,
        );
      case _AbaHistorico.compras:
        final totalCompras = comprasFiltradas.fold<int>(
          0,
          (acc, e) => acc + e.lancamento.valorEfetivoCentavos,
        );
        final qtd = comprasFiltradas.length;
        final rotulo = qtd == 1 ? '1 compra' : '$qtd compras';
        return _TotaisStrip(
          textoPrincipal: '$rotulo · ${formatarBrlCentavos(totalCompras)}',
        );
      case _AbaHistorico.vendas:
        var totalVendas = 0;
        var totalFiado = 0;
        for (final e in vendasFiltradas) {
          final total = e.lancamento.valorEfetivoCentavos;
          final pago = e.lancamento.valorPagoCentavos ?? 0;
          totalVendas += total;
          if (total > pago) {
            totalFiado += total - pago;
          }
        }
        final qtd = vendasFiltradas.length;
        final rotulo = qtd == 1 ? '1 venda' : '$qtd vendas';
        return _TotaisStrip(
          textoPrincipal: '$rotulo · ${formatarBrlCentavos(totalVendas)}',
          detalheDireita: totalFiado > 0
              ? 'Fiado ${formatarBrlCentavos(totalFiado)}'
              : null,
          corDetalheDireita: c.warning,
        );
    }
  }

  Widget _buildListaViagens(
    BuildContext context,
    List<ViagemHistoricoItem> viagens,
    bool semDadosOriginais,
  ) {
    if (viagens.isEmpty) {
      return EmptyStatePanel(
        cargaIcon: CargaIconName.history,
        title: semDadosOriginais
            ? 'Nenhuma viagem no histórico'
            : 'Nenhuma viagem encontrada',
        description: semDadosOriginais
            ? 'As viagens fechadas e em andamento aparecem aqui assim que sincronizadas com o servidor.'
            : 'Ajuste a busca ou os filtros para ver outras viagens.',
        actionLabel: semDadosOriginais
            ? (widget.store.isApiConfigured ? 'Atualizar histórico' : null)
            : 'Limpar filtros',
        onAction: semDadosOriginais
            ? (widget.store.isApiConfigured
                ? () => widget.store.atualizarHistorico()
                : null)
            : _limparFiltros,
      );
    }

    return ListView.separated(
      shrinkWrap: true,
      physics: const NeverScrollableScrollPhysics(),
      itemCount: viagens.length,
      separatorBuilder: (_, _) => const SizedBox(height: 12),
      itemBuilder: (context, index) {
        final item = viagens[index];
        return _ViagemHistoricoCard(
          item: item,
          onTap: () => _abrirDetalhe(context, item),
        );
      },
    );
  }

  Widget _buildListaEntradas({
    required List<_EntradaHistorico> entradas,
    required bool semDadosOriginais,
    required bool isVenda,
  }) {
    if (entradas.isEmpty) {
      final nomePlural = isVenda ? 'vendas' : 'compras';
      final nomeSingular = isVenda ? 'venda' : 'compra';
      return EmptyStatePanel(
        cargaIcon: isVenda ? CargaIconName.tag : CargaIconName.packagePlus,
        title: semDadosOriginais
            ? 'Nenhuma $nomeSingular registrada'
            : 'Nenhuma $nomeSingular encontrada',
        description: semDadosOriginais
            ? 'As $nomePlural confirmadas das suas viagens aparecerão aqui agrupadas por data.'
            : 'Ajuste a busca ou os filtros para ver outras $nomePlural.',
        actionLabel: semDadosOriginais
            ? (widget.store.isApiConfigured ? 'Atualizar histórico' : null)
            : 'Limpar filtros',
        onAction: semDadosOriginais
            ? (widget.store.isApiConfigured
                ? () => widget.store.atualizarHistorico()
                : null)
            : _limparFiltros,
      );
    }

    // Agrupa mantendo ordem decrescente de data
    final grupos = <String, List<_EntradaHistorico>>{};
    for (final entrada in entradas) {
      grupos.putIfAbsent(entrada.dataLabel, () => []).add(entrada);
    }
    final datasOrdenadas = grupos.keys.toList();

    return ListView.separated(
      shrinkWrap: true,
      physics: const NeverScrollableScrollPhysics(),
      itemCount: datasOrdenadas.length,
      separatorBuilder: (_, _) => const SizedBox(height: 14),
      itemBuilder: (context, idx) {
        final t = CargaTextStyles.of(context);
        final dataLabel = datasOrdenadas[idx];
        final itensDia = grupos[dataLabel]!;
        final subtotalDia = itensDia.fold<int>(
          0,
          (acc, e) => acc + e.lancamento.valorEfetivoCentavos,
        );
        return Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            CargaSectionLabel(
              label: dataLabel,
              action: Text(
                formatarBrlCentavos(subtotalDia),
                style: t.metricSmall,
              ),
            ),
            const SizedBox(height: 4),
            ListView.separated(
              shrinkWrap: true,
              physics: const NeverScrollableScrollPhysics(),
              itemCount: itensDia.length,
              separatorBuilder: (_, _) => const SizedBox(height: 7),
              itemBuilder: (context, itemIdx) => isVenda
                  ? _VendaHistoricoTile(entrada: itensDia[itemIdx])
                  : _CompraHistoricoTile(entrada: itensDia[itemIdx]),
            ),
          ],
        );
      },
    );
  }
}

class _HistoricoSegmentedTabs extends StatelessWidget {
  final _AbaHistorico atual;
  final ValueChanged<_AbaHistorico> onChanged;

  const _HistoricoSegmentedTabs({
    required this.atual,
    required this.onChanged,
  });

  @override
  Widget build(BuildContext context) {
    final c = CargaColors.of(context);
    return DecoratedBox(
      decoration: BoxDecoration(
        border: Border(
          bottom: BorderSide(color: c.border, width: 1),
        ),
      ),
      child: Row(
        children: [
          _SegmentoItem(
            key: const Key('historico_tab_viagens'),
            label: 'Viagens',
            selecionado: atual == _AbaHistorico.viagens,
            onTap: () => onChanged(_AbaHistorico.viagens),
          ),
          _SegmentoItem(
            key: const Key('historico_tab_compras'),
            label: 'Compras',
            selecionado: atual == _AbaHistorico.compras,
            onTap: () => onChanged(_AbaHistorico.compras),
          ),
          _SegmentoItem(
            key: const Key('historico_tab_vendas'),
            label: 'Vendas',
            selecionado: atual == _AbaHistorico.vendas,
            onTap: () => onChanged(_AbaHistorico.vendas),
          ),
        ],
      ),
    );
  }
}

class _SegmentoItem extends StatelessWidget {
  final String label;
  final bool selecionado;
  final VoidCallback onTap;

  const _SegmentoItem({
    super.key,
    required this.label,
    required this.selecionado,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    final c = CargaColors.of(context);
    return Expanded(
      child: Material(
        color: Colors.transparent,
        child: InkWell(
          onTap: onTap,
          child: Container(
            constraints: const BoxConstraints(minHeight: 48),
            alignment: Alignment.center,
            decoration: BoxDecoration(
              border: Border(
                bottom: BorderSide(
                  color: selecionado ? c.ink : Colors.transparent,
                  width: 3,
                ),
              ),
            ),
            child: Text(
              label,
              style: TextStyle(
                fontFamily: CargaTextStyles.fontText,
                fontSize: 13.5,
                fontWeight: selecionado ? FontWeight.w700 : FontWeight.w600,
                color: selecionado ? c.ink : c.inkMuted,
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class _FiltroChipButton extends StatelessWidget {
  final CargaIconName icon;
  final String label;
  final bool ativo;
  final VoidCallback onTap;

  const _FiltroChipButton({
    super.key,
    required this.icon,
    required this.label,
    required this.ativo,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    final c = CargaColors.of(context);
    final fg = ativo ? c.paper : c.ink;
    final iconColor = ativo ? c.paper : c.inkMuted;

    return Material(
      color: ativo ? c.ink : c.paper,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(CargaRadii.sm),
        side: BorderSide(
          color: ativo ? c.ink : c.inputBorder,
          width: 1,
        ),
      ),
      clipBehavior: Clip.antiAlias,
      child: InkWell(
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 11, vertical: 8),
          child: Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              CargaIcon(
                name: icon,
                size: 15,
                color: iconColor,
              ),
              const SizedBox(width: 6),
              ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 160),
                child: Text(
                  label,
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: TextStyle(
                    fontFamily: CargaTextStyles.fontText,
                    fontSize: 13,
                    fontWeight: ativo ? FontWeight.w700 : FontWeight.w600,
                    color: fg,
                  ),
                ),
              ),
              const SizedBox(width: 2),
              Icon(
                Icons.keyboard_arrow_down,
                size: 16,
                color: iconColor,
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _TotaisStrip extends StatelessWidget {
  final String textoPrincipal;
  final Color? corValor;
  final String? detalheDireita;
  final Color? corDetalheDireita;

  const _TotaisStrip({
    required this.textoPrincipal,
    this.corValor,
    this.detalheDireita,
    this.corDetalheDireita,
  });

  @override
  Widget build(BuildContext context) {
    final c = CargaColors.of(context);
    final t = CargaTextStyles.of(context);
    return Column(
      key: const Key('historico_totais_bar'),
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Padding(
          padding: const EdgeInsets.only(top: 2, bottom: 10),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.baseline,
            textBaseline: TextBaseline.alphabetic,
            children: [
              Expanded(
                child: Text(
                  textoPrincipal,
                  style: CargaTextStyles.tabular(
                    t.metricSmall,
                  ).copyWith(
                    fontFamily: CargaTextStyles.fontNumber,
                    fontSize: 18,
                    fontWeight: FontWeight.w700,
                    color: corValor ?? c.ink,
                  ),
                ),
              ),
              if (detalheDireita != null) ...[
                const SizedBox(width: 8),
                Text(
                  detalheDireita!,
                  style: CargaTextStyles.tabular(
                    t.metricSmall,
                  ).copyWith(
                    fontFamily: CargaTextStyles.fontNumber,
                    fontSize: 16,
                    fontWeight: FontWeight.w700,
                    color: corDetalheDireita ?? c.inkMuted,
                  ),
                ),
              ],
            ],
          ),
        ),
        const ReceiptRule(),
      ],
    );
  }
}

class _CompraHistoricoTile extends StatelessWidget {
  final _EntradaHistorico entrada;

  const _CompraHistoricoTile({required this.entrada});

  @override
  Widget build(BuildContext context) {
    final c = CargaColors.of(context);
    final item = entrada.lancamento;
    final parceiro = (item.parceiroNome ?? '').trim();
    final titulo = parceiro.isNotEmpty ? parceiro : 'Fornecedor não informado';
    final un = entrada.viagemUnidade != null ? ' ${entrada.viagemUnidade}' : ' un.';

    final qtdPreco = item.quantidade != null && item.precoUnitCentavos != null
        ? '${item.quantidade}$un × ${formatarBrlCentavos(item.precoUnitCentavos!)}'
        : item.quantidade != null
            ? '${item.quantidade}$un'
            : '';

    return CargaLedgerTile(
      type: CargaLedgerType.compra,
      title: titulo,
      meta: qtdPreco.isNotEmpty ? qtdPreco : null,
      secondaryMeta: entrada.viagemOrigem,
      value: formatarBrlCentavos(item.valorEfetivoCentavos),
      valueColor: c.ink,
    );
  }
}

class _VendaHistoricoTile extends StatelessWidget {
  final _EntradaHistorico entrada;

  const _VendaHistoricoTile({required this.entrada});

  @override
  Widget build(BuildContext context) {
    final c = CargaColors.of(context);
    final item = entrada.lancamento;
    final cliente = (item.parceiroNome ?? '').trim();
    final titulo = cliente.isNotEmpty ? cliente : 'Cliente não informado';
    final un = entrada.viagemUnidade != null ? ' ${entrada.viagemUnidade}' : ' un.';

    final total = item.valorEfetivoCentavos;
    final pago = item.valorPagoCentavos ?? 0;
    final restante = total - pago;
    final paga = total == 0 || restante <= 0;

    final Widget badgeStatus;
    if (paga) {
      badgeStatus = CargaStamp.green('PAGO');
    } else if (pago == 0) {
      badgeStatus = CargaStamp.amber('FIADO');
    } else {
      badgeStatus = CargaStamp.amber('PARCIAL');
    }

    final qtdPreco = item.quantidade != null && item.precoUnitCentavos != null
        ? '${item.quantidade}$un × ${formatarBrlCentavos(item.precoUnitCentavos!)}'
        : item.quantidade != null
            ? '${item.quantidade}$un'
            : '';

    final secondaryMeta = restante > 0 && pago > 0
        ? '${entrada.viagemOrigem} · Fiado ${formatarBrlCentavos(restante)}'
        : entrada.viagemOrigem;

    return CargaLedgerTile(
      type: paga ? CargaLedgerType.venda : CargaLedgerType.fiado,
      title: titulo,
      meta: qtdPreco.isNotEmpty ? qtdPreco : null,
      secondaryMeta: secondaryMeta,
      value: formatarBrlCentavos(total),
      valueColor: c.positive,
      trailingBadge: badgeStatus,
    );
  }
}

class _SelecionarPeriodoSheet extends StatelessWidget {
  final _FiltroPeriodo atual;

  const _SelecionarPeriodoSheet({required this.atual});

  @override
  Widget build(BuildContext context) {
    final c = CargaColors.of(context);
    final t = CargaTextStyles.of(context);
    final opcoes = _FiltroPeriodo.values;
    return SafeArea(
      child: Padding(
        padding: const EdgeInsets.fromLTRB(20, 16, 20, 20),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text('FILTRO', style: t.eyebrow),
                      const SizedBox(height: 2),
                      Text(
                        'Filtrar por período',
                        style: t.sectionTitle,
                      ),
                    ],
                  ),
                ),
                IconButton(
                  onPressed: () => Navigator.of(context).pop(),
                  tooltip: 'Fechar',
                  icon: CargaIcon(
                    name: CargaIconName.close,
                    size: 18,
                    color: c.ink,
                  ),
                ),
              ],
            ),
            const SizedBox(height: 10),
            const ReceiptRule(),
            const SizedBox(height: 12),
            CargaCard(
              backgroundColor: c.paper,
              borderColor: c.borderSoft,
              padding: EdgeInsets.zero,
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  for (var i = 0; i < opcoes.length; i++) ...[
                    if (i > 0)
                      Padding(
                        padding: const EdgeInsets.symmetric(horizontal: 12),
                        child: ReceiptRule(color: c.borderSoft),
                      ),
                    ListTile(
                      contentPadding: const EdgeInsets.symmetric(
                        horizontal: 14,
                        vertical: 2,
                      ),
                      title: Text(
                        opcoes[i].rotuloCompleto,
                        style: t.body.copyWith(
                          fontWeight: opcoes[i] == atual
                              ? FontWeight.w700
                              : FontWeight.w500,
                        ),
                      ),
                      trailing: opcoes[i] == atual
                          ? CargaIcon(
                              name: CargaIconName.check,
                              size: 18,
                              color: c.positive,
                            )
                          : null,
                      onTap: () => Navigator.of(context).pop(opcoes[i]),
                    ),
                  ],
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _SelecionarViagemSheet extends StatelessWidget {
  final List<Viagem> viagens;
  final String? atualId;

  const _SelecionarViagemSheet({
    required this.viagens,
    required this.atualId,
  });

  @override
  Widget build(BuildContext context) {
    final c = CargaColors.of(context);
    final t = CargaTextStyles.of(context);
    final maxHeight = MediaQuery.sizeOf(context).height * 0.65;
    final viagensValidas =
        viagens.where((v) => v.id != null && v.id!.isNotEmpty).toList();

    return SafeArea(
      child: ConstrainedBox(
        constraints: BoxConstraints(maxHeight: maxHeight),
        child: Padding(
          padding: const EdgeInsets.fromLTRB(20, 16, 20, 20),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text('FILTRO', style: t.eyebrow),
                        const SizedBox(height: 2),
                        Text(
                          'Filtrar por viagem',
                          style: t.sectionTitle,
                        ),
                      ],
                    ),
                  ),
                  IconButton(
                    onPressed: () => Navigator.of(context).pop(),
                    tooltip: 'Fechar',
                    icon: CargaIcon(
                      name: CargaIconName.close,
                      size: 18,
                      color: c.ink,
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 10),
              const ReceiptRule(),
              const SizedBox(height: 12),
              Flexible(
                child: CargaCard(
                  backgroundColor: c.paper,
                  borderColor: c.borderSoft,
                  padding: EdgeInsets.zero,
                  child: ListView(
                    shrinkWrap: true,
                    children: [
                      ListTile(
                        contentPadding: const EdgeInsets.symmetric(
                          horizontal: 14,
                          vertical: 2,
                        ),
                        title: Text(
                          'Todas as viagens',
                          style: t.body.copyWith(
                            fontWeight: atualId == null
                                ? FontWeight.w700
                                : FontWeight.w500,
                          ),
                        ),
                        trailing: atualId == null
                            ? CargaIcon(
                                name: CargaIconName.check,
                                size: 18,
                                color: c.positive,
                              )
                            : null,
                        onTap: () => Navigator.of(context).pop(''),
                      ),
                      for (final v in viagensValidas) ...[
                        Padding(
                          padding: const EdgeInsets.symmetric(horizontal: 12),
                          child: ReceiptRule(color: c.borderSoft),
                        ),
                        ListTile(
                          contentPadding: const EdgeInsets.symmetric(
                            horizontal: 14,
                            vertical: 2,
                          ),
                          title: Text(
                            v.origem.isNotEmpty ? v.origem : 'Viagem',
                            style: t.body.copyWith(
                              fontWeight: atualId == v.id
                                  ? FontWeight.w700
                                  : FontWeight.w500,
                            ),
                          ),
                          subtitle: Text(
                            [
                              if (v.produto != null &&
                                  v.produto!.trim().isNotEmpty)
                                v.produto!.trim(),
                              v.data,
                            ].join(' · '),
                            style: CargaTextStyles.tabular(
                              t.bodyMuted,
                            ),
                          ),
                          trailing: atualId == v.id
                              ? CargaIcon(
                                  name: CargaIconName.check,
                                  size: 18,
                                  color: c.positive,
                                )
                              : null,
                          onTap: () => Navigator.of(context).pop(v.id),
                        ),
                      ],
                    ],
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _ViagemHistoricoCard extends StatelessWidget {
  final ViagemHistoricoItem item;
  final VoidCallback onTap;

  const _ViagemHistoricoCard({
    required this.item,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    final c = CargaColors.of(context);
    final t = CargaTextStyles.of(context);
    final viagem = item.viagem;
    final resumo = item.resumo;
    final metricas = item.metricas;
    final aberta = viagem.status == viagemAberta;
    final resultadoUi = descreverResultadoViagem(
      statusViagem: viagem.status,
      resumo: resumo,
      palette: c,
    );
    final unidadeLimpa = normalizarUnidade(viagem.unidade);
    final un = unidadeLimpa != null ? ' $unidadeLimpa' : ' un.';
    final produtoTexto = [
      if (viagem.produto != null && viagem.produto!.trim().isNotEmpty)
        viagem.produto!.trim(),
      if (unidadeLimpa != null) '($unidadeLimpa)',
    ].join(' ');

    return CargaCard(
      backgroundColor: c.paper,
      borderColor: c.borderSoft,
      onTap: onTap,
      padding: const EdgeInsets.all(14),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            crossAxisAlignment: CrossAxisAlignment.center,
            children: [
              Container(
                width: 38,
                height: 38,
                decoration: BoxDecoration(
                  shape: BoxShape.circle,
                  color: c.paper,
                  border: Border.all(
                    color: c.hairlineInk,
                    width: 1,
                  ),
                ),
                child: Center(
                  child: CargaIcon(
                    name: CargaIconName.truck,
                    size: 20,
                    color: c.ink,
                  ),
                ),
              ),
              const SizedBox(width: 10),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      viagem.origem.isNotEmpty ? viagem.origem : 'Viagem',
                      style: t.cardTitle,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                    ),
                    const SizedBox(height: 2),
                    Wrap(
                      spacing: 8,
                      runSpacing: 2,
                      children: [
                        if (produtoTexto.isNotEmpty)
                          Text(
                            produtoTexto,
                            style: t.bodyMuted,
                          ),
                        Text(
                          viagem.data,
                          style: CargaTextStyles.tabular(
                            t.bodyMuted,
                          ),
                        ),
                      ],
                    ),
                  ],
                ),
              ),
              const SizedBox(width: 8),
              CargaStamp(
                label: aberta ? 'ABERTA' : 'ENCERRADA',
                tone: aberta ? CargaStampTone.green : CargaStampTone.gray,
              ),
            ],
          ),
          const SizedBox(height: 12),
          const ReceiptRule(),
          const SizedBox(height: 10),
          Row(
            children: [
              Expanded(
                child: _MiniStat(
                  label: 'Comprada',
                  value: '${metricas.qtdComprada}$un',
                ),
              ),
              Expanded(
                child: _MiniStat(
                  label: 'Vendida',
                  value: '${metricas.qtdVendida}$un',
                ),
              ),
              Expanded(
                child: _MiniStat(
                  label: 'Sobra',
                  value: '${resumo.estoque}$un',
                ),
              ),
            ],
          ),
          const SizedBox(height: 10),
          ReceiptRule(color: c.borderSoft),
          const SizedBox(height: 10),
          Row(
            crossAxisAlignment: CrossAxisAlignment.center,
            children: [
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      resultadoUi.rotulo,
                      style: t.bodyMuted.copyWith(
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                    if (resultadoUi.subtitulo != null &&
                        resultadoUi.subtitulo!.isNotEmpty) ...[
                      const SizedBox(height: 2),
                      Text(
                        resultadoUi.subtitulo!,
                        style: CargaTextStyles.tabular(
                          t.label,
                        ).copyWith(fontSize: 11.5),
                      ),
                    ],
                  ],
                ),
              ),
              const SizedBox(width: 8),
              Text(
                resultadoUi.valorFormatado,
                style: t.metricMedium.copyWith(
                  color: resultadoUi.corTexto,
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }
}

class _MiniStat extends StatelessWidget {
  final String label;
  final String value;

  const _MiniStat({
    required this.label,
    required this.value,
  });

  @override
  Widget build(BuildContext context) {
    final t = CargaTextStyles.of(context);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(label, style: t.label),
        const SizedBox(height: 2),
        Text(value, style: t.metricSmall),
      ],
    );
  }
}

class _DetalheViagemSheet extends StatelessWidget {
  final ViagemHistoricoItem item;

  const _DetalheViagemSheet({required this.item});

  @override
  Widget build(BuildContext context) {
    final c = CargaColors.of(context);
    final t = CargaTextStyles.of(context);
    final viagem = item.viagem;
    final resumo = item.resumo;
    final metricas = item.metricas;
    final aberta = viagem.status == viagemAberta;
    final unidadeLimpa = normalizarUnidade(viagem.unidade);
    final un = unidadeLimpa != null ? ' $unidadeLimpa' : ' un.';
    final resultadoUi = descreverResultadoViagem(
      statusViagem: viagem.status,
      resumo: resumo,
      palette: c,
    );
    final bottomInset = MediaQuery.viewPaddingOf(context).bottom;
    final maxSheetHeight = MediaQuery.sizeOf(context).height * 0.86;

    return SafeArea(
      child: ConstrainedBox(
        constraints: BoxConstraints(maxHeight: maxSheetHeight),
        child: Padding(
          padding: EdgeInsets.fromLTRB(20, 18, 20, 20 + bottomInset),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            mainAxisSize: MainAxisSize.min,
            children: [
              Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          'DETALHE DA VIAGEM',
                          style: t.eyebrow,
                        ),
                        const SizedBox(height: 2),
                        Text(
                          viagem.origem.isNotEmpty
                              ? viagem.origem
                              : 'Detalhe da viagem',
                          style: t.pageTitle,
                        ),
                        const SizedBox(height: 4),
                        Text(
                          [
                            if (viagem.produto != null &&
                                viagem.produto!.trim().isNotEmpty)
                              viagem.produto!.trim(),
                            viagem.data,
                          ].join(' — '),
                          style: CargaTextStyles.tabular(
                            t.bodyMuted,
                          ),
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(width: 8),
                  Column(
                    crossAxisAlignment: CrossAxisAlignment.end,
                    children: [
                      IconButton(
                        onPressed: () => Navigator.of(context).pop(),
                        tooltip: 'Fechar',
                        visualDensity: VisualDensity.compact,
                        icon: CargaIcon(
                          name: CargaIconName.close,
                          size: 18,
                          color: c.ink,
                        ),
                      ),
                      CargaStamp(
                        label: aberta ? 'ABERTA' : 'ENCERRADA',
                        tone: aberta
                            ? CargaStampTone.green
                            : CargaStampTone.gray,
                      ),
                    ],
                  ),
                ],
              ),
              const SizedBox(height: 12),
              const ReceiptRule(),
              const SizedBox(height: 14),
              Flexible(
                child: SingleChildScrollView(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        'Resumo financeiro',
                        style: t.sectionTitle,
                      ),
                      const SizedBox(height: 8),
                      CargaCard(
                        backgroundColor: c.paper,
                        borderColor: c.borderSoft,
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            KeyValueRow(
                              label: 'Total em compras',
                              value: formatarBrlCentavos(
                                resumo.totalComprasCentavos,
                              ),
                            ),
                            KeyValueRow(
                              label: 'Total em vendas',
                              value: formatarBrlCentavos(
                                resumo.totalVendasCentavos,
                              ),
                            ),
                            KeyValueRow(
                              label: 'Gastos operacionais',
                              value: formatarBrlCentavos(
                                resumo.totalGastosCentavos,
                              ),
                            ),
                            const Padding(
                              padding: EdgeInsets.symmetric(vertical: 6),
                              child: ReceiptRule(),
                            ),
                            KeyValueRow(
                              label: resultadoUi.rotulo,
                              value: resultadoUi.valorFormatado,
                              valueColor: resultadoUi.corTexto,
                              valueWeight: FontWeight.w800,
                            ),
                            if (resultadoUi.subtitulo != null &&
                                resultadoUi.subtitulo!.isNotEmpty) ...[
                              const SizedBox(height: 2),
                              Text(
                                resultadoUi.subtitulo!,
                                style: CargaTextStyles.tabular(
                                  t.label,
                                ),
                              ),
                            ],
                          ],
                        ),
                      ),
                      const SizedBox(height: 16),
                      Text(
                        'Movimentação e recebimentos',
                        style: t.sectionTitle,
                      ),
                      const SizedBox(height: 8),
                      CargaCard(
                        backgroundColor: c.paper,
                        borderColor: c.borderSoft,
                        child: Column(
                          children: [
                            KeyValueRow(
                              label: 'Quantidade comprada',
                              value: '${metricas.qtdComprada}$un',
                            ),
                            KeyValueRow(
                              label: 'Quantidade vendida',
                              value: '${metricas.qtdVendida}$un',
                            ),
                            KeyValueRow(
                              label: 'Perdas registradas',
                              value: '${metricas.qtdPerdida}$un',
                            ),
                            KeyValueRow(
                              label: 'Estoque restante',
                              value: '${resumo.estoque}$un',
                            ),
                            const Padding(
                              padding: EdgeInsets.symmetric(vertical: 6),
                              child: ReceiptRule(),
                            ),
                            KeyValueRow(
                              label: 'Recebido nas vendas',
                              value: formatarBrlCentavos(
                                metricas.totalRecebidoVendasCentavos,
                              ),
                              valueColor: c.positive,
                            ),
                            KeyValueRow(
                              label: 'Fiado gerado nas vendas',
                              value: formatarBrlCentavos(
                                metricas.totalFiadoVendasCentavos,
                              ),
                              valueColor: metricas.totalFiadoVendasCentavos > 0
                                  ? c.warning
                                  : c.ink,
                            ),
                            KeyValueRow(
                              label: 'Custo médio unitário',
                              value: formatarBrlCentavos(
                                metricas.custoMedioUnitCentavos,
                              ),
                            ),
                            if (metricas.precoEmpateRestanteCentavos != null)
                              KeyValueRow(
                                label: 'Preço mínimo do restante',
                                value: formatarBrlCentavos(
                                  metricas.precoEmpateRestanteCentavos!,
                                ),
                              ),
                          ],
                        ),
                      ),
                    ],
                  ),
                ),
              ),
              const SizedBox(height: 16),
              SizedBox(
                width: double.infinity,
                child: OutlinedButton(
                  onPressed: () => Navigator.of(context).pop(),
                  child: const Text('Fechar'),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
