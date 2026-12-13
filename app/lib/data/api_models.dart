/// Modelos tipados e serialização JSON para a API REST `/api/v1/*`.
///
/// Todos os valores monetários, quantidades e taxas em basis points (`bps`)
/// são representados estritamente como `int` (nunca `double`).
library;

import 'package:carga_app/domain/domain.dart';

/// Configuração de conexão com a API REST do Carga.
class ApiConfig {
  static const String defaultBaseUrl = 'http://10.0.2.2:8000';

  final String baseUrl;
  final String token;
  final String ownerId;

  const ApiConfig({
    this.baseUrl = defaultBaseUrl,
    this.token = '',
    this.ownerId = '',
  });

  /// Indica se há URL base e token preenchidos para autenticar na API.
  bool get isConfigured =>
      baseUrl.trim().isNotEmpty && token.trim().isNotEmpty;

  /// URL base sem barra final.
  String get normalizedBaseUrl {
    var url = baseUrl.trim();
    while (url.endsWith('/')) {
      url = url.substring(0, url.length - 1);
    }
    return url;
  }

  ApiConfig copyWith({
    String? baseUrl,
    String? token,
    String? ownerId,
  }) =>
      ApiConfig(
        baseUrl: baseUrl ?? this.baseUrl,
        token: token ?? this.token,
        ownerId: ownerId ?? this.ownerId,
      );

  factory ApiConfig.fromJson(Map<String, dynamic> json) => ApiConfig(
        baseUrl: (json['base_url'] as String?) ?? defaultBaseUrl,
        token: (json['token'] as String?) ?? '',
        ownerId: (json['owner_id'] as String?) ?? '',
      );

  Map<String, dynamic> toJson() => {
        'base_url': baseUrl,
        'token': token,
        'owner_id': ownerId,
      };

  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      other is ApiConfig &&
          baseUrl == other.baseUrl &&
          token == other.token &&
          ownerId == other.ownerId;

  @override
  int get hashCode => Object.hash(baseUrl, token, ownerId);

  @override
  String toString() =>
      'ApiConfig(baseUrl: $baseUrl, ownerId: $ownerId, hasToken: ${token.trim().isNotEmpty})';
}

/// Resposta do endpoint `GET /health`.
class HealthStatus {
  final bool ok;
  final String db;

  const HealthStatus({
    required this.ok,
    required this.db,
  });

  factory HealthStatus.fromJson(Map<String, dynamic> json) => HealthStatus(
        ok: (json['ok'] as bool?) ?? false,
        db: (json['db'] as String?) ?? '',
      );

  Map<String, dynamic> toJson() => {
        'ok': ok,
        'db': db,
      };

  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      other is HealthStatus && ok == other.ok && db == other.db;

  @override
  int get hashCode => Object.hash(ok, db);
}

/// Desserializa [ResumoViagem] a partir do JSON snake_case da API.
ResumoViagem resumoViagemFromJson(Map<String, dynamic> json) => ResumoViagem(
      totalComprasCentavos: json['total_compras_centavos'] as int,
      totalVendasCentavos: json['total_vendas_centavos'] as int,
      totalGastosCentavos: json['total_gastos_centavos'] as int,
      lucroCentavos: json['lucro_centavos'] as int,
      estoque: json['estoque'] as int,
    );

/// Serializa [ResumoViagem] para o JSON snake_case da API.
Map<String, dynamic> resumoViagemToJson(ResumoViagem resumo) => {
      'total_compras_centavos': resumo.totalComprasCentavos,
      'total_vendas_centavos': resumo.totalVendasCentavos,
      'total_gastos_centavos': resumo.totalGastosCentavos,
      'lucro_centavos': resumo.lucroCentavos,
      'estoque': resumo.estoque,
    };

/// Desserializa [MetricasViagem] a partir do JSON snake_case da API.
MetricasViagem metricasViagemFromJson(Map<String, dynamic> json) =>
    MetricasViagem(
      resumo: resumoViagemFromJson(json),
      qtdComprada: json['qtd_comprada'] as int,
      qtdVendida: json['qtd_vendida'] as int,
      qtdPerdida: json['qtd_perdida'] as int,
      totalRecebidoVendasCentavos:
          json['total_recebido_vendas_centavos'] as int,
      totalFiadoVendasCentavos: json['total_fiado_vendas_centavos'] as int,
      custoMedioUnitCentavos: json['custo_medio_unit_centavos'] as int,
      valorEstoqueCustoCentavos: json['valor_estoque_custo_centavos'] as int,
      precoEmpateRestanteCentavos:
          json['preco_empate_restante_centavos'] as int?,
      totalTransferenciasSaidaCentavos:
          (json['total_transferencias_saida_centavos'] as int?) ?? 0,
      qtdTransferida: (json['qtd_transferida'] as int?) ?? 0,
    );

