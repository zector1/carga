/// Aba 1: Painel da viagem aberta com métricas e lançamentos confirmados.
library;

import 'package:carga_app/data/api_models.dart';
import 'package:carga_app/domain/domain.dart';
import 'package:carga_app/state/carga_store.dart';
import 'package:material_ui/material_ui.dart';

import 'theme.dart';
import 'widgets.dart';

/// Painel operacional da viagem atualmente aberta.
class PainelViagemScreen extends StatelessWidget {
  final CargaStore store;
  final VoidCallback onGoToRadar;
  final VoidCallback onGoToFiado;
  final VoidCallback onOpenConfig;

  const PainelViagemScreen({
    super.key,
    required this.store,
    required this.onGoToRadar,
    required this.onGoToFiado,
    required this.onOpenConfig,
  });

  @override
  Widget build(BuildContext context) {
    final payload = store.viagemAtual;
    final temViagem = payload != null && payload.temViagemAberta;

    return RefreshIndicator(
      color: CargaColors.primary,
      backgroundColor: CargaColors.background,
      onRefresh: () async {
        await store.sincronizarTudo();
      },
      child: ListView(
        physics: const AlwaysScrollableScrollPhysics(),
        padding: const EdgeInsets.fromLTRB(16, 16, 16, 24),
        children: [
          SyncStatusStrip(
            store: store,
            onSync: () => store.sincronizarTudo(),
            onOpenConfig: onOpenConfig,
          ),
          const SizedBox(height: 16),
          if (!temViagem)
            _PainelSemViagemCard(
              onAbrirViagem: () => _abrirModalViagem(context),
              onGoToRadar: onGoToRadar,
            )
          else ...[
            _ViagemHeaderCard(
              payload: payload,
              onGoToFiado: onGoToFiado,
            ),
            const SizedBox(height: 14),
            if (payload.metricas != null) ...[
              _MetricasGrid(
                metricas: payload.metricas!,
                unidade: payload.viagem?.unidade,
              ),
              const SizedBox(height: 20),
            ],
            _LancamentosSection(
              lancamentos: payload.lancamentos,
              unidade: payload.viagem?.unidade,
            ),
          ],
        ],
      ),
    );
  }

  Future<void> _abrirModalViagem(BuildContext context) async {
    final abriu = await showModalBottomSheet<bool>(
      context: context,
      isScrollControlled: true,
      backgroundColor: CargaColors.background,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(18)),
        side: BorderSide(color: CargaColors.border),
      ),
      builder: (_) => _AbrirViagemSheet(
        store: store,
        onOpenConfig: onOpenConfig,
      ),
    );
    if (abriu == true && context.mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Viagem aberta com sucesso.'),
        ),
      );
    }
  }
}

class _PainelSemViagemCard extends StatelessWidget {
  final VoidCallback onAbrirViagem;
  final VoidCallback onGoToRadar;

  const _PainelSemViagemCard({
    required this.onAbrirViagem,
    required this.onGoToRadar,
  });

  @override
  Widget build(BuildContext context) {
    return CargaCard(
      backgroundColor: CargaColors.surfaceSubtle,
      padding: const EdgeInsets.all(20),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Container(
            width: 44,
            height: 44,
            decoration: BoxDecoration(
              color: CargaColors.accentSoft,
              borderRadius: BorderRadius.circular(10),
              border: Border.all(color: CargaColors.positiveBorder),
            ),
            child: const Icon(
              Icons.local_shipping_outlined,
              color: CargaColors.primary,
              size: 22,
            ),
          ),
          const SizedBox(height: 14),
          const Text(
            'Nenhuma viagem aberta no momento',
            style: CargaTextStyles.sectionTitle,
          ),
          const SizedBox(height: 6),
          const Text(
            'Abra uma viagem para acompanhar gastos e lançamentos desde a saída, ou simule uma compra no Radar.',
            style: CargaTextStyles.bodyMuted,
          ),
          const SizedBox(height: 16),
          SizedBox(
            width: double.infinity,
            child: FilledButton(
              key: const Key('painel_abrir_viagem_button'),
              onPressed: onAbrirViagem,
              child: const Text('Abrir viagem'),
            ),
          ),
          const SizedBox(height: 10),
          SizedBox(
            width: double.infinity,
            child: OutlinedButton(
              onPressed: onGoToRadar,
              child: const Text('Simular compra no Radar'),
            ),
          ),
        ],
      ),
    );
  }
}

