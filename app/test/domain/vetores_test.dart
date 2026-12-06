import 'dart:convert';
import 'dart:io';

import 'package:carga_app/domain/domain.dart';
import 'package:flutter_test/flutter_test.dart';

Directory _resolverDirVetores() {
  const candidatos = [
    '../shared/test_vectors',
    'shared/test_vectors',
  ];
  for (final caminho in candidatos) {
    final dir = Directory(caminho);
    if (dir.existsSync()) return dir;
  }
  throw StateError(
    'Diretório shared/test_vectors não encontrado a partir de ${Directory.current.path}',
  );
}

Map<String, dynamic> _carregarVetores(String nomeArquivo) {
  final dir = _resolverDirVetores();
  final arquivo = File('${dir.path}/$nomeArquivo');
  return jsonDecode(arquivo.readAsStringSync()) as Map<String, dynamic>;
}

void _assertSemFloats(Object? obj, [String trilha = 'raiz']) {
  if (obj is double) {
    fail('Float proibido encontrado em $trilha: $obj');
  }
  if (obj is Map) {
    obj.forEach((chave, valor) {
      _assertSemFloats(valor, '$trilha.$chave');
    });
  } else if (obj is List) {
    for (var i = 0; i < obj.length; i++) {
      _assertSemFloats(obj[i], '$trilha[$i]');
    }
  }
}

