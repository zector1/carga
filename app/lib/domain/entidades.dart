/// Entidades imutáveis de domínio do sistema Carga.
library;

const String pendente = 'pendente';
const String confirmado = 'confirmado';
const String cancelado = 'cancelado';
const Set<String> statusLancamento = {pendente, confirmado, cancelado};

const String viagemAberta = 'aberta';
const String viagemEncerrada = 'encerrada';
const Set<String> statusViagem = {viagemAberta, viagemEncerrada};

const String tipoCliente = 'cliente';
const String tipoFornecedor = 'fornecedor';
const Set<String> tiposParceiro = {tipoCliente, tipoFornecedor};

const String origemManual = 'manual';
const String origemPix = 'pix';
const Set<String> origensPagamento = {origemManual, origemPix};

const String origemLancamentoNormal = 'normal';
const String origemLancamentoTransferencia = 'transferencia';
const Set<String> origensLancamento = {
  origemLancamentoNormal,
  origemLancamentoTransferencia,
};

int _validarNaoNegativo(int valor, String nome) {
  if (valor < 0) {
    throw ArgumentError.value(valor, nome, 'deve ser >= 0');
  }
  return valor;
}

int _validarBps(int valor, String nome) {
  _validarNaoNegativo(valor, nome);
  if (valor > 10000) {
    throw ArgumentError.value(valor, nome, 'deve estar entre 0 e 10000');
  }
  return valor;
}

String _validarOpcao(String valor, Set<String> opcoes, String nome) {
  if (!opcoes.contains(valor)) {
    final permitidos = (opcoes.toList()..sort()).join(', ');
    throw ArgumentError.value(valor, nome, 'inválido (permitidos: $permitidos)');
  }
  return valor;
}

bool _listasIguais(List<String> a, List<String> b) {
  if (identical(a, b)) return true;
  if (a.length != b.length) return false;
  for (var i = 0; i < a.length; i++) {
    if (a[i] != b[i]) return false;
  }
  return true;
}

/// Representa uma viagem de carga.
class Viagem {
  final String ownerId;
  final String data;
  final String origem;
  final String status;
  final String? id;
  final String? produto;
  final String? unidade;

  Viagem({
    required this.ownerId,
    required this.data,
    required this.origem,
    String status = viagemAberta,
    this.id,
    this.produto,
    this.unidade,
  }) : status = _validarOpcao(status, statusViagem, 'status');

  factory Viagem.fromJson(Map<String, dynamic> json) => Viagem(
        ownerId: json['owner_id'] as String,
        data: json['data'] as String,
        origem: json['origem'] as String,
        status: (json['status'] as String?) ?? viagemAberta,
        id: json['id'] as String?,
        produto: json['produto'] as String?,
        unidade: json['unidade'] as String?,
      );

  Map<String, dynamic> toJson() => {
        'owner_id': ownerId,
        'data': data,
        'origem': origem,
        'status': status,
        if (id != null) 'id': id,
        if (produto != null) 'produto': produto,
        if (unidade != null) 'unidade': unidade,
      };

  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      other is Viagem &&
          ownerId == other.ownerId &&
          data == other.data &&
          origem == other.origem &&
          status == other.status &&
          id == other.id &&
          produto == other.produto &&
          unidade == other.unidade;

  @override
  int get hashCode =>
      Object.hash(ownerId, data, origem, status, id, produto, unidade);
}

/// Representa um cliente ou fornecedor.
class Parceiro {
  final String ownerId;
  final String tipo;
  final String nome;
  final String nomeNormalizado;
  final List<String> apelidos;
  final String? telefone;
  final double? lat;
  final double? lng;
  final String? id;

  Parceiro({
    required this.ownerId,
    required String tipo,
    required this.nome,
    this.nomeNormalizado = '',
    List<String> apelidos = const [],
    this.telefone,
    this.lat,
    this.lng,
    this.id,
  })  : tipo = _validarOpcao(tipo, tiposParceiro, 'tipo'),
        apelidos = List<String>.unmodifiable(apelidos);

  factory Parceiro.fromJson(Map<String, dynamic> json) => Parceiro(
        ownerId: json['owner_id'] as String,
        tipo: json['tipo'] as String,
        nome: json['nome'] as String,
        nomeNormalizado: (json['nome_normalizado'] as String?) ?? '',
        apelidos: (json['apelidos'] as List<dynamic>? ?? const [])
            .map((e) => e as String)
            .toList(),
        telefone: json['telefone'] as String?,
        lat: (json['lat'] as num?)?.toDouble(),
        lng: (json['lng'] as num?)?.toDouble(),
        id: json['id'] as String?,
      );

