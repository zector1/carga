/// Aba 4: Consolidado de fiado em aberto por cliente.
library;

import 'package:carga_app/data/api_models.dart';
import 'package:carga_app/domain/domain.dart';
import 'package:carga_app/state/carga_store.dart';
import 'package:material_ui/material_ui.dart';

import 'theme.dart';
import 'widgets.dart';

/// Tela de acompanhamento de saldos em fiado por cliente.
class FiadoScreen extends StatelessWidget {
  final CargaStore store;

  const FiadoScreen({
    super.key,
    required this.store,
  });

  @override
  Widget build(BuildContext context) {
    final fiado = store.fiado;
    final clientesOrdenados = [...(fiado?.clientes ?? const <ClienteFiadoItem>[])]
      ..sort((a, b) {
        final cmpSaldo =
            b.saldoDevedorCentavos.compareTo(a.saldoDevedorCentavos);
        if (cmpSaldo != 0) return cmpSaldo;
        return a.nome.toLowerCase().compareTo(b.nome.toLowerCase());
      });

    final totalAberto = fiado?.totalEmAbertoCentavos ?? 0;
    final qtdDevedores =
        clientesOrdenados.where((c) => c.saldoDevedorCentavos > 0).length;

    return RefreshIndicator(
      color: CargaColors.primary,
      backgroundColor: CargaColors.background,
      onRefresh: () async {
        await store.atualizarFiado();
      },
      child: ListView(
        physics: const AlwaysScrollableScrollPhysics(),
        padding: const EdgeInsets.fromLTRB(16, 16, 16, 24),
        children: [
          CargaCard(
            backgroundColor: CargaColors.surfaceSoft,
            borderColor: CargaColors.positiveBorder,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text(
                  'Total de fiado em aberto',
                  style: CargaTextStyles.label,
                ),
                const SizedBox(height: 6),
                Text(
                  formatarBrlCentavos(totalAberto),
                  style: CargaTextStyles.metricHero.copyWith(
                    color: totalAberto > 0
                        ? CargaColors.warning
                        : CargaColors.positive,
                  ),
                ),
                const SizedBox(height: 6),
                Text(
                  qtdDevedores == 1
                      ? '1 cliente com saldo a receber'
                      : '$qtdDevedores clientes com saldo a receber',
                  style: CargaTextStyles.tabular(CargaTextStyles.bodyMuted),
                ),
              ],
            ),
          ),
          const SizedBox(height: 16),
          if (clientesOrdenados.isEmpty)
            EmptyStatePanel(
              icon: Icons.people_outline,
              title: 'Nenhum registro de fiado',
              description:
                  'Quando houver vendas a prazo ou recebimentos por cliente, os saldos consolidados aparecerão aqui.',
              actionLabel: store.isApiConfigured ? 'Atualizar fiado' : null,
              onAction:
                  store.isApiConfigured ? () => store.atualizarFiado() : null,
            )
          else
            ListView.separated(
              shrinkWrap: true,
              physics: const NeverScrollableScrollPhysics(),
              itemCount: clientesOrdenados.length,
              separatorBuilder: (_, _) => const SizedBox(height: 10),
              itemBuilder: (context, index) => _ClienteFiadoCard(
                cliente: clientesOrdenados[index],
              ),
            ),
        ],
      ),
    );
  }
}

class _ClienteFiadoCard extends StatelessWidget {
  final ClienteFiadoItem cliente;

  const _ClienteFiadoCard({required this.cliente});

  @override
  Widget build(BuildContext context) {
    final temDivida = cliente.saldoDevedorCentavos > 0;
    final temCredito = !temDivida && cliente.creditoCentavos > 0;

    final StatusPill badge;
    if (temDivida) {
      badge = StatusPill.warning('Em aberto');
    } else if (temCredito) {
      badge = StatusPill.positive('Com crédito');
    } else {
      badge = StatusPill.neutral('Quitado');
    }

    final saldoLabel = temDivida
        ? 'Saldo devedor'
        : temCredito
            ? 'Crédito disponível'
            : 'Saldo';
    final saldoValor = temDivida
        ? cliente.saldoDevedorCentavos
        : temCredito
            ? cliente.creditoCentavos
            : 0;
    final saldoCor = temDivida
        ? CargaColors.warning
        : temCredito
            ? CargaColors.positive
            : CargaColors.inkMuted;

    return CargaCard(
      padding: const EdgeInsets.all(14),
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
                    Text(cliente.nome, style: CargaTextStyles.cardTitle),
                    if (cliente.telefone != null &&
                        cliente.telefone!.trim().isNotEmpty) ...[
                      const SizedBox(height: 2),
                      Text(
                        cliente.telefone!.trim(),
                        style: CargaTextStyles.tabular(
                          CargaTextStyles.bodyMuted,
                        ),
                      ),
                    ],
                  ],
                ),
              ),
              const SizedBox(width: 8),
              badge,
            ],
          ),
          const SizedBox(height: 10),
          const Divider(),
          const SizedBox(height: 4),
          KeyValueRow(
            label: 'Total vendido',
            value: formatarBrlCentavos(cliente.totalVendidoCentavos),
          ),
          KeyValueRow(
            label: 'Total pago',
            value: formatarBrlCentavos(cliente.totalPagoCentavos),
            valueColor: CargaColors.positive,
          ),
          KeyValueRow(
            label: saldoLabel,
            value: formatarBrlCentavos(saldoValor),
            valueColor: saldoCor,
            valueWeight: FontWeight.w700,
          ),
        ],
      ),
    );
  }
}
