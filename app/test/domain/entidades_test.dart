import 'package:carga_app/domain/domain.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  group('money.dart', () {
    test('formatarBrlCentavos formata positivos, zero, centavos e negativos', () {
      expect(formatarBrlCentavos(0), 'R\$ 0,00');
      expect(formatarBrlCentavos(5), 'R\$ 0,05');
      expect(formatarBrlCentavos(50), 'R\$ 0,50');
      expect(formatarBrlCentavos(200), 'R\$ 2,00');
      expect(formatarBrlCentavos(153000), 'R\$ 1.530,00');
      expect(formatarBrlCentavos(123456789), 'R\$ 1.234.567,89');
      expect(formatarBrlCentavos(-200), '-R\$ 2,00');
      expect(formatarBrlCentavos(-153005), '-R\$ 1.530,05');
      expect(
        formatarBrlCentavos(153000, incluirSimbolo: false),
        '1.530,00',
      );
      expect(
        formatarBrlCentavos(-200, incluirSimbolo: false),
        '-2,00',
      );
    });

    test('parseBrlParaCentavos converte strings válidas sem double', () {
      expect(parseBrlParaCentavos('R\$ 1.530,00'), 153000);
      expect(parseBrlParaCentavos('r\$1530,50'), 153050);
      expect(parseBrlParaCentavos('-R\$ 2,00'), -200);
      expect(parseBrlParaCentavos('R\$ -2,00'), -200);
      expect(parseBrlParaCentavos('+10,25'), 1025);
      expect(parseBrlParaCentavos('1530'), 153000);
      expect(parseBrlParaCentavos('1.530'), 153000);
      expect(parseBrlParaCentavos('1.234.567'), 123456700);
      expect(parseBrlParaCentavos('1530,5'), 153050);
      expect(parseBrlParaCentavos('1530.50'), 153050);
      expect(parseBrlParaCentavos('1530.5'), 153050);
      expect(parseBrlParaCentavos('1,530.50'), 153050);
      expect(parseBrlParaCentavos(',50'), 50);
      expect(parseBrlParaCentavos('.05'), 5);
      expect(parseBrlParaCentavos('0,00'), 0);
      expect(parseBrlParaCentavos('-0,00'), 0);
    });

    test('parseBrlParaCentavos rejeita entradas inválidas', () {
      expect(parseBrlParaCentavos(''), isNull);
      expect(parseBrlParaCentavos('   '), isNull);
      expect(parseBrlParaCentavos('abc'), isNull);
      expect(parseBrlParaCentavos('R\$'), isNull);
      expect(parseBrlParaCentavos('-'), isNull);
      expect(parseBrlParaCentavos('R\$ -'), isNull);
      expect(parseBrlParaCentavos('10,505'), isNull);
      expect(parseBrlParaCentavos('12.34,56'), isNull);
      expect(parseBrlParaCentavos('10,,50'), isNull);
      expect(parseBrlParaCentavos('10,20,30'), isNull);
      expect(parseBrlParaCentavos('10.'), isNull);
      expect(parseBrlParaCentavos('10,'), isNull);
      expect(parseBrlParaCentavos('1-2'), isNull);
    });

    test('roundtrip formatar -> parse mantém valor exato', () {
      for (final v in [0, 1, 99, 100, 153000, -200, -9876543]) {
        expect(parseBrlParaCentavos(formatarBrlCentavos(v)), v);
      }
    });
  });

  group('aritmetica.dart', () {
    test('divArred replica arredondamento half-up e floor em negativos', () {
      expect(divArred(5, 2), 3);
      expect(divArred(3, 2), 2);
      expect(divArred(1, 2), 1);
      expect(divArred(0, 2), 0);
      expect(divArred(-1, 2), 0);
      expect(divArred(-3, 2), -1);
      expect(divArred(-18, 10), -2);
      expect(divArred(-15, 10), -1);

      expect(() => divArred(10, 0), throwsArgumentError);
      expect(() => divArred(10, -2), throwsArgumentError);
    });
  });

  group('entidades.dart e barrel domain.dart', () {
    test('constantes e entidades imutáveis com validações', () {
      expect(pendente, 'pendente');
      expect(confirmado, 'confirmado');
      expect(cancelado, 'cancelado');
      expect(origemLancamentoNormal, 'normal');
      expect(origemLancamentoTransferencia, 'transferencia');
      expect(origensLancamento, {'normal', 'transferencia'});

      final viagem = Viagem(
        ownerId: 'o1',
        data: '2026-11-30',
        origem: 'Petrolina',
        id: 'v1',
        produto: 'Manga',
        unidade: 'cx',
      );
      expect(viagem.status, viagemAberta);
      expect(viagem.produto, 'Manga');
      expect(viagem.unidade, 'cx');

      expect(normalizarUnidade('  cx  '), 'cx');
      expect(normalizarUnidade('kg'), 'kg');
      expect(normalizarUnidade('5kg'), '5kg');
      expect(normalizarUnidade('8000'), isNull);
      expect(normalizarUnidade('   '), isNull);
      expect(normalizarUnidade(null), isNull);

      final parceiro = Parceiro(
        ownerId: 'o1',
        tipo: tipoCliente,
        nome: 'José',
        apelidos: ['Zé'],
        lat: -23.5,
        lng: -46.6,
      );
      expect(parceiro.apelidos, ['Zé']);
      expect(() => parceiro.apelidos.add('Outro'), throwsUnsupportedError);

      final compra = Compra(
        ownerId: 'o1',
        viagemId: 'v1',
        parceiroId: 'p1',
        quantidade: 10,
        precoUnitCentavos: 200,
      );
      expect(compra.status, pendente);
      expect(compra.origem, origemLancamentoNormal);

      final venda = Venda(
        ownerId: 'o1',
        viagemId: 'v1',
        parceiroId: 'p1',
        quantidade: 5,
        precoUnitCentavos: 300,
      );
      expect(venda.valorPagoCentavos, 0);

      final pagamento = Pagamento(
        ownerId: 'o1',
        vendaId: 'vd1',
        valorCentavos: 1500,
        data: '2026-11-30',
      );
      expect(pagamento.origem, origemManual);
      expect(pagamento.status, pendente);

      final perda = Perda(ownerId: 'o1', viagemId: 'v1', quantidade: 2);
      expect(perda.origem, origemLancamentoNormal);
      expect(perda.valorCentavos, 0);

      final parametros = Parametros(
        ownerId: 'o1',
        precoVendaEsperadoCentavos: 325,
        custoRotaCentavos: 138000,
        perdaMinBps: 200,
        perdaMaxBps: 700,
      );
      expect(parametros.perdaMaxBps, 700);

      const produto = Produto(ownerId: 'o1', nome: 'Tomate', unidade: 'cx');
      expect(produto.ownerId, 'o1');

      expect(
        () => Compra(
          ownerId: 'o1',
          viagemId: 'v1',
          parceiroId: 'p1',
          quantidade: -1,
          precoUnitCentavos: 200,
        ),
        throwsArgumentError,
      );
      expect(
        () => Venda(
          ownerId: 'o1',
          viagemId: 'v1',
          parceiroId: 'p1',
          quantidade: -1,
          precoUnitCentavos: 300,
        ),
        throwsArgumentError,
      );
      expect(
        () => Perda(ownerId: 'o1', viagemId: 'v1', quantidade: -1),
        throwsArgumentError,
      );
      expect(
        () => Perda(
          ownerId: 'o1',
          viagemId: 'v1',
          quantidade: 1,
          valorCentavos: -1,
        ),
        throwsArgumentError,
      );
      expect(
        () => Viagem(
          ownerId: 'o1',
          data: '2026-11-30',
          origem: 'CEASA',
          status: 'pausada',
        ),
        throwsArgumentError,
      );
      expect(
        () => Parceiro(ownerId: 'o1', tipo: 'motorista', nome: 'Carlos'),
        throwsArgumentError,
      );
      expect(
        () => Pagamento(
          ownerId: 'o1',
          vendaId: 'vd1',
          valorCentavos: 100,
          data: '2026-11-30',
          origem: 'boleto',
        ),
        throwsArgumentError,
      );
      expect(
        () => Parametros(
          ownerId: 'o1',
          precoVendaEsperadoCentavos: 300,
          custoRotaCentavos: 1000,
          perdaMinBps: 0,
          perdaMaxBps: 10001,
        ),
        throwsArgumentError,
      );
    });

    test('radar valida entradas inválidas', () {
      expect(
        () => simularRadar(
          qtd: 0,
          precoCompraCentavos: 215,
          precoVendaCentavos: 325,
          custoRotaCentavos: 138000,
          perdaBps: 400,
        ),
        throwsArgumentError,
      );
      expect(
        () => simularRadar(
          qtd: 100,
          precoCompraCentavos: 215,
          precoVendaCentavos: 325,
          custoRotaCentavos: 138000,
          perdaBps: 10001,
        ),
        throwsArgumentError,
      );
      expect(
        () => simularRadar(
          qtd: 100,
          precoCompraCentavos: 215,
          precoVendaCentavos: 325,
          custoRotaCentavos: 138000,
          perdaBps: 400,
          perdaMinBps: -1,
        ),
        throwsArgumentError,
      );
    });

    test('matching bordas e desempate exatamente de 5 pontos', () {
      expect(
        normalizarNome('   Açaí   &   Cia., Ltda! '),
        'acai cia ltda',
      );
      expect(normalizarNome('...'), '');

      final vazio = encontrarParceiro('   ', const []);
      expect(vazio.parceiro, isNull);
      expect(vazio.score, 0);
      expect(vazio.ambiguo, isFalse);

      final semLista = encontrarParceiro('João', const []);
      expect(semLista.parceiro, isNull);
      expect(semLista.score, 0);
      expect(semLista.ambiguo, isFalse);

      final semNorm = Parceiro(
        id: 'p1',
        ownerId: 'o1',
        tipo: tipoCliente,
        nome: 'Açougue Bom Boi',
      );
      final res = encontrarParceiro('acougue bom boi', [semNorm]);
      expect(res.parceiro, semNorm);
      expect(res.score, 100);
      expect(res.ambiguo, isFalse);

      final c1 = Parceiro(
        id: 'c1',
        ownerId: 'o1',
        tipo: tipoCliente,
        nome: 'Carlos Alberto',
      );
      final c2 = Parceiro(
        id: 'c2',
        ownerId: 'o1',
        tipo: tipoCliente,
        nome: 'Carlos Alberto Junior',
      );
      final resDif = encontrarParceiro('Carlos Alberto', [c1, c2], limiar: 85);
      expect(resDif.parceiro, c1);
      expect(resDif.score, 100);
      expect(resDif.candidatos[1].score, 90);
      expect(resDif.ambiguo, isFalse);
    });

    test('calcularMetricasViagem e transferência entre viagens', () {
      final comprasV1 = [
        Compra(
          ownerId: 'o1',
          viagemId: 'v1',
          parceiroId: 'f1',
          quantidade: 1000,
          precoUnitCentavos: 200,
          status: confirmado,
        ),
      ];
      final vendasV1 = [
        Venda(
          ownerId: 'o1',
          viagemId: 'v1',
          parceiroId: 'c1',
          quantidade: 700,
          precoUnitCentavos: 300,
          valorPagoCentavos: 150000,
          status: confirmado,
        ),
      ];
      final gastosV1 = [
        Gasto(
          ownerId: 'o1',
          viagemId: 'v1',
          categoria: 'frete',
          valorCentavos: 20000,
          status: confirmado,
        ),
      ];
      final perdasV1 = [
        Perda(
          ownerId: 'o1',
          viagemId: 'v1',
          quantidade: 50,
          motivo: 'avaria',
          status: confirmado,
        ),
      ];

      final mParcial = calcularMetricasViagem(
        compras: comprasV1,
        vendas: vendasV1,
        gastos: gastosV1,
        perdas: perdasV1,
        viagemId: 'v1',
      );
      expect(mParcial.resumo.estoque, 250);
      expect(mParcial.resumo.lucroCentavos, -10000);
      expect(mParcial.totalRecebidoVendasCentavos, 150000);
      expect(mParcial.totalFiadoVendasCentavos, 60000);
      expect(mParcial.custoMedioUnitCentavos, 200);
      expect(mParcial.valorEstoqueCustoCentavos, 50000);
      expect(mParcial.precoEmpateRestanteCentavos, 40);

      final transf = calcularTransferenciaSobra(
        compras: comprasV1,
        vendas: vendasV1,
        perdas: perdasV1,
        viagemId: 'v1',
        produtoOrigem: 'Manga',
        produtoDestino: 'Manga',
      );
      expect(transf.qtdSobra, 250);
      expect(transf.custoMedioUnitCentavos, 200);
      expect(transf.custoSobraCentavos, 50000);
      expect(transf.produtosCompativeis, isTrue);
      expect(produtosSaoCompativeis('Manga', 'Banana'), isFalse);

      final saidaV1 = Perda(
        ownerId: 'o1',
        viagemId: 'v1',
        quantidade: transf.qtdSobra,
        motivo: 'transferencia para v2',
        status: confirmado,
        origem: origemLancamentoTransferencia,
        valorCentavos: transf.custoSobraCentavos,
      );
      final entradaV2 = Compra(
        ownerId: 'o1',
        viagemId: 'v2',
        parceiroId: 'transferencia',
        quantidade: transf.qtdSobra,
        precoUnitCentavos: transf.custoMedioUnitCentavos,
        status: confirmado,
        origem: origemLancamentoTransferencia,
      );
      final vendasV2 = [
        Venda(
          ownerId: 'o1',
          viagemId: 'v2',
          parceiroId: 'c2',
          quantidade: 250,
          precoUnitCentavos: 320,
          status: confirmado,
        ),
      ];

      final todasCompras = [...comprasV1, entradaV2];
      final todasVendas = [...vendasV1, ...vendasV2];
      final todasPerdas = [...perdasV1, saidaV1];

      final metricasV1 = calcularMetricasViagem(
        compras: todasCompras,
        vendas: todasVendas,
        gastos: gastosV1,
        perdas: todasPerdas,
        viagemId: 'v1',
      );
      expect(metricasV1.qtdPerdida, 50);
      expect(metricasV1.qtdTransferida, 250);
      expect(metricasV1.totalTransferenciasSaidaCentavos, 50000);
      expect(metricasV1.resumo.estoque, 0);
      expect(metricasV1.resumo.lucroCentavos, 40000);
      expect(metricasV1.precoEmpateRestanteCentavos, isNull);

      final resumoGeral = resumirViagem(
        compras: todasCompras,
        vendas: todasVendas,
        gastos: gastosV1,
        perdas: todasPerdas,
        viagemId: null,
      );
      expect(resumoGeral.lucroCentavos, 70000);
      expect(resumoGeral.estoque, 0);
    });
  });
}