void main() {
  const arquivos = [
    'radar.json',
    'estoque.json',
    'viagem.json',
    'matching.json',
    'transferencia.json',
    'fiado.json',
  ];

  group('Integridade dos JSONs de vetores', () {
    for (final arquivo in arquivos) {
      test('$arquivo não contém floats', () {
        final dados = _carregarVetores(arquivo);
        expect(dados['descricao'], isA<String>());
        expect(dados['casos'], isA<List<dynamic>>());
        expect((dados['casos'] as List<dynamic>).isNotEmpty, isTrue);
        _assertSemFloats(dados, arquivo);
      });
    }
  });

  group('Vetores radar.json', () {
    final dados = _carregarVetores('radar.json');
    final casos = dados['casos'] as List<dynamic>;

    for (final raw in casos) {
      final caso = raw as Map<String, dynamic>;
      final nome = caso['nome'] as String;
      test(nome, () {
        final ent = caso['entrada'] as Map<String, dynamic>;
        final esp = caso['esperado'] as Map<String, dynamic>;

        final res = simularRadar(
          qtd: ent['qtd'] as int,
          precoCompraCentavos: ent['preco_compra_centavos'] as int,
          precoVendaCentavos: ent['preco_venda_centavos'] as int,
          custoRotaCentavos: ent['custo_rota_centavos'] as int,
          perdaBps: ent['perda_bps'] as int,
          perdaMinBps: ent['perda_min_bps'] as int?,
          perdaMaxBps: ent['perda_max_bps'] as int?,
        );

        expect(res.investimentoCentavos, esp['investimento_centavos']);
        expect(
          res.capitalNecessarioCentavos,
          esp['capital_necessario_centavos'],
        );

        final cenariosEsp = esp['cenarios'] as Map<String, dynamic>;
        expect(res.cenarios.keys.toSet(), cenariosEsp.keys.toSet());

        cenariosEsp.forEach((chave, rawCenario) {
          final cEsp = rawCenario as Map<String, dynamic>;
          final cObt = res.cenarios[chave]!;
          expect(cObt.perdaBps, cEsp['perda_bps']);
          expect(cObt.vendaveis, cEsp['vendaveis']);
          expect(cObt.vendaEstimadaCentavos, cEsp['venda_estimada_centavos']);
          expect(cObt.lucroLiquidoCentavos, cEsp['lucro_liquido_centavos']);
          expect(cObt.precoEmpateCentavos, cEsp['preco_empate_centavos']);
        });
      });
    }
  });

  group('Vetores estoque.json', () {
    final dados = _carregarVetores('estoque.json');
    final casos = dados['casos'] as List<dynamic>;

    for (final raw in casos) {
      final caso = raw as Map<String, dynamic>;
      final nome = caso['nome'] as String;
      test(nome, () {
        final ent = caso['entrada'] as Map<String, dynamic>;
        final esp = caso['esperado'] as Map<String, dynamic>;

        final compras = (ent['compras'] as List<dynamic>)
            .map((e) => Compra.fromJson(e as Map<String, dynamic>))
            .toList();
        final vendas = (ent['vendas'] as List<dynamic>)
            .map((e) => Venda.fromJson(e as Map<String, dynamic>))
            .toList();
        final perdas = (ent['perdas'] as List<dynamic>)
            .map((e) => Perda.fromJson(e as Map<String, dynamic>))
            .toList();

        final saldo = calcularEstoque(
          compras: compras,
          vendas: vendas,
          perdas: perdas,
          viagemId: ent['viagem_id'] as String?,
        );

        expect(saldo, esp['estoque']);
      });
    }
  });

  group('Vetores viagem.json', () {
    final dados = _carregarVetores('viagem.json');
    final casos = dados['casos'] as List<dynamic>;

    for (final raw in casos) {
      final caso = raw as Map<String, dynamic>;
      final nome = caso['nome'] as String;
      test(nome, () {
        final ent = caso['entrada'] as Map<String, dynamic>;
        final esp = caso['esperado'] as Map<String, dynamic>;

        final compras = (ent['compras'] as List<dynamic>)
            .map((e) => Compra.fromJson(e as Map<String, dynamic>))
            .toList();
        final vendas = (ent['vendas'] as List<dynamic>)
            .map((e) => Venda.fromJson(e as Map<String, dynamic>))
            .toList();
        final gastos = (ent['gastos'] as List<dynamic>)
            .map((e) => Gasto.fromJson(e as Map<String, dynamic>))
            .toList();
        final perdas = (ent['perdas'] as List<dynamic>)
            .map((e) => Perda.fromJson(e as Map<String, dynamic>))
            .toList();

        final resumo = resumirViagem(
          compras: compras,
          vendas: vendas,
          gastos: gastos,
          perdas: perdas,
          viagemId: ent['viagem_id'] as String?,
        );

        expect(resumo.totalComprasCentavos, esp['total_compras_centavos']);
        expect(resumo.totalVendasCentavos, esp['total_vendas_centavos']);
        expect(resumo.totalGastosCentavos, esp['total_gastos_centavos']);
        expect(resumo.lucroCentavos, esp['lucro_centavos']);
        expect(resumo.estoque, esp['estoque']);
      });
    }
  });

  group('Vetores matching.json', () {
    final dados = _carregarVetores('matching.json');
    final casos = dados['casos'] as List<dynamic>;

    for (final raw in casos) {
      final caso = raw as Map<String, dynamic>;
      final nome = caso['nome'] as String;
      test(nome, () {
        final ent = caso['entrada'] as Map<String, dynamic>;
        final esp = caso['esperado'] as Map<String, dynamic>;

        expect(normalizarNome(ent['nome'] as String), esp['nome_normalizado']);

        final parceiros = (ent['parceiros'] as List<dynamic>)
            .map((e) => Parceiro.fromJson(e as Map<String, dynamic>))
            .toList();

        final res = encontrarParceiro(
          ent['nome'] as String,
          parceiros,
          tipo: ent['tipo'] as String?,
          limiar: ent['limiar'] as int,
        );

        expect(res.ambiguo, esp['ambiguo']);
        expect(res.score, esp['score']);
        if (esp['parceiro_id'] == null) {
          expect(res.parceiro, isNull);
        } else {
          expect(res.parceiro, isNotNull);
          expect(res.parceiro!.id, esp['parceiro_id']);
        }
      });
    }
  });

  group('Vetores transferencia.json', () {
    final dados = _carregarVetores('transferencia.json');
    final casos = dados['casos'] as List<dynamic>;

    for (final raw in casos) {
      final caso = raw as Map<String, dynamic>;
      final nome = caso['nome'] as String;
      test(nome, () {
        final ent = caso['entrada'] as Map<String, dynamic>;
        final esp = caso['esperado'] as Map<String, dynamic>;

        final compras = (ent['compras'] as List<dynamic>)
            .map((e) => Compra.fromJson(e as Map<String, dynamic>))
            .toList();
        final vendas = (ent['vendas'] as List<dynamic>)
            .map((e) => Venda.fromJson(e as Map<String, dynamic>))
            .toList();
        final perdas = (ent['perdas'] as List<dynamic>)
            .map((e) => Perda.fromJson(e as Map<String, dynamic>))
            .toList();

        final res = calcularTransferenciaSobra(
          compras: compras,
          vendas: vendas,
          perdas: perdas,
          viagemId: ent['viagem_id'] as String?,
          produtoOrigem: ent['produto_origem'] as String?,
          produtoDestino: ent['produto_destino'] as String?,
        );

        expect(res.qtdSobra, esp['qtd_sobra']);
        expect(res.custoMedioUnitCentavos, esp['custo_medio_unit_centavos']);
        expect(res.custoSobraCentavos, esp['custo_sobra_centavos']);
        expect(res.produtosCompativeis, esp['produtos_compativeis']);
      });
    }
  });

  group('Vetores fiado.json', () {
    final dados = _carregarVetores('fiado.json');
    final casos = dados['casos'] as List<dynamic>;

    for (final raw in casos) {
      final caso = raw as Map<String, dynamic>;
      final nome = caso['nome'] as String;
      test(nome, () {
        final ent = caso['entrada'] as Map<String, dynamic>;
        final esp = caso['esperado'] as Map<String, dynamic>;

        final vendas = (ent['vendas'] as List<dynamic>)
            .map((e) => Venda.fromJson(e as Map<String, dynamic>))
            .toList();
        final pagamentos = (ent['pagamentos'] as List<dynamic>)
            .map((e) => Pagamento.fromJson(e as Map<String, dynamic>))
            .toList();

        final res = calcularFiado(
          vendas: vendas,
          pagamentos: pagamentos,
          parceiroId: ent['parceiro_id'] as String?,
        );

        expect(res.totalEmAbertoCentavos, esp['total_em_aberto_centavos']);

        final porClienteEsp = esp['por_cliente'] as Map<String, dynamic>;
        final chavesEsperadas = porClienteEsp.keys.toList()..sort();
        expect(res.porCliente.keys.toList(), chavesEsperadas);

        porClienteEsp.forEach((pid, rawCliente) {
          final cEsp = rawCliente as Map<String, dynamic>;
          final cObt = res.porCliente[pid]!;
          expect(cObt.parceiroId, cEsp['parceiro_id']);
          expect(cObt.totalVendidoCentavos, cEsp['total_vendido_centavos']);
          expect(
            cObt.totalPagoNaVendaCentavos,
            cEsp['total_pago_na_venda_centavos'],
          );
          expect(
            cObt.totalPagamentosCentavos,
            cEsp['total_pagamentos_centavos'],
          );
          expect(cObt.saldoDevedorCentavos, cEsp['saldo_devedor_centavos']);
          expect(cObt.creditoCentavos, cEsp['credito_centavos']);
        });
      });
    }
  });
}
