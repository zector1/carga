/// Resumo financeiro e de estoque de uma viagem.
library;

import 'aritmetica.dart';
import 'entidades.dart';
import 'estoque.dart';

/// Totais financeiros (em centavos) e estoque derivado da viagem.
class ResumoViagem {
  final int totalComprasCentavos;
  final int totalVendasCentavos;
  final int totalGastosCentavos;
  final int lucroCentavos;
  final int estoque;

  const ResumoViagem({
    required this.totalComprasCentavos,
    required this.totalVendasCentavos,
    required this.totalGastosCentavos,
    required this.lucroCentavos,
    required this.estoque,
  });

  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      other is ResumoViagem &&
          totalComprasCentavos == other.totalComprasCentavos &&
          totalVendasCentavos == other.totalVendasCentavos &&
          totalGastosCentavos == other.totalGastosCentavos &&
          lucroCentavos == other.lucroCentavos &&
          estoque == other.estoque;

  @override
  int get hashCode => Object.hash(
        totalComprasCentavos,
        totalVendasCentavos,
        totalGastosCentavos,
        lucroCentavos,
        estoque,
      );
}

bool _elegivel(String status, String itemViagemId, String? viagemId) {
  if (status != confirmado) return false;
  if (viagemId != null && itemViagemId != viagemId) return false;
  return true;
}

/// Calcula os totais confirmados e o estoque derivado de uma viagem.
ResumoViagem resumirViagem({
  required Iterable<Compra> compras,
  required Iterable<Venda> vendas,
  required Iterable<Gasto> gastos,
  required Iterable<Perda> perdas,
  String? viagemId,
}) {
  final comprasLista = compras.toList(growable: false);
  final vendasLista = vendas.toList(growable: false);
  final perdasLista = perdas.toList(growable: false);

  var totalCompras = 0;
  for (final c in comprasLista) {
    if (_elegivel(c.status, c.viagemId, viagemId)) {
      totalCompras += c.quantidade * c.precoUnitCentavos;
    }
  }

  var totalVendas = 0;
  for (final v in vendasLista) {
    if (_elegivel(v.status, v.viagemId, viagemId)) {
      totalVendas += v.quantidade * v.precoUnitCentavos;
    }
  }

  var totalGastos = 0;
  for (final g in gastos) {
    if (_elegivel(g.status, g.viagemId, viagemId)) {
      totalGastos += g.valorCentavos;
    }
  }

  var totalTransferenciasSaida = 0;
  for (final p in perdasLista) {
    if (_elegivel(p.status, p.viagemId, viagemId) &&
        p.origem == origemLancamentoTransferencia) {
      totalTransferenciasSaida += p.valorCentavos;
    }
  }

  final lucro =
      totalVendas - totalCompras - totalGastos + totalTransferenciasSaida;
  final estoque = calcularEstoque(
    compras: comprasLista,
    vendas: vendasLista,
    perdas: perdasLista,
    viagemId: viagemId,
  );

  return ResumoViagem(
    totalComprasCentavos: totalCompras,
    totalVendasCentavos: totalVendas,
    totalGastosCentavos: totalGastos,
    lucroCentavos: lucro,
    estoque: estoque,
  );
}

/// Métricas operacionais e financeiras detalhadas de uma viagem (inteiros puros).
class MetricasViagem {
  final ResumoViagem resumo;
  final int qtdComprada;
  final int qtdVendida;
  final int qtdPerdida;
  final int totalRecebidoVendasCentavos;
  final int totalFiadoVendasCentavos;
  final int custoMedioUnitCentavos;
  final int valorEstoqueCustoCentavos;
  final int? precoEmpateRestanteCentavos;
  final int totalTransferenciasSaidaCentavos;
  final int qtdTransferida;

