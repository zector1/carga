/// Cálculo puro de transferência de sobra de estoque entre viagens.
library;

import 'entidades.dart';
import 'matching.dart';
import 'viagem.dart';

/// Resultado determinístico (inteiros puros) da transferência de sobra.
class ResultadoTransferencia {
  final int qtdSobra;
  final int custoMedioUnitCentavos;
  final int custoSobraCentavos;
  final bool produtosCompativeis;

  const ResultadoTransferencia({
    required this.qtdSobra,
    required this.custoMedioUnitCentavos,
    required this.custoSobraCentavos,
    required this.produtosCompativeis,
  });

  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      other is ResultadoTransferencia &&
          qtdSobra == other.qtdSobra &&
          custoMedioUnitCentavos == other.custoMedioUnitCentavos &&
          custoSobraCentavos == other.custoSobraCentavos &&
          produtosCompativeis == other.produtosCompativeis;

  @override
  int get hashCode => Object.hash(
        qtdSobra,
        custoMedioUnitCentavos,
        custoSobraCentavos,
        produtosCompativeis,
      );
}

/// Verifica se os produtos de origem e destino são compatíveis (`wRatioInt >= 85`).
///
/// Retorna `true` se algum dos nomes for `null` ou vazio após normalização.
bool produtosSaoCompativeis(String? produtoOrigem, String? produtoDestino) {
  if (produtoOrigem == null || produtoDestino == null) {
    return true;
  }

  final normOrig = normalizarNome(produtoOrigem);
  final normDest = normalizarNome(produtoDestino);
  if (normOrig.isEmpty || normDest.isEmpty) {
    return true;
  }

  return wRatioInt(normOrig, normDest) >= 85;
}

/// Calcula a sobra transferível, custo médio unitário e custo total da sobra.
ResultadoTransferencia calcularTransferenciaSobra({
  required Iterable<Compra> compras,
  required Iterable<Venda> vendas,
  required Iterable<Perda> perdas,
  String? viagemId,
  String? produtoOrigem,
  String? produtoDestino,
}) {
  final metricas = calcularMetricasViagem(
    compras: compras,
    vendas: vendas,
    gastos: const [],
    perdas: perdas,
    viagemId: viagemId,
  );

  final qtdSobra = metricas.resumo.estoque > 0 ? metricas.resumo.estoque : 0;
  final custoMedio = metricas.custoMedioUnitCentavos;
  final custoSobra = qtdSobra * custoMedio;
  final compativeis = produtosSaoCompativeis(produtoOrigem, produtoDestino);

  return ResultadoTransferencia(
    qtdSobra: qtdSobra,
    custoMedioUnitCentavos: custoMedio,
    custoSobraCentavos: custoSobra,
    produtosCompativeis: compativeis,
  );
}