/// Serializa [MetricasViagem] para o JSON snake_case da API.
Map<String, dynamic> metricasViagemToJson(MetricasViagem metricas) => {
      ...resumoViagemToJson(metricas.resumo),
      'qtd_comprada': metricas.qtdComprada,
      'qtd_vendida': metricas.qtdVendida,
      'qtd_perdida': metricas.qtdPerdida,
      'total_recebido_vendas_centavos': metricas.totalRecebidoVendasCentavos,
      'total_fiado_vendas_centavos': metricas.totalFiadoVendasCentavos,
      'custo_medio_unit_centavos': metricas.custoMedioUnitCentavos,
      'valor_estoque_custo_centavos': metricas.valorEstoqueCustoCentavos,
      'preco_empate_restante_centavos': metricas.precoEmpateRestanteCentavos,
      'total_transferencias_saida_centavos':
          metricas.totalTransferenciasSaidaCentavos,
      'qtd_transferida': metricas.qtdTransferida,
    };

/// Extensão de conveniência para serializar [ResumoViagem].
extension ResumoViagemJson on ResumoViagem {
  Map<String, dynamic> toJson() => resumoViagemToJson(this);
}

/// Extensão de conveniência para serializar [MetricasViagem].
extension MetricasViagemJson on MetricasViagem {
  Map<String, dynamic> toJson() => metricasViagemToJson(this);
}

/// Tipos possíveis de lançamento retornado na linha do tempo da viagem.
enum TipoLancamentoViagem {
  compra,
  venda,
  gasto,
  perda,
  pagamento;

  static TipoLancamentoViagem fromJson(String value) => switch (value) {
        'compra' => TipoLancamentoViagem.compra,
        'venda' => TipoLancamentoViagem.venda,
        'gasto' => TipoLancamentoViagem.gasto,
        'perda' => TipoLancamentoViagem.perda,
        'pagamento' => TipoLancamentoViagem.pagamento,
        _ => throw FormatException('Tipo de lançamento desconhecido: $value'),
      };
}

/// Item heterogêneo de lançamento em `GET /api/v1/viagens/atual`.
class LancamentoViagemItem {
  final String id;
  final TipoLancamentoViagem tipo;
  final String viagemId;
  final String? ownerId;
  final String? parceiroId;
  final String? parceiroNome;
  final int? quantidade;
  final int? precoUnitCentavos;
  final int? valorTotalCentavos;
  final int? valorPagoCentavos;
  final String? vencimento;
  final String? categoria;
  final int? valorCentavos;
  final String? motivo;
  final String? origem;
  final String? vendaId;
  final String? data;
  final String status;
  final String createdAt;

  const LancamentoViagemItem({
    required this.id,
    required this.tipo,
    required this.viagemId,
    this.ownerId,
    this.parceiroId,
    this.parceiroNome,
    this.quantidade,
    this.precoUnitCentavos,
    this.valorTotalCentavos,
    this.valorPagoCentavos,
    this.vencimento,
    this.categoria,
    this.valorCentavos,
    this.motivo,
    this.origem,
    this.vendaId,
    this.data,
    this.status = confirmado,
    this.createdAt = '',
  });

  /// Valor financeiro principal do lançamento em centavos inteiros.
  int get valorEfetivoCentavos {
    if (valorTotalCentavos != null) return valorTotalCentavos!;
    if (valorCentavos != null) return valorCentavos!;
    if (quantidade != null && precoUnitCentavos != null) {
      return quantidade! * precoUnitCentavos!;
    }
    return 0;
  }