  Map<String, dynamic> toJson() => {
        'owner_id': ownerId,
        'tipo': tipo,
        'nome': nome,
        'nome_normalizado': nomeNormalizado,
        'apelidos': apelidos,
        if (telefone != null) 'telefone': telefone,
        if (lat != null) 'lat': lat,
        if (lng != null) 'lng': lng,
        if (id != null) 'id': id,
      };

  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      other is Parceiro &&
          ownerId == other.ownerId &&
          tipo == other.tipo &&
          nome == other.nome &&
          nomeNormalizado == other.nomeNormalizado &&
          _listasIguais(apelidos, other.apelidos) &&
          telefone == other.telefone &&
          lat == other.lat &&
          lng == other.lng &&
          id == other.id;

  @override
  int get hashCode => Object.hash(
        ownerId,
        tipo,
        nome,
        nomeNormalizado,
        Object.hashAll(apelidos),
        telefone,
        lat,
        lng,
        id,
      );
}

/// Lançamento de compra de mercadoria.
class Compra {
  final String ownerId;
  final String viagemId;
  final String parceiroId;
  final int quantidade;
  final int precoUnitCentavos;
  final String status;
  final String? id;
  final String origem;

  Compra({
    required this.ownerId,
    required this.viagemId,
    required this.parceiroId,
    required int quantidade,
    required this.precoUnitCentavos,
    String status = pendente,
    this.id,
    String origem = origemLancamentoNormal,
  })  : quantidade = _validarNaoNegativo(quantidade, 'quantidade'),
        status = _validarOpcao(status, statusLancamento, 'status'),
        origem = _validarOpcao(origem, origensLancamento, 'origem');

  factory Compra.fromJson(Map<String, dynamic> json) => Compra(
        ownerId: json['owner_id'] as String,
        viagemId: json['viagem_id'] as String,
        parceiroId: json['parceiro_id'] as String,
        quantidade: json['quantidade'] as int,
        precoUnitCentavos: json['preco_unit_centavos'] as int,
        status: (json['status'] as String?) ?? pendente,
        id: json['id'] as String?,
        origem: (json['origem'] as String?) ?? origemLancamentoNormal,
      );

  Map<String, dynamic> toJson() => {
        'owner_id': ownerId,
        'viagem_id': viagemId,
        'parceiro_id': parceiroId,
        'quantidade': quantidade,
        'preco_unit_centavos': precoUnitCentavos,
        'status': status,
        if (id != null) 'id': id,
        'origem': origem,
      };

  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      other is Compra &&
          ownerId == other.ownerId &&
          viagemId == other.viagemId &&
          parceiroId == other.parceiroId &&
          quantidade == other.quantidade &&
          precoUnitCentavos == other.precoUnitCentavos &&
          status == other.status &&
          id == other.id &&
          origem == other.origem;

  @override
  int get hashCode => Object.hash(
        ownerId,
        viagemId,
        parceiroId,
        quantidade,
        precoUnitCentavos,
        status,
        id,
        origem,
      );
}

/// Lançamento de gasto operacional da viagem.
class Gasto {
  final String ownerId;
  final String viagemId;
  final String categoria;
  final int valorCentavos;
  final String? comprovanteFileId;
  final String status;
  final String? id;

  Gasto({
    required this.ownerId,
    required this.viagemId,
    required this.categoria,
    required this.valorCentavos,
    this.comprovanteFileId,
    String status = pendente,
    this.id,
  }) : status = _validarOpcao(status, statusLancamento, 'status');

  factory Gasto.fromJson(Map<String, dynamic> json) => Gasto(
        ownerId: json['owner_id'] as String,
        viagemId: json['viagem_id'] as String,
        categoria: json['categoria'] as String,
        valorCentavos: json['valor_centavos'] as int,
        comprovanteFileId: json['comprovante_file_id'] as String?,
        status: (json['status'] as String?) ?? pendente,
        id: json['id'] as String?,
      );

  Map<String, dynamic> toJson() => {
        'owner_id': ownerId,
        'viagem_id': viagemId,
        'categoria': categoria,
        'valor_centavos': valorCentavos,
        if (comprovanteFileId != null) 'comprovante_file_id': comprovanteFileId,
        'status': status,
        if (id != null) 'id': id,
      };

  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      other is Gasto &&
          ownerId == other.ownerId &&
          viagemId == other.viagemId &&
          categoria == other.categoria &&
          valorCentavos == other.valorCentavos &&
          comprovanteFileId == other.comprovanteFileId &&
          status == other.status &&
          id == other.id;

  @override
  int get hashCode => Object.hash(
        ownerId,
        viagemId,
        categoria,
        valorCentavos,
        comprovanteFileId,
        status,
        id,
      );
}