  const MetricasViagem({
    required this.resumo,
    required this.qtdComprada,
    required this.qtdVendida,
    required this.qtdPerdida,
    required this.totalRecebidoVendasCentavos,
    required this.totalFiadoVendasCentavos,
    required this.custoMedioUnitCentavos,
    required this.valorEstoqueCustoCentavos,
    required this.precoEmpateRestanteCentavos,
    this.totalTransferenciasSaidaCentavos = 0,
    this.qtdTransferida = 0,
  });

  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      other is MetricasViagem &&
          resumo == other.resumo &&
          qtdComprada == other.qtdComprada &&
          qtdVendida == other.qtdVendida &&
          qtdPerdida == other.qtdPerdida &&
          totalRecebidoVendasCentavos == other.totalRecebidoVendasCentavos &&
          totalFiadoVendasCentavos == other.totalFiadoVendasCentavos &&
          custoMedioUnitCentavos == other.custoMedioUnitCentavos &&
          valorEstoqueCustoCentavos == other.valorEstoqueCustoCentavos &&
          precoEmpateRestanteCentavos == other.precoEmpateRestanteCentavos &&
          totalTransferenciasSaidaCentavos ==
              other.totalTransferenciasSaidaCentavos &&
          qtdTransferida == other.qtdTransferida;

  @override
  int get hashCode => Object.hash(
        resumo,
        qtdComprada,
        qtdVendida,
        qtdPerdida,
        totalRecebidoVendasCentavos,
        totalFiadoVendasCentavos,
        custoMedioUnitCentavos,
        valorEstoqueCustoCentavos,
        precoEmpateRestanteCentavos,
        totalTransferenciasSaidaCentavos,
        qtdTransferida,
      );
}

/// Calcula métricas completas da viagem em aritmética inteira pura (zero float).
MetricasViagem calcularMetricasViagem({
  required Iterable<Compra> compras,
  required Iterable<Venda> vendas,
  required Iterable<Gasto> gastos,
  required Iterable<Perda> perdas,
  String? viagemId,
}) {
  final comprasLista = compras.toList(growable: false);
  final vendasLista = vendas.toList(growable: false);
  final gastosLista = gastos.toList(growable: false);
  final perdasLista = perdas.toList(growable: false);

  final resumo = resumirViagem(
    compras: comprasLista,
    vendas: vendasLista,
    gastos: gastosLista,
    perdas: perdasLista,
    viagemId: viagemId,
  );

  var qtdComprada = 0;
  for (final c in comprasLista) {
    if (_elegivel(c.status, c.viagemId, viagemId)) {
      qtdComprada += c.quantidade;
    }
  }

  var qtdVendida = 0;
  var totalRecebidoVendas = 0;
  var totalFiadoVendas = 0;
  for (final v in vendasLista) {
    if (_elegivel(v.status, v.viagemId, viagemId)) {
      qtdVendida += v.quantidade;
      totalRecebidoVendas += v.valorPagoCentavos;
      final fiado = v.quantidade * v.precoUnitCentavos - v.valorPagoCentavos;
      if (fiado > 0) {
        totalFiadoVendas += fiado;
      }
    }
  }

  var qtdPerdida = 0;
  var qtdTransferida = 0;
  var totalTransferenciasSaida = 0;
  for (final p in perdasLista) {
    if (_elegivel(p.status, p.viagemId, viagemId)) {
      if (p.origem == origemLancamentoNormal) {
        qtdPerdida += p.quantidade;
      } else if (p.origem == origemLancamentoTransferencia) {
        qtdTransferida += p.quantidade;
        totalTransferenciasSaida += p.valorCentavos;
      }
    }
  }

  final custoMedioUnit =
      qtdComprada > 0 ? divArred(resumo.totalComprasCentavos, qtdComprada) : 0;
  final valorEstoqueCusto =
      resumo.estoque > 0 ? resumo.estoque * custoMedioUnit : 0;

  final int? precoEmpateRestante;
  if (resumo.estoque <= 0) {
    precoEmpateRestante = null;
  } else if (resumo.lucroCentavos < 0) {
    precoEmpateRestante = divArred(-resumo.lucroCentavos, resumo.estoque);
  } else {
    precoEmpateRestante = 0;
  }

  return MetricasViagem(
    resumo: resumo,
    qtdComprada: qtdComprada,
    qtdVendida: qtdVendida,
    qtdPerdida: qtdPerdida,
    totalRecebidoVendasCentavos: totalRecebidoVendas,
    totalFiadoVendasCentavos: totalFiadoVendas,
    custoMedioUnitCentavos: custoMedioUnit,
    valorEstoqueCustoCentavos: valorEstoqueCusto,
    precoEmpateRestanteCentavos: precoEmpateRestante,
    totalTransferenciasSaidaCentavos: totalTransferenciasSaida,
    qtdTransferida: qtdTransferida,
  );
}