  factory LancamentoViagemItem.fromJson(Map<String, dynamic> json) =>
      LancamentoViagemItem(
        id: (json['id'] as String?) ?? '',
        tipo: TipoLancamentoViagem.fromJson(json['tipo'] as String),
        viagemId: (json['viagem_id'] as String?) ?? '',
        ownerId: json['owner_id'] as String?,
        parceiroId: json['parceiro_id'] as String?,
        parceiroNome: json['parceiro_nome'] as String?,
        quantidade: json['quantidade'] as int?,
        precoUnitCentavos: json['preco_unit_centavos'] as int?,
        valorTotalCentavos: json['valor_total_centavos'] as int?,
        valorPagoCentavos: json['valor_pago_centavos'] as int?,
        vencimento: json['vencimento'] as String?,
        categoria: json['categoria'] as String?,
        valorCentavos: json['valor_centavos'] as int?,
        motivo: json['motivo'] as String?,
        origem: json['origem'] as String?,
        vendaId: json['venda_id'] as String?,
        data: json['data'] as String?,
        status: (json['status'] as String?) ?? confirmado,
        createdAt: (json['created_at'] as String?) ?? '',
      );

  Map<String, dynamic> toJson() => {
        'id': id,
        'tipo': tipo.name,
        'viagem_id': viagemId,
        if (ownerId != null) 'owner_id': ownerId,
        'parceiro_id': parceiroId,
        'parceiro_nome': parceiroNome,
        if (quantidade != null) 'quantidade': quantidade,
        if (precoUnitCentavos != null) 'preco_unit_centavos': precoUnitCentavos,
        if (valorTotalCentavos != null)
          'valor_total_centavos': valorTotalCentavos,
        if (valorPagoCentavos != null) 'valor_pago_centavos': valorPagoCentavos,
        if (vencimento != null) 'vencimento': vencimento,
        if (categoria != null) 'categoria': categoria,
        if (valorCentavos != null) 'valor_centavos': valorCentavos,
        if (motivo != null) 'motivo': motivo,
        if (origem != null) 'origem': origem,
        if (vendaId != null) 'venda_id': vendaId,
        if (data != null) 'data': data,
        'status': status,
        'created_at': createdAt,
      };

  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      other is LancamentoViagemItem &&
          id == other.id &&
          tipo == other.tipo &&
          viagemId == other.viagemId &&
          ownerId == other.ownerId &&
          parceiroId == other.parceiroId &&
          parceiroNome == other.parceiroNome &&
          quantidade == other.quantidade &&
          precoUnitCentavos == other.precoUnitCentavos &&
          valorTotalCentavos == other.valorTotalCentavos &&
          valorPagoCentavos == other.valorPagoCentavos &&
          vencimento == other.vencimento &&
          categoria == other.categoria &&
          valorCentavos == other.valorCentavos &&
          motivo == other.motivo &&
          origem == other.origem &&
          vendaId == other.vendaId &&
          data == other.data &&
          status == other.status &&
          createdAt == other.createdAt;

  @override
  int get hashCode => Object.hash(
        id,
        tipo,
        viagemId,
        ownerId,
        parceiroId,
        parceiroNome,
        quantidade,
        precoUnitCentavos,
        valorTotalCentavos,
        valorPagoCentavos,
        vencimento,
        categoria,
        valorCentavos,
        motivo,
        origem,
        vendaId,
        data,
        status,
        createdAt,
      );
}

/// Payload retornado por `GET /api/v1/viagens/atual`.
class ViagemAtualPayload {
  final Viagem? viagem;
  final MetricasViagem? metricas;
  final List<LancamentoViagemItem> lancamentos;
  final int fiadoTotalEmAbertoCentavos;

  ViagemAtualPayload({
    this.viagem,
    this.metricas,
    List<LancamentoViagemItem> lancamentos = const [],
    this.fiadoTotalEmAbertoCentavos = 0,
  }) : lancamentos = List<LancamentoViagemItem>.unmodifiable(lancamentos);

  bool get temViagemAberta => viagem != null;

  ViagemAtualPayload copyWith({
    Viagem? viagem,
    MetricasViagem? metricas,
    List<LancamentoViagemItem>? lancamentos,
    int? fiadoTotalEmAbertoCentavos,
  }) =>
      ViagemAtualPayload(
        viagem: viagem ?? this.viagem,
        metricas: metricas ?? this.metricas,
        lancamentos: lancamentos ?? this.lancamentos,
        fiadoTotalEmAbertoCentavos:
            fiadoTotalEmAbertoCentavos ?? this.fiadoTotalEmAbertoCentavos,
      );

