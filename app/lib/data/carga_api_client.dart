/// Cliente HTTP para consumo dos endpoints REST `/api/v1/*` do Carga.
library;

import 'dart:async';
import 'dart:convert';

import 'package:carga_app/domain/domain.dart';
import 'package:http/http.dart' as http;

import 'api_models.dart';

/// Exceção tipada lançada pelo [CargaApiClient] em falhas HTTP ou de rede.
class CargaApiException implements Exception {
  final int? statusCode;
  final String message;
  final String? errorCode;

  const CargaApiException(
    this.statusCode,
    this.message, {
    this.errorCode,
  });

  bool get isUnauthorized => statusCode == 401;
  bool get isForbidden => statusCode == 403;
  bool get isValidation => statusCode == 422;
  bool get isNetworkError => statusCode == null;

  @override
  String toString() => statusCode != null
      ? 'CargaApiException($statusCode): $message'
      : 'CargaApiException: $message';
}

/// Cliente REST para a API do Carga com suporte a [http.Client] injetável.
class CargaApiClient {
  ApiConfig config;
  final http.Client _httpClient;
  final Duration timeout;

  CargaApiClient({
    required this.config,
    http.Client? httpClient,
    this.timeout = const Duration(seconds: 15),
  }) : _httpClient = httpClient ?? http.Client();

  /// Atualiza a configuração de URL, token e ownerId usada nas próximas chamadas.
  void updateConfig(ApiConfig config) {
    this.config = config;
  }

  /// Verifica a saúde da API e do banco (`GET /health`).
  Future<HealthStatus> checkHealth() async {
    final json = await _requestJson('GET', '/health');
    return HealthStatus.fromJson(json);
  }

  /// Obtém a viagem aberta atual, métricas, lançamentos e total de fiado (`GET /api/v1/viagens/atual`).
  Future<ViagemAtualPayload> getViagemAtual() async {
    final json = await _requestJson('GET', '/api/v1/viagens/atual');
    return ViagemAtualPayload.fromJson(json);
  }

