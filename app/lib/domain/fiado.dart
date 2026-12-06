/// Cálculo puro de saldos de fiado (contas a receber e créditos) por cliente.
library;

import 'entidades.dart';

/// Consolidado de fiado (em centavos inteiros) de um cliente.
class ResumoFiadoCliente {
  final String parceiroId;
  final int totalVendidoCentavos;
  final int totalPagoNaVendaCentavos;
  final int totalPagamentosCentavos;
  final int saldoDevedorCentavos;
  final int creditoCentavos;

  const ResumoFiadoCliente({
    required this.parceiroId,
    required this.totalVendidoCentavos,
    required this.totalPagoNaVendaCentavos,
    required this.totalPagamentosCentavos,
    required this.saldoDevedorCentavos,
    required this.creditoCentavos,
  });

  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      other is ResumoFiadoCliente &&
          parceiroId == other.parceiroId &&
          totalVendidoCentavos == other.totalVendidoCentavos &&
          totalPagoNaVendaCentavos == other.totalPagoNaVendaCentavos &&
          totalPagamentosCentavos == other.totalPagamentosCentavos &&
          saldoDevedorCentavos == other.saldoDevedorCentavos &&
          creditoCentavos == other.creditoCentavos;

  @override
  int get hashCode => Object.hash(
        parceiroId,
        totalVendidoCentavos,
        totalPagoNaVendaCentavos,
        totalPagamentosCentavos,
        saldoDevedorCentavos,
        creditoCentavos,
      );
}

/// Consolidado geral de fiado entre todos os clientes elegíveis.
class ResumoFiadoGeral {
  final int totalEmAbertoCentavos;
  final Map<String, ResumoFiadoCliente> porCliente;

  ResumoFiadoGeral({
    required this.totalEmAbertoCentavos,
    required Map<String, ResumoFiadoCliente> porCliente,
  }) : porCliente = Map<String, ResumoFiadoCliente>.unmodifiable(porCliente);

  @override
  bool operator ==(Object other) {
    if (identical(this, other)) return true;
    if (other is! ResumoFiadoGeral) return false;
    if (totalEmAbertoCentavos != other.totalEmAbertoCentavos ||
        porCliente.length != other.porCliente.length) {
      return false;
    }
    for (final entry in porCliente.entries) {
      if (other.porCliente[entry.key] != entry.value) return false;
    }
    return true;
  }

  @override
  int get hashCode => Object.hash(
        totalEmAbertoCentavos,
        Object.hashAllUnordered(
          porCliente.entries.map((e) => Object.hash(e.key, e.value)),
        ),
      );
}

bool _parceiroValido(String? pid, String? filtroParceiroId) {
  if (pid == null || pid.trim().isEmpty) return false;
  if (filtroParceiroId != null && pid != filtroParceiroId) return false;
  return true;
}

/// Calcula o fiado em aberto e eventuais créditos por cliente (somente [confirmado]).
ResumoFiadoGeral calcularFiado({
  required Iterable<Venda> vendas,
  required Iterable<Pagamento> pagamentos,
  String? parceiroId,
}) {
  final vendidoPorCliente = <String, int>{};
  final pagoNaVendaPorCliente = <String, int>{};
  final pagamentosPorCliente = <String, int>{};
  final clientesIds = <String>{};

  for (final venda in vendas) {
    if (venda.status != confirmado) continue;
    if (!_parceiroValido(venda.parceiroId, parceiroId)) continue;
    final pid = venda.parceiroId;
    clientesIds.add(pid);
    vendidoPorCliente[pid] =
        (vendidoPorCliente[pid] ?? 0) + venda.quantidade * venda.precoUnitCentavos;
    pagoNaVendaPorCliente[pid] =
        (pagoNaVendaPorCliente[pid] ?? 0) + venda.valorPagoCentavos;
  }

  for (final pagamento in pagamentos) {
    if (pagamento.status != confirmado) continue;
    if (!_parceiroValido(pagamento.parceiroId, parceiroId)) continue;
    final pid = pagamento.parceiroId!;
    clientesIds.add(pid);
    pagamentosPorCliente[pid] =
        (pagamentosPorCliente[pid] ?? 0) + pagamento.valorCentavos;
  }

  final sortedIds = clientesIds.toList()..sort();
  final porCliente = <String, ResumoFiadoCliente>{};
  var totalEmAberto = 0;

  for (final pid in sortedIds) {
    final totalVendido = vendidoPorCliente[pid] ?? 0;
    final totalPagoNaVenda = pagoNaVendaPorCliente[pid] ?? 0;
    final totalPagamentos = pagamentosPorCliente[pid] ?? 0;
    final saldoRaw = totalVendido - totalPagoNaVenda - totalPagamentos;
    final saldoDevedor = saldoRaw > 0 ? saldoRaw : 0;
    final creditoRaw = totalPagoNaVenda + totalPagamentos - totalVendido;
    final credito = creditoRaw > 0 ? creditoRaw : 0;

    totalEmAberto += saldoDevedor;
    porCliente[pid] = ResumoFiadoCliente(
      parceiroId: pid,
      totalVendidoCentavos: totalVendido,
      totalPagoNaVendaCentavos: totalPagoNaVenda,
      totalPagamentosCentavos: totalPagamentos,
      saldoDevedorCentavos: saldoDevedor,
      creditoCentavos: credito,
    );
  }

  return ResumoFiadoGeral(
    totalEmAbertoCentavos: totalEmAberto,
    porCliente: porCliente,
  );
}
