/// Aba 3: Histórico de viagens com resumo e detalhamento sob demanda.
library;

import 'package:carga_app/data/api_models.dart';
import 'package:carga_app/domain/domain.dart';
import 'package:carga_app/state/carga_store.dart';
import 'package:material_ui/material_ui.dart';

import 'theme.dart';
import 'widgets.dart';

/// Lista de viagens registradas e detalhamento completo de métricas.
class HistoricoScreen extends StatelessWidget {
  final CargaStore store;

  const HistoricoScreen({
    super.key,
    required this.store,
  });

  void _abrirDetalhe(BuildContext context, ViagemHistoricoItem item) {
    showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      builder: (context) => _DetalheViagemSheet(item: item),
    );
  }

  @override
  Widget build(BuildContext context) {
    final viagens = store.historicoViagens;

    return RefreshIndicator(
      color: CargaColors.primary,
      backgroundColor: CargaColors.background,
      onRefresh: () async {
        await store.atualizarHistorico();
      },
      child: ListView(
        physics: const AlwaysScrollableScrollPhysics(),
        padding: const EdgeInsets.fromLTRB(16, 16, 16, 24),
        children: [
          if (viagens.isEmpty)
            EmptyStatePanel(
              icon: Icons.history_outlined,
              title: 'Nenhuma viagem no histórico',
              description:
                  'As viagens fechadas e em andamento aparecem aqui assim que sincronizadas com o servidor.',
              actionLabel: store.isApiConfigured ? 'Atualizar histórico' : null,
              onAction:
                  store.isApiConfigured ? () => store.atualizarHistorico() : null,
            )
          else
            ListView.separated(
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
            ),
        ],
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
    final viagem = item.viagem;
    final resumo = item.resumo;
    final metricas = item.metricas;
    final aberta = viagem.status == viagemAberta;
    final produtoTexto = [
      if (viagem.produto != null && viagem.produto!.trim().isNotEmpty)
        viagem.produto!.trim(),
      if (viagem.unidade != null && viagem.unidade!.trim().isNotEmpty)
        '(${viagem.unidade!.trim()})',
    ].join(' ');

    return CargaCard(
      onTap: onTap,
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
                      viagem.origem.isNotEmpty ? viagem.origem : 'Viagem',
                      style: CargaTextStyles.sectionTitle,
                    ),
                    const SizedBox(height: 4),
                    Wrap(
                      spacing: 10,
                      runSpacing: 2,
                      children: [
                        if (produtoTexto.isNotEmpty)
                          Text(
                            produtoTexto,
                            style: CargaTextStyles.bodyMuted.copyWith(
                              color: CargaColors.primary,
                              fontWeight: FontWeight.w500,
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
              const SizedBox(width: 10),
              aberta
                  ? StatusPill.positive('Aberta')
                  : StatusPill.neutral('Encerrada'),
            ],
          ),
          const SizedBox(height: 14),
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
            decoration: BoxDecoration(
              color: CargaColors.surfaceSubtle,
              borderRadius: BorderRadius.circular(8),
              border: Border.all(color: CargaColors.border),
            ),
            child: Row(
              children: [
                Expanded(
                  child: _MiniStat(
                    label: 'Comprada',
                    value: '${metricas.qtdComprada}',
                  ),
                ),
                Expanded(
                  child: _MiniStat(
                    label: 'Vendida',
                    value: '${metricas.qtdVendida}',
                  ),
                ),
                Expanded(
                  child: _MiniStat(
                    label: 'Sobra',
                    value: '${resumo.estoque}',
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(height: 12),
          Row(
            children: [
              const Expanded(
                child: Text('Lucro líquido', style: CargaTextStyles.bodyMuted),
              ),
              Text(
                formatarBrlCentavos(resumo.lucroCentavos),
                style: CargaTextStyles.metricMedium.copyWith(
                  color: resumo.lucroCentavos >= 0
                      ? CargaColors.positive
                      : CargaColors.danger,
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
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(label, style: CargaTextStyles.label),
        const SizedBox(height: 2),
        Text(value, style: CargaTextStyles.metricSmall),
      ],
    );
  }
}

class _DetalheViagemSheet extends StatelessWidget {
  final ViagemHistoricoItem item;

  const _DetalheViagemSheet({required this.item});

  @override
  Widget build(BuildContext context) {
    final viagem = item.viagem;
    final resumo = item.resumo;
    final metricas = item.metricas;
    final bottomInset = MediaQuery.viewPaddingOf(context).bottom;

    return SafeArea(
      child: SingleChildScrollView(
        padding: EdgeInsets.fromLTRB(20, 20, 20, 20 + bottomInset),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          mainAxisSize: MainAxisSize.min,
          children: [
            Row(
              children: [
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        viagem.origem.isNotEmpty
                            ? viagem.origem
                            : 'Detalhe da viagem',
                        style: CargaTextStyles.pageTitle,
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
                          CargaTextStyles.bodyMuted,
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(width: 8),
                viagem.status == viagemAberta
                    ? StatusPill.positive('Aberta')
                    : StatusPill.neutral('Encerrada'),
              ],
            ),
            const SizedBox(height: 16),
            const Text('Resumo financeiro', style: CargaTextStyles.sectionTitle),
            const SizedBox(height: 8),
            CargaCard(
              backgroundColor: CargaColors.surfaceSubtle,
              child: Column(
                children: [
                  KeyValueRow(
                    label: 'Total em compras',
                    value: formatarBrlCentavos(resumo.totalComprasCentavos),
                  ),
                  KeyValueRow(
                    label: 'Total em vendas',
                    value: formatarBrlCentavos(resumo.totalVendasCentavos),
                  ),
                  KeyValueRow(
                    label: 'Gastos operacionais',
                    value: formatarBrlCentavos(resumo.totalGastosCentavos),
                  ),
                  const Divider(),
                  KeyValueRow(
                    label: 'Lucro líquido',
                    value: formatarBrlCentavos(resumo.lucroCentavos),
                    valueColor: resumo.lucroCentavos >= 0
                        ? CargaColors.positive
                        : CargaColors.danger,
                    valueWeight: FontWeight.w700,
                  ),
                ],
              ),
            ),
            const SizedBox(height: 16),
            const Text(
              'Movimentação e recebimentos',
              style: CargaTextStyles.sectionTitle,
            ),
            const SizedBox(height: 8),
            CargaCard(
              child: Column(
                children: [
                  KeyValueRow(
                    label: 'Quantidade comprada',
                    value: '${metricas.qtdComprada}',
                  ),
                  KeyValueRow(
                    label: 'Quantidade vendida',
                    value: '${metricas.qtdVendida}',
                  ),
                  KeyValueRow(
                    label: 'Perdas registradas',
                    value: '${metricas.qtdPerdida}',
                  ),
                  KeyValueRow(
                    label: 'Estoque restante',
                    value: '${resumo.estoque}',
                  ),
                  const Divider(),
                  KeyValueRow(
                    label: 'Recebido nas vendas',
                    value: formatarBrlCentavos(
                      metricas.totalRecebidoVendasCentavos,
                    ),
                    valueColor: CargaColors.positive,
                  ),
                  KeyValueRow(
                    label: 'Fiado gerado nas vendas',
                    value: formatarBrlCentavos(
                      metricas.totalFiadoVendasCentavos,
                    ),
                    valueColor: metricas.totalFiadoVendasCentavos > 0
                        ? CargaColors.warning
                        : CargaColors.ink,
                  ),
                  KeyValueRow(
                    label: 'Custo médio unitário',
                    value: formatarBrlCentavos(metricas.custoMedioUnitCentavos),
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
    );
  }
}