/// Lançamento de venda de mercadoria.
class Venda {
  final String ownerId;
  final String viagemId;
  final String parceiroId;
  final int quantidade;
  final int precoUnitCentavos;
  final int valorPagoCentavos;
  final String? vencimento;
  final String status;
  final String? id;

  Venda({
    required this.ownerId,
    required this.viagemId,
    required this.parceiroId,
    required int quantidade,
    required this.precoUnitCentavos,
    this.valorPagoCentavos = 0,
    this.vencimento,
    String status = pendente,
    this.id,
  })  : quantidade = _validarNaoNegativo(quantidade, 'quantidade'),
        status = _validarOpcao(status, statusLancamento, 'status');

  factory Venda.fromJson(Map<String, dynamic> json) => Venda(
        ownerId: json['owner_id'] as String,
        viagemId: json['viagem_id'] as String,
        parceiroId: json['parceiro_id'] as String,
        quantidade: json['quantidade'] as int,
        precoUnitCentavos: json['preco_unit_centavos'] as int,
        valorPagoCentavos: (json['valor_pago_centavos'] as int?) ?? 0,
        vencimento: json['vencimento'] as String?,
        status: (json['status'] as String?) ?? pendente,
        id: json['id'] as String?,
      );

  Map<String, dynamic> toJson() => {
        'owner_id': ownerId,
        'viagem_id': viagemId,
        'parceiro_id': parceiroId,
        'quantidade': quantidade,
        'preco_unit_centavos': precoUnitCentavos,
        'valor_pago_centavos': valorPagoCentavos,
        if (vencimento != null) 'vencimento': vencimento,
        'status': status,
        if (id != null) 'id': id,
      };

  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      other is Venda &&
          ownerId == other.ownerId &&
          viagemId == other.viagemId &&
          parceiroId == other.parceiroId &&
          quantidade == other.quantidade &&
          precoUnitCentavos == other.precoUnitCentavos &&
          valorPagoCentavos == other.valorPagoCentavos &&
          vencimento == other.vencimento &&
          status == other.status &&
          id == other.id;

  @override
  int get hashCode => Object.hash(
        ownerId,
        viagemId,
        parceiroId,
        quantidade,
        precoUnitCentavos,
        valorPagoCentavos,
        vencimento,
        status,
        id,
      );
}

/// Pagamento recebido referente a uma venda.
class Pagamento {
  final String ownerId;
  final String vendaId;
  final int valorCentavos;
  final String data;
  final String origem;
  final String? id;
  final String? parceiroId;
  final String status;

  Pagamento({
    required this.ownerId,
    required this.vendaId,
    required this.valorCentavos,
    required this.data,
    String origem = origemManual,
    this.id,
    this.parceiroId,
    String status = pendente,
  })  : origem = _validarOpcao(origem, origensPagamento, 'origem'),
        status = _validarOpcao(status, statusLancamento, 'status');

  factory Pagamento.fromJson(Map<String, dynamic> json) => Pagamento(
        ownerId: json['owner_id'] as String,
        vendaId: json['venda_id'] as String,
        valorCentavos: json['valor_centavos'] as int,
        data: json['data'] as String,
        origem: (json['origem'] as String?) ?? origemManual,
        id: json['id'] as String?,
        parceiroId: json['parceiro_id'] as String?,
        status: (json['status'] as String?) ?? pendente,
      );

  Map<String, dynamic> toJson() => {
        'owner_id': ownerId,
        'venda_id': vendaId,
        'valor_centavos': valorCentavos,
        'data': data,
        'origem': origem,
        if (id != null) 'id': id,
        if (parceiroId != null) 'parceiro_id': parceiroId,
        'status': status,
      };

  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      other is Pagamento &&
          ownerId == other.ownerId &&
          vendaId == other.vendaId &&
          valorCentavos == other.valorCentavos &&
          data == other.data &&
          origem == other.origem &&
          id == other.id &&
          parceiroId == other.parceiroId &&
          status == other.status;

  @override
  int get hashCode => Object.hash(
        ownerId,
        vendaId,
        valorCentavos,
        data,
        origem,
        id,
        parceiroId,
        status,
      );
}

/// Registro de perda/quebra de mercadoria.
class Perda {
  final String ownerId;
  final String viagemId;
  final int quantidade;
  final String motivo;
  final String status;
  final String? id;
  final String origem;
  final int valorCentavos;

  Perda({
    required this.ownerId,
    required this.viagemId,
    required int quantidade,
    this.motivo = '',
    String status = pendente,
    this.id,
    String origem = origemLancamentoNormal,
    int valorCentavos = 0,
  })  : quantidade = _validarNaoNegativo(quantidade, 'quantidade'),
        status = _validarOpcao(status, statusLancamento, 'status'),
        origem = _validarOpcao(origem, origensLancamento, 'origem'),
        valorCentavos = _validarNaoNegativo(valorCentavos, 'valorCentavos');