class _AbrirViagemSheet extends StatefulWidget {
  final CargaStore store;
  final VoidCallback onOpenConfig;

  const _AbrirViagemSheet({
    required this.store,
    required this.onOpenConfig,
  });

  @override
  State<_AbrirViagemSheet> createState() => _AbrirViagemSheetState();
}

class _AbrirViagemSheetState extends State<_AbrirViagemSheet> {
  final _origemController = TextEditingController();
  final _produtoController = TextEditingController();
  final _unidadeController = TextEditingController();

  bool _enviando = false;
  String? _erroModal;

  @override
  void dispose() {
    _origemController.dispose();
    _produtoController.dispose();
    _unidadeController.dispose();
    super.dispose();
  }

  Future<void> _confirmarAbertura() async {
    final origem = _origemController.text.trim();
    if (origem.isEmpty) {
      setState(() {
        _erroModal = 'Informe a origem ou rota da viagem.';
      });
      return;
    }

    setState(() {
      _enviando = true;
      _erroModal = null;
    });

    final resp = await widget.store.abrirViagem(
      input: AbrirViagemInput(
        origem: origem,
        produto: _produtoController.text.trim().isEmpty
            ? null
            : _produtoController.text.trim(),
        unidade: _unidadeController.text.trim().isEmpty
            ? null
            : _unidadeController.text.trim(),
      ),
    );

    if (!mounted) return;
    if (resp == null) {
      setState(() {
        _enviando = false;
        _erroModal =
            widget.store.erroSync ?? 'Não foi possível abrir a viagem.';
      });
      return;
    }

    Navigator.of(context).pop(true);
  }