  factory ViagemAtualPayload.fromJson(Map<String, dynamic> json) {
    final viagemJson = json['viagem'] as Map<String, dynamic>?;
    final metricasJson = json['metricas'] as Map<String, dynamic>?;
    final lancamentosJson = json['lancamentos'] as List<dynamic>? ?? const [];

    return ViagemAtualPayload(
      viagem: viagemJson != null ? Viagem.fromJson(viagemJson) : null,
      metricas:
          metricasJson != null ? metricasViagemFromJson(metricasJson) : null,
      lancamentos: lancamentosJson
          .map((e) => LancamentoViagemItem.fromJson(e as Map<String, dynamic>))
          .toList(),
      fiadoTotalEmAbertoCentavos:
          (json['fiado_total_em_aberto_centavos'] as int?) ?? 0,
    );
  }

  Map<String, dynamic> toJson() => {
        'viagem': viagem?.toJson(),
        'metricas': metricas != null ? metricasViagemToJson(metricas!) : null,
        'lancamentos': lancamentos.map((e) => e.toJson()).toList(),
        'fiado_total_em_aberto_centavos': fiadoTotalEmAbertoCentavos,
      };

  @override
  bool operator ==(Object other) {
    if (identical(this, other)) return true;
    if (other is! ViagemAtualPayload) return false;
    if (viagem != other.viagem ||
        metricas != other.metricas ||
        fiadoTotalEmAbertoCentavos != other.fiadoTotalEmAbertoCentavos ||
        lancamentos.length != other.lancamentos.length) {
      return false;
    }
    for (var i = 0; i < lancamentos.length; i++) {
      if (lancamentos[i] != other.lancamentos[i]) return false;
    }
    return true;
  }

  @override
  int get hashCode => Object.hash(
        viagem,
        metricas,
        Object.hashAll(lancamentos),
        fiadoTotalEmAbertoCentavos,
      );
}

/// Item da lista retornada por `GET /api/v1/viagens`.
class ViagemHistoricoItem {
  final Viagem viagem;
  final ResumoViagem resumo;
  final MetricasViagem metricas;
  final List<LancamentoViagemItem> lancamentos;

  ViagemHistoricoItem({
    required this.viagem,
    required this.resumo,
    required this.metricas,
    List<LancamentoViagemItem> lancamentos = const [],
  }) : lancamentos = List<LancamentoViagemItem>.unmodifiable(lancamentos);

  factory ViagemHistoricoItem.fromJson(Map<String, dynamic> json) {
    final viagemMap = json['viagem'] is Map<String, dynamic>
        ? json['viagem'] as Map<String, dynamic>
        : json;
    final lancamentosJson = json['lancamentos'] as List<dynamic>? ?? const [];
    return ViagemHistoricoItem(
      viagem: Viagem.fromJson(viagemMap),
      resumo: resumoViagemFromJson(json['resumo'] as Map<String, dynamic>),
      metricas:
          metricasViagemFromJson(json['metricas'] as Map<String, dynamic>),
      lancamentos: lancamentosJson
          .map((e) => LancamentoViagemItem.fromJson(e as Map<String, dynamic>))
          .toList(),
    );
  }

  Map<String, dynamic> toJson() => {
        ...viagem.toJson(),
        'resumo': resumoViagemToJson(resumo),
        'metricas': metricasViagemToJson(metricas),
        'lancamentos': lancamentos.map((e) => e.toJson()).toList(),
      };

  @override
  bool operator ==(Object other) {
    if (identical(this, other)) return true;
    if (other is! ViagemHistoricoItem) return false;
    if (viagem != other.viagem ||
        resumo != other.resumo ||
        metricas != other.metricas ||
        lancamentos.length != other.lancamentos.length) {
      return false;
    }
    for (var i = 0; i < lancamentos.length; i++) {
      if (lancamentos[i] != other.lancamentos[i]) return false;
    }
    return true;
  }

  @override
  int get hashCode => Object.hash(
        viagem,
        resumo,
        metricas,
        Object.hashAll(lancamentos),
      );
}

/// Consolidado de fiado de um cliente em `GET /api/v1/fiado`.
class ClienteFiadoItem {
  final String parceiroId;
  final String nome;
  final String? telefone;
  final int totalVendidoCentavos;
  final int totalPagoNaVendaCentavos;
  final int totalPagamentosCentavos;
  final int saldoDevedorCentavos;
  final int creditoCentavos;