  factory Perda.fromJson(Map<String, dynamic> json) => Perda(
        ownerId: json['owner_id'] as String,
        viagemId: json['viagem_id'] as String,
        quantidade: json['quantidade'] as int,
        motivo: (json['motivo'] as String?) ?? '',
        status: (json['status'] as String?) ?? pendente,
        id: json['id'] as String?,
        origem: (json['origem'] as String?) ?? origemLancamentoNormal,
        valorCentavos: (json['valor_centavos'] as int?) ?? 0,
      );

  Map<String, dynamic> toJson() => {
        'owner_id': ownerId,
        'viagem_id': viagemId,
        'quantidade': quantidade,
        'motivo': motivo,
        'status': status,
        if (id != null) 'id': id,
        'origem': origem,
        'valor_centavos': valorCentavos,
      };

  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      other is Perda &&
          ownerId == other.ownerId &&
          viagemId == other.viagemId &&
          quantidade == other.quantidade &&
          motivo == other.motivo &&
          status == other.status &&
          id == other.id &&
          origem == other.origem &&
          valorCentavos == other.valorCentavos;

  @override
  int get hashCode => Object.hash(
        ownerId,
        viagemId,
        quantidade,
        motivo,
        status,
        id,
        origem,
        valorCentavos,
      );
}

/// Parâmetros padrão do Radar de Preço e Margem.
class Parametros {
  final String ownerId;
  final int precoVendaEsperadoCentavos;
  final int custoRotaCentavos;
  final int perdaMinBps;
  final int perdaMaxBps;
  final String? id;

  Parametros({
    required this.ownerId,
    required this.precoVendaEsperadoCentavos,
    required this.custoRotaCentavos,
    required int perdaMinBps,
    required int perdaMaxBps,
    this.id,
  })  : perdaMinBps = _validarBps(perdaMinBps, 'perdaMinBps'),
        perdaMaxBps = _validarBps(perdaMaxBps, 'perdaMaxBps');

  factory Parametros.fromJson(Map<String, dynamic> json) => Parametros(
        ownerId: json['owner_id'] as String,
        precoVendaEsperadoCentavos: json['preco_venda_esperado_centavos'] as int,
        custoRotaCentavos: json['custo_rota_centavos'] as int,
        perdaMinBps: json['perda_min_bps'] as int,
        perdaMaxBps: json['perda_max_bps'] as int,
        id: json['id'] as String?,
      );

  Map<String, dynamic> toJson() => {
        'owner_id': ownerId,
        'preco_venda_esperado_centavos': precoVendaEsperadoCentavos,
        'custo_rota_centavos': custoRotaCentavos,
        'perda_min_bps': perdaMinBps,
        'perda_max_bps': perdaMaxBps,
        if (id != null) 'id': id,
      };

  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      other is Parametros &&
          ownerId == other.ownerId &&
          precoVendaEsperadoCentavos == other.precoVendaEsperadoCentavos &&
          custoRotaCentavos == other.custoRotaCentavos &&
          perdaMinBps == other.perdaMinBps &&
          perdaMaxBps == other.perdaMaxBps &&
          id == other.id;

  @override
  int get hashCode => Object.hash(
        ownerId,
        precoVendaEsperadoCentavos,
        custoRotaCentavos,
        perdaMinBps,
        perdaMaxBps,
        id,
      );
}

/// Produto negociado nas viagens.
class Produto {
  final String ownerId;
  final String nome;
  final String unidade;
  final String? id;

  const Produto({
    required this.ownerId,
    required this.nome,
    required this.unidade,
    this.id,
  });

  factory Produto.fromJson(Map<String, dynamic> json) => Produto(
        ownerId: json['owner_id'] as String,
        nome: json['nome'] as String,
        unidade: json['unidade'] as String,
        id: json['id'] as String?,
      );

  Map<String, dynamic> toJson() => {
        'owner_id': ownerId,
        'nome': nome,
        'unidade': unidade,
        if (id != null) 'id': id,
      };

  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      other is Produto &&
          ownerId == other.ownerId &&
          nome == other.nome &&
          unidade == other.unidade &&
          id == other.id;

  @override
  int get hashCode => Object.hash(ownerId, nome, unidade, id);
}

final RegExp _unidadeComLetraRegex = RegExp(r'[a-zA-ZÀ-ÿ]');

/// Normaliza uma unidade de medida e descarta valores sem letras (ex.: '8000').
String? normalizarUnidade(String? unidade) {
  if (unidade == null) return null;
  final limpa = unidade.trim().replaceAll(RegExp(r'\s+'), ' ');
  if (limpa.isEmpty || !_unidadeComLetraRegex.hasMatch(limpa)) {
    return null;
  }
  return limpa;
}