  @override
  Widget build(BuildContext context) {
    final bottomInset = MediaQuery.of(context).viewInsets.bottom;
    final configured = widget.store.isApiConfigured;

    return Padding(
      padding: EdgeInsets.fromLTRB(20, 20, 20, bottomInset + 24),
      child: SingleChildScrollView(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                const Expanded(
                  child: Text(
                    'Abrir nova viagem',
                    style: CargaTextStyles.pageTitle,
                  ),
                ),
                IconButton(
                  onPressed: _enviando ? null : () => Navigator.of(context).pop(),
                  icon: const Icon(Icons.close),
                  tooltip: 'Fechar',
                ),
              ],
            ),
            const SizedBox(height: 6),
            const Text(
              'Informe a rota para começar a registrar despesas, compras e vendas desta viagem.',
              style: CargaTextStyles.bodyMuted,
            ),
            const SizedBox(height: 16),
            TextField(
              key: const Key('abrir_viagem_origem_field'),
              controller: _origemController,
              textCapitalization: TextCapitalization.sentences,
              decoration: const InputDecoration(
                labelText: 'Origem ou rota',
                hintText: 'Ex.: CEASA Caruaru',
              ),
            ),
            const SizedBox(height: 12),
            Row(
              children: [
                Expanded(
                  flex: 3,
                  child: TextField(
                    key: const Key('abrir_viagem_produto_field'),
                    controller: _produtoController,
                    textCapitalization: TextCapitalization.sentences,
                    decoration: const InputDecoration(
                      labelText: 'Produto (opcional)',
                      hintText: 'Ex.: Tomate',
                    ),
                  ),
                ),
                const SizedBox(width: 10),
                Expanded(
                  flex: 2,
                  child: TextField(
                    key: const Key('abrir_viagem_unidade_field'),
                    controller: _unidadeController,
                    decoration: const InputDecoration(
                      labelText: 'Unidade',
                      hintText: 'cx, kg, un',
                    ),
                  ),
                ),
              ],
            ),
            if (!configured) ...[
              const SizedBox(height: 12),
              Container(
                width: double.infinity,
                padding: const EdgeInsets.all(12),
                decoration: BoxDecoration(
                  color: CargaColors.warningBg,
                  borderRadius: BorderRadius.circular(10),
                  border: Border.all(color: CargaColors.warningBorder),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text(
                      'Servidor não configurado. Configure a URL e o token da API para abrir a viagem.',
                      style: CargaTextStyles.bodyMuted,
                    ),
                    const SizedBox(height: 8),
                    OutlinedButton(
                      onPressed: () {
                        Navigator.of(context).pop(false);
                        widget.onOpenConfig();
                      },
                      child: const Text('Configurar servidor'),
                    ),
                  ],
                ),
              ),
            ],
            if (_erroModal != null) ...[
              const SizedBox(height: 12),
              Container(
                width: double.infinity,
                padding: const EdgeInsets.all(12),
                decoration: BoxDecoration(
                  color: CargaColors.dangerBg,
                  borderRadius: BorderRadius.circular(10),
                  border: Border.all(color: CargaColors.dangerBorder),
                ),
                child: Text(
                  _erroModal!,
                  style: CargaTextStyles.body.copyWith(
                    color: CargaColors.danger,
                  ),
                ),
              ),
            ],
            const SizedBox(height: 18),
            SizedBox(
              width: double.infinity,
              child: FilledButton(
                key: const Key('abrir_viagem_confirmar_button'),
                onPressed: _enviando ? null : _confirmarAbertura,
                child: _enviando
                    ? const SizedBox(
                        width: 20,
                        height: 20,
                        child: CircularProgressIndicator(
                          strokeWidth: 2.2,
                          color: Colors.white,
                        ),
                      )
                    : const Text('Abrir viagem'),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _ViagemHeaderCard extends StatelessWidget {
  final ViagemAtualPayload payload;
  final VoidCallback onGoToFiado;

  const _ViagemHeaderCard({
    required this.payload,
    required this.onGoToFiado,
  });

  @override
  Widget build(BuildContext context) {
    final viagem = payload.viagem!;
    final produtoLabel = [
      if (viagem.produto != null && viagem.produto!.trim().isNotEmpty)
        viagem.produto!.trim(),
      if (viagem.unidade != null && viagem.unidade!.trim().isNotEmpty)
        '(${viagem.unidade!.trim()})',
    ].join(' ');

    return CargaCard(
      backgroundColor: CargaColors.surfaceSoft,
      borderColor: CargaColors.positiveBorder,
      padding: const EdgeInsets.all(16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      viagem.origem.isNotEmpty ? viagem.origem : 'Viagem atual',
                      style: CargaTextStyles.pageTitle,
                    ),
                    const SizedBox(height: 4),
                    Wrap(
                      spacing: 12,
                      runSpacing: 4,
                      children: [
                        if (produtoLabel.isNotEmpty)
                          Text(
                            produtoLabel,
                            style: CargaTextStyles.body.copyWith(
                              fontWeight: FontWeight.w500,
                              color: CargaColors.primary,
                            ),
                          ),
                        Text(
                          viagem.data,
                          style: CargaTextStyles.tabular(
                            CargaTextStyles.bodyMuted,
                          ),
                        ),
                      ],
                    ),
                  ],
                ),
              ),
              const SizedBox(width: 12),
              StatusPill.positive(
                viagem.status == viagemAberta ? 'Aberta' : 'Encerrada',
              ),
            ],
          ),
          const SizedBox(height: 14),
          const Divider(),
          const SizedBox(height: 6),
          InkWell(
            onTap: onGoToFiado,
            borderRadius: BorderRadius.circular(8),
            child: ConstrainedBox(
              constraints: const BoxConstraints(minHeight: 48),
              child: Padding(
                padding: const EdgeInsets.symmetric(horizontal: 4, vertical: 6),
                child: Row(
                  children: [
                    const Icon(
                      Icons.receipt_long_outlined,
                      size: 18,
                      color: CargaColors.primary,
                    ),
                    const SizedBox(width: 8),
                    const Expanded(
                      child: Text(
                        'Fiado total em aberto',
                        style: CargaTextStyles.body,
                      ),
                    ),
                    Text(
                      formatarBrlCentavos(payload.fiadoTotalEmAbertoCentavos),
                      style: CargaTextStyles.metricSmall.copyWith(
                        color: payload.fiadoTotalEmAbertoCentavos > 0
                            ? CargaColors.warning
                            : CargaColors.primary,
                      ),
                    ),
                    const SizedBox(width: 4),
                    const Icon(
                      Icons.chevron_right,
                      size: 20,
                      color: CargaColors.inkMuted,
                    ),
                  ],
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _MetricasGrid extends StatelessWidget {
  final MetricasViagem metricas;
  final String? unidade;

  const _MetricasGrid({
    required this.metricas,
    this.unidade,
  });

  @override
  Widget build(BuildContext context) {
    final resumo = metricas.resumo;
    final custosTotais =
        resumo.totalComprasCentavos + resumo.totalGastosCentavos;
    final unidadeLabel =
        (unidade != null && unidade!.trim().isNotEmpty) ? ' ${unidade!.trim()}' : ' un.';

    final quebraResumo = [
      'Compra ${metricas.qtdComprada}',
      'Venda ${metricas.qtdVendida}',
      if (metricas.qtdPerdida > 0) 'Perda ${metricas.qtdPerdida}',
    ].join(' / ');

    return Column(
      children: [
        Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Expanded(
              child: MetricTile(
                label: 'Estoque restante',
                value: '${resumo.estoque}$unidadeLabel',
                helper: quebraResumo,
              ),
            ),
            const SizedBox(width: 10),
            Expanded(
              child: MetricTile(
                label: 'Lucro / Saldo líquido',
                value: formatarBrlCentavos(resumo.lucroCentavos),
                valueColor: resumo.lucroCentavos >= 0
                    ? CargaColors.positive
                    : CargaColors.danger,
                helper: metricas.custoMedioUnitCentavos > 0
                    ? 'Custo médio ${formatarBrlCentavos(metricas.custoMedioUnitCentavos)}'
                    : null,
              ),
            ),
          ],
        ),
        const SizedBox(height: 10),
        Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Expanded(
              child: MetricTile(
                label: 'Receita vs Custos',
                value: formatarBrlCentavos(resumo.totalVendasCentavos),
                helper: 'Custos ${formatarBrlCentavos(custosTotais)}',
              ),
            ),
            const SizedBox(width: 10),
            Expanded(
              child: MetricTile(
                label: 'Recebido vs Fiado',
                value:
                    formatarBrlCentavos(metricas.totalRecebidoVendasCentavos),
                valueColor: CargaColors.positive,
                helper:
                    'Fiado ${formatarBrlCentavos(metricas.totalFiadoVendasCentavos)}',
              ),
            ),
          ],
        ),
      ],
    );
  }
}

class _LancamentosSection extends StatelessWidget {
  final List<LancamentoViagemItem> lancamentos;
  final String? unidade;