  /// Lista o histórico de viagens do proprietário (`GET /api/v1/viagens`).
  Future<List<ViagemHistoricoItem>> listViagens() async {
    final json = await _requestJson('GET', '/api/v1/viagens');
    final raw = json['viagens'] as List<dynamic>? ?? const [];
    return raw
        .map((e) => ViagemHistoricoItem.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  /// Obtém o consolidado de fiado por cliente (`GET /api/v1/fiado`).
  Future<FiadoPayload> getFiado() async {
    final json = await _requestJson('GET', '/api/v1/fiado');
    return FiadoPayload.fromJson(json);
  }

  /// Lista parceiros com filtro opcional por [tipo] (`cliente` ou `fornecedor`).
  Future<List<Parceiro>> listParceiros({String? tipo}) async {
    final query = (tipo != null && tipo.trim().isNotEmpty)
        ? {'tipo': tipo.trim()}
        : null;
    final json = await _requestJson(
      'GET',
      '/api/v1/parceiros',
      queryParameters: query,
    );
    final raw = json['parceiros'] as List<dynamic>? ?? const [];
    return raw
        .map((e) => Parceiro.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  /// Cadastra um parceiro de forma idempotente (`POST /api/v1/parceiros`).
  Future<Parceiro> createParceiro({
    required String nome,
    required String tipo,
    String? telefone,
    List<String> apelidos = const [],
  }) async {
    final body = <String, dynamic>{
      'tipo': tipo,
      'nome': nome,
      if (apelidos.isNotEmpty) 'apelidos': apelidos,
      if (telefone != null && telefone.trim().isNotEmpty)
        'telefone': telefone.trim(),
    };
    final json = await _requestJson('POST', '/api/v1/parceiros', body: body);
    return Parceiro.fromJson(json['parceiro'] as Map<String, dynamic>);
  }

  /// Obtém os parâmetros do Radar salvos na API (`GET /api/v1/parametros`).
  Future<Parametros> getParametros() async {
    final json = await _requestJson('GET', '/api/v1/parametros');
    return Parametros.fromJson(json);
  }

  /// Atualiza os parâmetros do Radar na API (`PUT /api/v1/parametros`).
  Future<Parametros> putParametros(Parametros params) async {
    final body = <String, dynamic>{
      'preco_venda_esperado_centavos': params.precoVendaEsperadoCentavos,
      'custo_rota_centavos': params.custoRotaCentavos,
      'perda_min_bps': params.perdaMinBps,
      'perda_max_bps': params.perdaMaxBps,
    };
    final json = await _requestJson('PUT', '/api/v1/parametros', body: body);
    return Parametros.fromJson(json);
  }

  /// Lista os produtos e unidades padrão salvos na API (`GET /api/v1/produtos`).
  Future<List<Produto>> listProdutos() async {
    final json = await _requestJson('GET', '/api/v1/produtos');
    final raw = json['produtos'] as List<dynamic>? ?? const [];
    return raw
        .map((e) => Produto.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  /// Cadastra ou atualiza a unidade padrão de um produto (`PUT /api/v1/produtos`).
  Future<Produto> salvarProduto({
    required String nome,
    required String unidade,
  }) async {
    final json = await _requestJson(
      'PUT',
      '/api/v1/produtos',
      body: {
        'nome': nome.trim(),
        'unidade': unidade.trim(),
      },
    );
    return Produto.fromJson(json['produto'] as Map<String, dynamic>);
  }

  /// Fecha uma compra pelo Radar (`POST /api/v1/compras`).
  Future<FecharCompraResponse> fecharCompra(FecharCompraInput input) async {
    final json = await _requestJson(
      'POST',
      '/api/v1/compras',
      body: input.toJson(),
    );
    return FecharCompraResponse.fromJson(json);
  }

  /// Abre uma nova viagem diretamente pelo app (`POST /api/v1/viagens`).
  Future<AbrirViagemResponse> abrirViagem(AbrirViagemInput input) async {
    final json = await _requestJson(
      'POST',
      '/api/v1/viagens',
      body: input.toJson(),
    );
    return AbrirViagemResponse.fromJson(json);
  }

  /// Registra um pagamento de cliente e retorna o fiado atualizado (`POST /api/v1/pagamentos`).
  Future<RegistrarPagamentoResponse> registrarPagamento(
    RegistrarPagamentoInput input,
  ) async {
    final json = await _requestJson(
      'POST',
      '/api/v1/pagamentos',
      body: input.toJson(),
    );
    return RegistrarPagamentoResponse.fromJson(json);
  }

  Uri _buildUri(String path, Map<String, String>? queryParameters) {
    final base = config.normalizedBaseUrl;
    if (base.isEmpty) {
      throw const CargaApiException(
        null,
        'URL base da API não configurada.',
      );
    }
    final uri = Uri.parse('$base$path');
    if (queryParameters == null || queryParameters.isEmpty) {
      return uri;
    }
    return uri.replace(
      queryParameters: {
        ...uri.queryParameters,
        ...queryParameters,
      },
    );
  }

  Map<String, String> _buildHeaders() {
    final headers = <String, String>{
      'Content-Type': 'application/json',
      'Accept': 'application/json',
    };
    final token = config.token.trim();
    if (token.isNotEmpty) {
      headers['Authorization'] = 'Bearer $token';
    }
    final ownerId = config.ownerId.trim();
    if (ownerId.isNotEmpty) {
      headers['X-Owner-Id'] = ownerId;
    }
    return headers;
  }

  Future<Map<String, dynamic>> _requestJson(
    String method,
    String path, {
    Map<String, String>? queryParameters,
    Map<String, dynamic>? body,
  }) async {
    final Uri uri;
    try {
      uri = _buildUri(path, queryParameters);
    } on FormatException {
      throw const CargaApiException(null, 'URL da API inválida.');
    }

    final headers = _buildHeaders();
    final encodedBody = body != null ? jsonEncode(body) : null;

    final http.Response response;
    try {
      final Future<http.Response> future = switch (method) {
        'GET' => _httpClient.get(uri, headers: headers),
        'POST' => _httpClient.post(uri, headers: headers, body: encodedBody),
        'PUT' => _httpClient.put(uri, headers: headers, body: encodedBody),
        _ => throw ArgumentError('Método HTTP não suportado: $method'),
      };
      response = await future.timeout(timeout);
    } on TimeoutException {
      throw const CargaApiException(
        null,
        'Tempo esgotado ao conectar com o servidor.',
      );
    } on http.ClientException {
      throw const CargaApiException(
        null,
        'Não foi possível conectar ao servidor. Verifique sua conexão.',
      );
    } catch (e) {
      if (e is CargaApiException) rethrow;
      throw const CargaApiException(
        null,
        'Falha de rede ao comunicar com o servidor.',
      );
    }

    final decoded = _decodeBody(response.bodyBytes);
    if (response.statusCode >= 200 && response.statusCode < 300) {
      if (decoded is Map<String, dynamic>) {
        return decoded;
      }
      throw CargaApiException(
        response.statusCode,
        'Resposta inesperada do servidor.',
      );
    }

    throw _buildHttpException(response.statusCode, decoded);
  }

  Object? _decodeBody(List<int> bodyBytes) {
    if (bodyBytes.isEmpty) return null;
    try {
      final text = utf8.decode(bodyBytes).trim();
      if (text.isEmpty) return null;
      return jsonDecode(text);
    } on FormatException {
      return null;
    }
  }

  CargaApiException _buildHttpException(int statusCode, Object? decoded) {
    String? errorCode;
    String? detail;

    if (decoded is Map<String, dynamic>) {
      if (decoded['error'] is String) {
        errorCode = decoded['error'] as String;
      }
      detail = _extractDetail(decoded['detail']) ?? errorCode;
    }

    final message = switch (statusCode) {
      401 => 'Não autorizado (401). Verifique o token de acesso da API.',
      403 => 'Acesso negado (403). Verifique o identificador do proprietário.',
      404 => errorCode == 'parceiro_not_found'
          ? 'Parceiro não encontrado (404).'
          : 'Recurso não encontrado (404).',
      409 => errorCode == 'viagem_ja_aberta'
          ? 'Já existe uma viagem aberta.'
          : 'Conflito ao salvar registro (409).',
      422 => detail != null && detail.isNotEmpty
          ? 'Dados inválidos (422): $detail'
          : 'Dados inválidos (422). Verifique os campos informados.',
      >= 400 && < 500 => detail != null && detail.isNotEmpty
          ? 'Erro na requisição ($statusCode): $detail'
          : 'Erro na requisição ($statusCode).',
      >= 500 => statusCode == 503
          ? 'Servidor ou banco de dados indisponível (503).'
          : 'Erro interno do servidor ($statusCode). Tente novamente.',
      _ => 'Erro inesperado na comunicação ($statusCode).',
    };

    return CargaApiException(statusCode, message, errorCode: errorCode);
  }

  String? _extractDetail(Object? rawDetail) {
    if (rawDetail is String) return rawDetail;
    if (rawDetail is List && rawDetail.isNotEmpty) {
      final parts = <String>[];
      for (final item in rawDetail) {
        if (item is Map<String, dynamic>) {
          final msg = item['msg']?.toString();
          final loc = item['loc'];
          if (msg != null && msg.isNotEmpty) {
            if (loc is List && loc.isNotEmpty) {
              parts.add('${loc.last}: $msg');
            } else {
              parts.add(msg);
            }
          }
        } else if (item != null) {
          parts.add(item.toString());
        }
      }
      if (parts.isNotEmpty) {
        return parts.join('; ');
      }
    }
    return null;
  }
}
