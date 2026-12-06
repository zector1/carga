/// Cálculo derivado de estoque em código puro.
library;

import 'entidades.dart';

bool _elegivel(String status, String itemViagemId, String? viagemId) {
  if (status != confirmado) return false;
  if (viagemId != null && itemViagemId != viagemId) return false;
  return true;
}

/// Deriva o saldo de estoque: compras - vendas - perdas confirmadas.
int calcularEstoque({
  required Iterable<Compra> compras,
  required Iterable<Venda> vendas,
  required Iterable<Perda> perdas,
  String? viagemId,
}) {
  var totalCompras = 0;
  for (final c in compras) {
    if (_elegivel(c.status, c.viagemId, viagemId)) {
      totalCompras += c.quantidade;
    }
  }

  var totalVendas = 0;
  for (final v in vendas) {
    if (_elegivel(v.status, v.viagemId, viagemId)) {
      totalVendas += v.quantidade;
    }
  }

  var totalPerdas = 0;
  for (final p in perdas) {
    if (_elegivel(p.status, p.viagemId, viagemId)) {
      totalPerdas += p.quantidade;
    }
  }

  return totalCompras - totalVendas - totalPerdas;
}