  const _LancamentosSection({
    required this.lancamentos,
    this.unidade,
  });

  @override
  Widget build(BuildContext context) {
    final confirmados =
        lancamentos.where((item) => item.status == confirmado).toList()
          ..sort((a, b) => a.createdAt.compareTo(b.createdAt));

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          children: [
            const Expanded(
              child: Text(
                'Lançamentos confirmados',
                style: CargaTextStyles.sectionTitle,
              ),
            ),
            Text(
              '${confirmados.length}',
              style: CargaTextStyles.tabular(CargaTextStyles.bodyMuted),
            ),
          ],
        ),
        const SizedBox(height: 10),
        if (confirmados.isEmpty)
          const CargaCard(
            backgroundColor: CargaColors.surfaceSubtle,
            child: Text(
              'Nenhum lançamento confirmado nesta viagem até o momento.',
              style: CargaTextStyles.bodyMuted,
            ),
          )
        else
          CargaCard(
            padding: EdgeInsets.zero,
            child: ListView.separated(
              shrinkWrap: true,
              physics: const NeverScrollableScrollPhysics(),
              itemCount: confirmados.length,
              separatorBuilder: (_, _) => const Divider(),
              itemBuilder: (context, index) => _LancamentoTile(
                item: confirmados[index],
                unidade: unidade,
              ),
            ),
          ),
      ],
    );
  }
}