  const ClienteFiadoItem({
    required this.parceiroId,
    required this.nome,
    this.telefone,
    required this.totalVendidoCentavos,
    required this.totalPagoNaVendaCentavos,
    required this.totalPagamentosCentavos,
    required this.saldoDevedorCentavos,
    this.creditoCentavos = 0,
  });

  /// Total já pago pelo cliente (na venda + pagamentos posteriores) em centavos.
  int get totalPagoCentavos =>
      totalPagoNaVendaCentavos + totalPagamentosCentavos;

  factory ClienteFiadoItem.fromJson(Map<String, dynamic> json) =>
      ClienteFiadoItem(
        parceiroId: json['parceiro_id'] as String,
        nome: json['nome'] as String,
        telefone: json['telefone'] as String?,
        totalVendidoCentavos: json['total_vendido_centavos'] as int,
        totalPagoNaVendaCentavos:
            (json['total_pago_na_venda_centavos'] as int?) ?? 0,
        totalPagamentosCentavos:
            (json['total_pagamentos_centavos'] as int?) ?? 0,
        saldoDevedorCentavos: json['saldo_devedor_centavos'] as int,
        creditoCentavos: (json['credito_centavos'] as int?) ?? 0,
      );

  Map<String, dynamic> toJson() => {
        'parceiro_id': parceiroId,
        'nome': nome,
        'telefone': telefone,
        'total_vendido_centavos': totalVendidoCentavos,
        'total_pago_na_venda_centavos': totalPagoNaVendaCentavos,
        'total_pagamentos_centavos': totalPagamentosCentavos,
        'saldo_devedor_centavos': saldoDevedorCentavos,
        'credito_centavos': creditoCentavos,
      };

  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      other is ClienteFiadoItem &&
          parceiroId == other.parceiroId &&
          nome == other.nome &&
          telefone == other.telefone &&
          totalVendidoCentavos == other.totalVendidoCentavos &&
          totalPagoNaVendaCentavos == other.totalPagoNaVendaCentavos &&
          totalPagamentosCentavos == other.totalPagamentosCentavos &&
          saldoDevedorCentavos == other.saldoDevedorCentavos &&
          creditoCentavos == other.creditoCentavos;

  @override
  int get hashCode => Object.hash(
        parceiroId,
        nome,
        telefone,
        totalVendidoCentavos,
        totalPagoNaVendaCentavos,
        totalPagamentosCentavos,
        saldoDevedorCentavos,
        creditoCentavos,
      );
}

/// Payload retornado por `GET /api/v1/fiado`.
class FiadoPayload {
  final int totalEmAbertoCentavos;
  final List<ClienteFiadoItem> clientes;

  FiadoPayload({
    this.totalEmAbertoCentavos = 0,
    List<ClienteFiadoItem> clientes = const [],
  }) : clientes = List<ClienteFiadoItem>.unmodifiable(clientes);

  factory FiadoPayload.fromJson(Map<String, dynamic> json) => FiadoPayload(
        totalEmAbertoCentavos: (json['total_em_aberto_centavos'] as int?) ?? 0,
        clientes: (json['clientes'] as List<dynamic>? ?? const [])
            .map((e) => ClienteFiadoItem.fromJson(e as Map<String, dynamic>))
            .toList(),
      );

  Map<String, dynamic> toJson() => {
        'total_em_aberto_centavos': totalEmAbertoCentavos,
        'clientes': clientes.map((e) => e.toJson()).toList(),
      };

  @override
  bool operator ==(Object other) {
    if (identical(this, other)) return true;
    if (other is! FiadoPayload) return false;
    if (totalEmAbertoCentavos != other.totalEmAbertoCentavos ||
        clientes.length != other.clientes.length) {
      return false;
    }
    for (var i = 0; i < clientes.length; i++) {
      if (clientes[i] != other.clientes[i]) return false;
    }
    return true;
  }

  @override
  int get hashCode =>
      Object.hash(totalEmAbertoCentavos, Object.hashAll(clientes));
}

/// Corpo da requisição `POST /api/v1/compras` para fechar compra pelo Radar.
class FecharCompraInput {
  final int quantidade;
  final int precoUnitCentavos;
  final String? parceiroId;
  final String? parceiroNome;
  final String? produto;
  final String? unidade;
  final String? origemViagem;

  const FecharCompraInput({
    required this.quantidade,
    required this.precoUnitCentavos,
    this.parceiroId,
    this.parceiroNome,
    this.produto,
    this.unidade,
    this.origemViagem,
  });

