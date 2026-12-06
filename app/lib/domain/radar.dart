/// Simulador determinístico do Radar de Preço e Margem.
library;

import 'aritmetica.dart';

/// Resultado de um cenário de perda no Radar.
class CenarioRadar {
  final int perdaBps;
  final int vendaveis;
  final int vendaEstimadaCentavos;
  final int lucroLiquidoCentavos;
  final int precoEmpateCentavos;

  const CenarioRadar({
    required this.perdaBps,
    required this.vendaveis,
    required this.vendaEstimadaCentavos,
    required this.lucroLiquidoCentavos,
    required this.precoEmpateCentavos,
  });

  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      other is CenarioRadar &&
          perdaBps == other.perdaBps &&
          vendaveis == other.vendaveis &&
          vendaEstimadaCentavos == other.vendaEstimadaCentavos &&
          lucroLiquidoCentavos == other.lucroLiquidoCentavos &&
          precoEmpateCentavos == other.precoEmpateCentavos;

  @override
  int get hashCode => Object.hash(
        perdaBps,
        vendaveis,
        vendaEstimadaCentavos,
        lucroLiquidoCentavos,
        precoEmpateCentavos,
      );
}

/// Resultado completo da simulação do Radar.
class ResultadoRadar {
  final int investimentoCentavos;
  final int capitalNecessarioCentavos;
  final Map<String, CenarioRadar> cenarios;

  ResultadoRadar({
    required this.investimentoCentavos,
    required this.capitalNecessarioCentavos,
    required Map<String, CenarioRadar> cenarios,
  }) : cenarios = Map<String, CenarioRadar>.unmodifiable(cenarios);

  @override
  bool operator ==(Object other) {
    if (identical(this, other)) return true;
    if (other is! ResultadoRadar) return false;
    if (investimentoCentavos != other.investimentoCentavos ||
        capitalNecessarioCentavos != other.capitalNecessarioCentavos ||
        cenarios.length != other.cenarios.length) {
      return false;
    }
    for (final entry in cenarios.entries) {
      if (other.cenarios[entry.key] != entry.value) return false;
    }
    return true;
  }

  @override
  int get hashCode => Object.hash(
        investimentoCentavos,
        capitalNecessarioCentavos,
        Object.hashAllUnordered(
          cenarios.entries.map((e) => Object.hash(e.key, e.value)),
        ),
      );
}

int _validarBps(int valor, String nome) {
  if (valor < 0 || valor > 10000) {
    throw ArgumentError.value(valor, nome, 'deve estar entre 0 e 10000');
  }
  return valor;
}

CenarioRadar _calcularCenario({
  required int qtd,
  required int precoVendaCentavos,
  required int custoRotaCentavos,
  required int capitalNecessarioCentavos,
  required int perdaBps,
}) {
  final vendaveis = divArred(qtd * (10000 - perdaBps), 10000);
  final vendaEstimada = vendaveis * precoVendaCentavos;
  final lucroLiquido = vendaEstimada - capitalNecessarioCentavos;
  final precoEmpate = divArred(vendaEstimada - custoRotaCentavos, qtd);
  return CenarioRadar(
    perdaBps: perdaBps,
    vendaveis: vendaveis,
    vendaEstimadaCentavos: vendaEstimada,
    lucroLiquidoCentavos: lucroLiquido,
    precoEmpateCentavos: precoEmpate,
  );
}

/// Simula investimento, capital necessário e cenários do Radar em centavos.
ResultadoRadar simularRadar({
  required int qtd,
  required int precoCompraCentavos,
  required int precoVendaCentavos,
  required int custoRotaCentavos,
  required int perdaBps,
  int? perdaMinBps,
  int? perdaMaxBps,
}) {
  if (qtd <= 0) {
    throw ArgumentError.value(qtd, 'qtd', 'deve ser > 0');
  }
  final perdaEsp = _validarBps(perdaBps, 'perdaBps');

  final investimento = qtd * precoCompraCentavos;
  final capitalNecessario = investimento + custoRotaCentavos;

  final cenarios = <String, CenarioRadar>{};
  if (perdaMinBps != null) {
    final minV = _validarBps(perdaMinBps, 'perdaMinBps');
    cenarios['min'] = _calcularCenario(
      qtd: qtd,
      precoVendaCentavos: precoVendaCentavos,
      custoRotaCentavos: custoRotaCentavos,
      capitalNecessarioCentavos: capitalNecessario,
      perdaBps: minV,
    );
  }

  cenarios['esperada'] = _calcularCenario(
    qtd: qtd,
    precoVendaCentavos: precoVendaCentavos,
    custoRotaCentavos: custoRotaCentavos,
    capitalNecessarioCentavos: capitalNecessario,
    perdaBps: perdaEsp,
  );

  if (perdaMaxBps != null) {
    final maxV = _validarBps(perdaMaxBps, 'perdaMaxBps');
    cenarios['max'] = _calcularCenario(
      qtd: qtd,
      precoVendaCentavos: precoVendaCentavos,
      custoRotaCentavos: custoRotaCentavos,
      capitalNecessarioCentavos: capitalNecessario,
      perdaBps: maxV,
    );
  }

  return ResultadoRadar(
    investimentoCentavos: investimento,
    capitalNecessarioCentavos: capitalNecessario,
    cenarios: cenarios,
  );
}