class _LancamentoTile extends StatelessWidget {
  final LancamentoViagemItem item;
  final String? unidade;

  const _LancamentoTile({
    required this.item,
    this.unidade,
  });

  @override
  Widget build(BuildContext context) {
    final (titulo, icone, corValor) = switch (item.tipo) {
      TipoLancamentoViagem.compra => (
          'Compra',
          Icons.shopping_bag_outlined,
          CargaColors.ink,
        ),
      TipoLancamentoViagem.venda => (
          'Venda',
          Icons.point_of_sale_outlined,
          CargaColors.positive,
        ),
      TipoLancamentoViagem.gasto => (
          'Gasto',
          Icons.local_gas_station_outlined,
          CargaColors.ink,
        ),
      TipoLancamentoViagem.perda => (
          'Perda',
          Icons.warning_amber_outlined,
          CargaColors.danger,
        ),
      TipoLancamentoViagem.pagamento => (
          'Pagamento',
          Icons.payments_outlined,
          CargaColors.positive,
        ),
    };

    final detalhes = <String>[];
    if (item.parceiroNome != null && item.parceiroNome!.trim().isNotEmpty) {
      detalhes.add(item.parceiroNome!.trim());
    }
    if (item.categoria != null && item.categoria!.trim().isNotEmpty) {
      detalhes.add(item.categoria!.trim());
    }
    if (item.motivo != null && item.motivo!.trim().isNotEmpty) {
      detalhes.add(item.motivo!.trim());
    }
    if (item.quantidade != null) {
      final un =
          (unidade != null && unidade!.trim().isNotEmpty) ? ' ${unidade!.trim()}' : ' un.';
      if (item.precoUnitCentavos != null) {
        detalhes.add(
          '${item.quantidade}$un x ${formatarBrlCentavos(item.precoUnitCentavos!)}',
        );
      } else {
        detalhes.add('${item.quantidade}$un');
      }
    }

    final valor = item.valorEfetivoCentavos;
    final valorText = item.tipo == TipoLancamentoViagem.perda && valor == 0
        ? '${item.quantidade ?? 0} un.'
        : formatarBrlCentavos(valor);

    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Container(
            width: 36,
            height: 36,
            decoration: BoxDecoration(
              color: CargaColors.surfaceSubtle,
              borderRadius: BorderRadius.circular(8),
              border: Border.all(color: CargaColors.border),
            ),
            child: Icon(icone, size: 18, color: CargaColors.primary),
          ),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(titulo, style: CargaTextStyles.cardTitle),
                if (detalhes.isNotEmpty) ...[
                  const SizedBox(height: 2),
                  Text(
                    detalhes.join(' — '),
                    style: CargaTextStyles.tabular(CargaTextStyles.bodyMuted),
                  ),
                ],
              ],
            ),
          ),
          const SizedBox(width: 12),
          Text(
            valorText,
            style: CargaTextStyles.metricSmall.copyWith(color: corValor),
          ),
        ],
      ),
    );
  }
}