  factory FecharCompraInput.fromJson(Map<String, dynamic> json) =>
      FecharCompraInput(
        quantidade: json['quantidade'] as int,
        precoUnitCentavos: json['preco_unit_centavos'] as int,
        parceiroId: json['parceiro_id'] as String?,
        parceiroNome: json['parceiro_nome'] as String?,
        produto: json['produto'] as String?,
        unidade: json['unidade'] as String?,
        origemViagem: json['origem_viagem'] as String?,
      );

  Map<String, dynamic> toJson() => {
        'quantidade': quantidade,
        'preco_unit_centavos': precoUnitCentavos,
        if (parceiroId != null && parceiroId!.trim().isNotEmpty)
          'parceiro_id': parceiroId!.trim(),
        if (parceiroNome != null && parceiroNome!.trim().isNotEmpty)
          'parceiro_nome': parceiroNome!.trim(),
        if (produto != null && produto!.trim().isNotEmpty)
          'produto': produto!.trim(),
        if (unidade != null && unidade!.trim().isNotEmpty)
          'unidade': unidade!.trim(),
        if (origemViagem != null && origemViagem!.trim().isNotEmpty)
          'origem_viagem': origemViagem!.trim(),
      };

  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      other is FecharCompraInput &&
          quantidade == other.quantidade &&
          precoUnitCentavos == other.precoUnitCentavos &&
          parceiroId == other.parceiroId &&
          parceiroNome == other.parceiroNome &&
          produto == other.produto &&
          unidade == other.unidade &&
          origemViagem == other.origemViagem;

  @override
  int get hashCode => Object.hash(
        quantidade,
        precoUnitCentavos,
        parceiroId,
        parceiroNome,
        produto,
        unidade,
        origemViagem,
      );
}

/// Resposta de `POST /api/v1/compras`.
class FecharCompraResponse {
  final bool ok;
  final Compra compra;
  final Viagem viagem;
  final MetricasViagem metricas;
  final LancamentoViagemItem lancamento;

  const FecharCompraResponse({
    required this.ok,
    required this.compra,
    required this.viagem,
    required this.metricas,
    required this.lancamento,
  });

  factory FecharCompraResponse.fromJson(Map<String, dynamic> json) {
    final compraJson = json['compra'] as Map<String, dynamic>;
    return FecharCompraResponse(
      ok: (json['ok'] as bool?) ?? true,
      compra: Compra.fromJson(compraJson),
      viagem: Viagem.fromJson(json['viagem'] as Map<String, dynamic>),
      metricas:
          metricasViagemFromJson(json['metricas'] as Map<String, dynamic>),
      lancamento: LancamentoViagemItem.fromJson(compraJson),
    );
  }

  Map<String, dynamic> toJson() => {
        'ok': ok,
        'compra': lancamento.toJson(),
        'viagem': viagem.toJson(),
        'metricas': metricasViagemToJson(metricas),
      };

  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      other is FecharCompraResponse &&
          ok == other.ok &&
          compra == other.compra &&
          viagem == other.viagem &&
          metricas == other.metricas &&
          lancamento == other.lancamento;

  @override
  int get hashCode => Object.hash(ok, compra, viagem, metricas, lancamento);
}

/// Corpo da requisição `POST /api/v1/viagens` para abrir uma nova viagem pelo app.
class AbrirViagemInput {
  final String origem;
  final String? produto;
  final String? unidade;
  final String? data;
  final bool encerrarAnterior;

  const AbrirViagemInput({
    required this.origem,
    this.produto,
    this.unidade,
    this.data,
    this.encerrarAnterior = false,
  });

  factory AbrirViagemInput.fromJson(Map<String, dynamic> json) =>
      AbrirViagemInput(
        origem: json['origem'] as String,
        produto: json['produto'] as String?,
        unidade: json['unidade'] as String?,
        data: json['data'] as String?,
        encerrarAnterior: (json['encerrar_anterior'] as bool?) ?? false,
      );

  Map<String, dynamic> toJson() => {
        'origem': origem.trim(),
        if (produto != null && produto!.trim().isNotEmpty)
          'produto': produto!.trim(),
        if (unidade != null && unidade!.trim().isNotEmpty)
          'unidade': unidade!.trim(),
        if (data != null && data!.trim().isNotEmpty) 'data': data!.trim(),
        'encerrar_anterior': encerrarAnterior,
      };

  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      other is AbrirViagemInput &&
          origem == other.origem &&
          produto == other.produto &&
          unidade == other.unidade &&
          data == other.data &&
          encerrarAnterior == other.encerrarAnterior;

  @override
  int get hashCode =>
      Object.hash(origem, produto, unidade, data, encerrarAnterior);
}

/// Resposta de `POST /api/v1/viagens`.
class AbrirViagemResponse {
  final bool ok;
  final Viagem viagem;
  final MetricasViagem metricas;

  const AbrirViagemResponse({
    required this.ok,
    required this.viagem,
    required this.metricas,
  });

  factory AbrirViagemResponse.fromJson(Map<String, dynamic> json) =>
      AbrirViagemResponse(
        ok: (json['ok'] as bool?) ?? true,
        viagem: Viagem.fromJson(json['viagem'] as Map<String, dynamic>),
        metricas:
            metricasViagemFromJson(json['metricas'] as Map<String, dynamic>),
      );

  Map<String, dynamic> toJson() => {
        'ok': ok,
        'viagem': viagem.toJson(),
        'metricas': metricasViagemToJson(metricas),
      };

  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      other is AbrirViagemResponse &&
          ok == other.ok &&
          viagem == other.viagem &&
          metricas == other.metricas;

  @override
  int get hashCode => Object.hash(ok, viagem, metricas);
}

/// Corpo da requisição `POST /api/v1/pagamentos` para registrar pagamento de fiado.
class RegistrarPagamentoInput {
  final String parceiroId;
  final int valorCentavos;
  final String origem;
  final String? data;
  final String? vendaId;

  const RegistrarPagamentoInput({
    required this.parceiroId,
    required this.valorCentavos,
    this.origem = origemManual,
    this.data,
    this.vendaId,
  });

  factory RegistrarPagamentoInput.fromJson(Map<String, dynamic> json) =>
      RegistrarPagamentoInput(
        parceiroId: json['parceiro_id'] as String,
        valorCentavos: json['valor_centavos'] as int,
        origem: (json['origem'] as String?) ?? origemManual,
        data: json['data'] as String?,
        vendaId: json['venda_id'] as String?,
      );

  Map<String, dynamic> toJson() => {
        'parceiro_id': parceiroId.trim(),
        'valor_centavos': valorCentavos,
        'origem': origem,
        if (data != null && data!.trim().isNotEmpty) 'data': data!.trim(),
        if (vendaId != null && vendaId!.trim().isNotEmpty)
          'venda_id': vendaId!.trim(),
      };

  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      other is RegistrarPagamentoInput &&
          parceiroId == other.parceiroId &&
          valorCentavos == other.valorCentavos &&
          origem == other.origem &&
          data == other.data &&
          vendaId == other.vendaId;

  @override
  int get hashCode =>
      Object.hash(parceiroId, valorCentavos, origem, data, vendaId);
}

/// Resposta de `POST /api/v1/pagamentos`.
class RegistrarPagamentoResponse {
  final bool ok;
  final Pagamento pagamento;
  final FiadoPayload fiado;

  const RegistrarPagamentoResponse({
    required this.ok,
    required this.pagamento,
    required this.fiado,
  });

  factory RegistrarPagamentoResponse.fromJson(Map<String, dynamic> json) {
    final rawPagamento = json['pagamento'] as Map<String, dynamic>;
    final pagamentoJson = <String, dynamic>{
      ...rawPagamento,
      'owner_id': (rawPagamento['owner_id'] as String?) ?? '',
      'venda_id': (rawPagamento['venda_id'] as String?) ?? '',
      'data': (rawPagamento['data'] as String?) ?? '',
    };
    return RegistrarPagamentoResponse(
      ok: (json['ok'] as bool?) ?? true,
      pagamento: Pagamento.fromJson(pagamentoJson),
      fiado: FiadoPayload.fromJson(json['fiado'] as Map<String, dynamic>),
    );
  }

  Map<String, dynamic> toJson() => {
        'ok': ok,
        'pagamento': pagamento.toJson(),
        'fiado': fiado.toJson(),
      };

  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      other is RegistrarPagamentoResponse &&
          ok == other.ok &&
          pagamento == other.pagamento &&
          fiado == other.fiado;

  @override
  int get hashCode => Object.hash(ok, pagamento, fiado);
}
