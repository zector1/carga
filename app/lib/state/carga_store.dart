/// Gerenciamento de estado offline-first (`ChangeNotifier`) do Carga App.
library;

import 'package:carga_app/data/api_models.dart';
import 'package:carga_app/data/carga_api_client.dart';
import 'package:carga_app/data/local_store.dart';
import 'package:carga_app/domain/domain.dart' as domain;
import 'package:carga_app/domain/domain.dart' hide simularRadar;
import 'package:flutter/foundation.dart';
import 'package:http/http.dart' as http;

/// Store reativo central da aplicação, combinando cache local, API REST e Radar offline.
class CargaStore extends ChangeNotifier {
  LocalStore? _localStore;
  final http.Client? _httpClient;
  CargaApiClient? _apiClient;

  bool _initialized = false;
  bool _isSyncing = false;
  bool _isSaving = false;
  bool _isOffline = false;
  String? _erroSync;
  int? _ultimoStatusCodeErro;

  ApiConfig _config = const ApiConfig();
  Parametros _parametros = LocalStore.defaultParametros();
  ViagemAtualPayload? _viagemAtual;
  List<ViagemHistoricoItem> _historicoViagens = const [];
  FiadoPayload? _fiado;
  List<Parceiro> _parceiros = const [];
  DateTime? _lastSyncAt;

  CargaStore({
    this._localStore,
    this._httpClient,
    this._apiClient,
  });

  bool get initialized => _initialized;
  bool get isSyncing => _isSyncing;
  bool get isSaving => _isSaving;
  bool get isOffline => _isOffline;
  String? get erroSync => _erroSync;
  int? get ultimoStatusCodeErro => _ultimoStatusCodeErro;

  ApiConfig get config => _config;
  bool get isApiConfigured => _config.isConfigured;
  Parametros get parametros => _parametros;
  ViagemAtualPayload? get viagemAtual => _viagemAtual;
  List<ViagemHistoricoItem> get historicoViagens => _historicoViagens;
  FiadoPayload? get fiado => _fiado;
  List<Parceiro> get parceiros => _parceiros;
  DateTime? get lastSyncAt => _lastSyncAt;

  /// Lista somente os parceiros do tipo `fornecedor`.
  List<Parceiro> get fornecedores => List<Parceiro>.unmodifiable(
        _parceiros.where((p) => p.tipo == tipoFornecedor),
      );

  /// Lista somente os parceiros do tipo `cliente`.
  List<Parceiro> get clientes => List<Parceiro>.unmodifiable(
        _parceiros.where((p) => p.tipo == tipoCliente),
      );

  /// Limpa a última mensagem de erro exibida na interface.
  void limparErro() {
    if (_erroSync == null && _ultimoStatusCodeErro == null) return;
    _erroSync = null;
    _ultimoStatusCodeErro = null;
    notifyListeners();
  }

  /// Hidrata configuração, parâmetros do Radar e caches locais imediatamente (offline-first).
  Future<void> init() async {
    final store = await _ensureLocalStore();
    _config = store.loadApiConfig();
    _parametros = store.loadParametros(ownerId: _config.ownerId);
    _viagemAtual = store.loadViagemAtual();
    _historicoViagens = List<ViagemHistoricoItem>.unmodifiable(
      store.loadHistoricoViagens(),
    );
    _fiado = store.loadFiado();
    _parceiros = List<Parceiro>.unmodifiable(store.loadParceiros());
    _lastSyncAt = store.loadLastSyncAt();
    _syncClientConfig();
    _initialized = true;
    notifyListeners();
  }

  /// Simula o Radar de Preço e Margem 100% offline e de forma instantânea.
  ///
  /// Quando omitidos, utiliza os valores atuais de [parametros].
  ResultadoRadar simularRadar({
    required int qtd,
    required int precoCompraCentavos,
    int? precoVendaCentavos,
    int? custoRotaCentavos,
    int? perdaBps,
    int? perdaMinBps,
    int? perdaMaxBps,
  }) {
    final effMin = perdaMinBps ?? _parametros.perdaMinBps;
    final effMax = perdaMaxBps ?? _parametros.perdaMaxBps;
    final effPerda = perdaBps ?? ((effMin + effMax) ~/ 2);
    return domain.simularRadar(
      qtd: qtd,
      precoCompraCentavos: precoCompraCentavos,
      precoVendaCentavos:
          precoVendaCentavos ?? _parametros.precoVendaEsperadoCentavos,
      custoRotaCentavos: custoRotaCentavos ?? _parametros.custoRotaCentavos,
      perdaBps: effPerda,
      perdaMinBps: effMin,
      perdaMaxBps: effMax,
    );
  }

  /// Verifica conectividade com `GET /health`.
  Future<bool> testarConexao() async {
    if (!_config.isConfigured && _config.normalizedBaseUrl.isEmpty) {
      _isOffline = true;
      _erroSync = 'Configure a URL da API antes de testar a conexão.';
      notifyListeners();
      return false;
    }
    try {
      final status = await _client.checkHealth();
      _isOffline = !status.ok;
      if (status.ok) {
        _erroSync = null;
        _ultimoStatusCodeErro = null;
      }
      notifyListeners();
      return status.ok;
    } on CargaApiException catch (e) {
      _registrarErro(e);
      notifyListeners();
      return false;
    }
  }

  /// Sincroniza viagem atual, histórico, fiado, parceiros e parâmetros com a API.
  ///
  /// Em caso de falha de rede ou erro HTTP, mantém todos os dados em cache.
  Future<bool> sincronizarTudo() async {
    if (!_requireConfigured()) return false;

    _isSyncing = true;
    _erroSync = null;
    _ultimoStatusCodeErro = null;
    notifyListeners();

    final store = await _ensureLocalStore();
    CargaApiException? primeiroErro;

    Future<void> executar(Future<void> Function() acao) async {
      try {
        await acao();
      } on CargaApiException catch (e) {
        primeiroErro ??= e;
      }
    }

    try {
      await Future.wait([
        executar(() => _fetchAndCacheViagemAtual(store)),
        executar(() => _fetchAndCacheHistorico(store)),
        executar(() => _fetchAndCacheFiado(store)),
        executar(() => _fetchAndCacheParceiros(store)),
        executar(() => _fetchAndCacheParametros(store)),
      ]);

      if (primeiroErro == null) {
        await _marcarSyncSucesso(store);
        return true;
      }

      _registrarErro(primeiroErro!);
      return false;
    } finally {
      _isSyncing = false;
      notifyListeners();
    }
  }

  /// Atualiza apenas a viagem atual (`GET /api/v1/viagens/atual`).
  Future<bool> atualizarViagemAtual() =>
      _runSyncStep((store) => _fetchAndCacheViagemAtual(store));

  /// Atualiza apenas o histórico de viagens (`GET /api/v1/viagens`).
  Future<bool> atualizarHistorico() =>
      _runSyncStep((store) => _fetchAndCacheHistorico(store));

  /// Atualiza apenas os saldos de fiado (`GET /api/v1/fiado`).
  Future<bool> atualizarFiado() =>
      _runSyncStep((store) => _fetchAndCacheFiado(store));

  /// Atualiza a lista de parceiros (`GET /api/v1/parceiros`).
  Future<bool> atualizarParceiros({String? tipo}) =>
      _runSyncStep((store) => _fetchAndCacheParceiros(store, tipo: tipo));

  /// Atualiza os parâmetros do Radar a partir da API (`GET /api/v1/parametros`).
  Future<bool> atualizarParametros() =>
      _runSyncStep((store) => _fetchAndCacheParametros(store));

  /// Salva a configuração de acesso à API e opcionalmente dispara [sincronizarTudo].
  Future<void> salvarConfig(
    ApiConfig novaConfig, {
    bool sincronizar = false,
  }) async {
    final store = await _ensureLocalStore();
    _config = novaConfig;
    await store.saveApiConfig(novaConfig);
    _syncClientConfig();
    if (!novaConfig.isConfigured) {
      _isOffline = true;
    }
    _erroSync = null;
    _ultimoStatusCodeErro = null;
    notifyListeners();

    if (sincronizar && novaConfig.isConfigured) {
      await sincronizarTudo();
    }
  }

  /// Salva parâmetros do Radar localmente de imediato e sincroniza via `PUT /api/v1/parametros`.
  Future<bool> salvarParametros(Parametros novosParametros) async {
    final store = await _ensureLocalStore();
    _parametros = novosParametros;
    await store.saveParametros(novosParametros);
    _erroSync = null;
    _ultimoStatusCodeErro = null;
    notifyListeners();

    if (!_config.isConfigured) {
      _isOffline = true;
      notifyListeners();
      return false;
    }

    _isSaving = true;
    notifyListeners();
    try {
      final salvo = await _client.putParametros(novosParametros);
      _parametros = salvo;
      await store.saveParametros(salvo);
      await _marcarSyncSucesso(store);
      return true;
    } on CargaApiException catch (e) {
      _registrarErro(e);
      return false;
    } finally {
      _isSaving = false;
      notifyListeners();
    }
  }

  /// Cadastra um fornecedor via `POST /api/v1/parceiros`, atualizando estado e cache.
  Future<Parceiro?> cadastrarFornecedor({
    required String nome,
    String? telefone,
    List<String> apelidos = const [],
  }) async {
    if (!_requireConfigured(
      mensagemOffline:
          'Configure a URL e o token da API para cadastrar um fornecedor.',
    )) {
      return null;
    }

    _isSaving = true;
    _erroSync = null;
    _ultimoStatusCodeErro = null;
    notifyListeners();

    try {
      final criado = await _client.createParceiro(
        nome: nome,
        tipo: tipoFornecedor,
        telefone: telefone,
        apelidos: apelidos,
      );
      final store = await _ensureLocalStore();
      await _upsertParceiroLocal(store, criado);
      await _marcarSyncSucesso(store);
      return criado;
    } on CargaApiException catch (e) {
      _registrarErro(e);
      return null;
    } finally {
      _isSaving = false;
      notifyListeners();
    }
  }

  /// Fecha uma compra pelo Radar via `POST /api/v1/compras`, atualizando viagem atual e histórico.
  Future<FecharCompraResponse?> fecharCompra({
    required FecharCompraInput input,
  }) async {
    if (!_requireConfigured(
      mensagemOffline:
          'Configure a URL e o token da API para fechar a compra no servidor.',
    )) {
      return null;
    }

    _isSaving = true;
    _erroSync = null;
    _ultimoStatusCodeErro = null;
    notifyListeners();

    try {
      final resp = await _client.fecharCompra(input);
      final store = await _ensureLocalStore();
      await _aplicarFechamentoCompra(store, resp);
      await _marcarSyncSucesso(store);
      return resp;
    } on CargaApiException catch (e) {
      _registrarErro(e);
      return null;
    } finally {
      _isSaving = false;
      notifyListeners();
    }
  }

  /// Abre uma nova viagem via `POST /api/v1/viagens`, atualizando viagem atual e histórico.
  Future<AbrirViagemResponse?> abrirViagem({
    required AbrirViagemInput input,
  }) async {
    if (!_requireConfigured(
      mensagemOffline:
          'Configure a URL e o token da API para abrir uma viagem no servidor.',
    )) {
      return null;
    }

    _isSaving = true;
    _erroSync = null;
    _ultimoStatusCodeErro = null;
    notifyListeners();

    try {
      final resp = await _client.abrirViagem(input);
      final store = await _ensureLocalStore();
      await _aplicarAberturaViagem(
        store,
        resp,
        encerrarAnterior: input.encerrarAnterior,
      );
      await _marcarSyncSucesso(store);
      return resp;
    } on CargaApiException catch (e) {
      _registrarErro(e);
      return null;
    } finally {
      _isSaving = false;
      notifyListeners();
    }
  }

  Future<LocalStore> _ensureLocalStore() async {
    return _localStore ??= await LocalStore.getInstance();
  }

  CargaApiClient get _client => _apiClient ??= CargaApiClient(
        config: _config,
        httpClient: _httpClient,
      );

  void _syncClientConfig() {
    if (_apiClient != null) {
      _apiClient!.updateConfig(_config);
    } else {
      _apiClient = CargaApiClient(config: _config, httpClient: _httpClient);
    }
  }

  bool _requireConfigured({String? mensagemOffline}) {
    if (_config.isConfigured) return true;
    _isOffline = true;
    if (mensagemOffline != null) {
      _erroSync = mensagemOffline;
    }
    notifyListeners();
    return false;
  }

  Future<bool> _runSyncStep(
    Future<void> Function(LocalStore store) action,
  ) async {
    if (!_requireConfigured()) return false;

    _isSyncing = true;
    _erroSync = null;
    _ultimoStatusCodeErro = null;
    notifyListeners();

    try {
      final store = await _ensureLocalStore();
      await action(store);
      await _marcarSyncSucesso(store);
      return true;
    } on CargaApiException catch (e) {
      _registrarErro(e);
      return false;
    } finally {
      _isSyncing = false;
      notifyListeners();
    }
  }

  Future<void> _fetchAndCacheViagemAtual(LocalStore store) async {
    final payload = await _client.getViagemAtual();
    _viagemAtual = payload;
    await store.saveViagemAtual(payload);
  }

  Future<void> _fetchAndCacheHistorico(LocalStore store) async {
    final items = await _client.listViagens();
    _historicoViagens = List<ViagemHistoricoItem>.unmodifiable(items);
    await store.saveHistoricoViagens(items);
  }

  Future<void> _fetchAndCacheFiado(LocalStore store) async {
    final payload = await _client.getFiado();
    _fiado = payload;
    await store.saveFiado(payload);
  }

  Future<void> _fetchAndCacheParceiros(
    LocalStore store, {
    String? tipo,
  }) async {
    final lista = await _client.listParceiros(tipo: tipo);
    if (tipo == null || tipo.trim().isEmpty) {
      _parceiros = List<Parceiro>.unmodifiable(lista);
      await store.saveParceiros(lista);
    } else {
      final mantidos = _parceiros.where((p) => p.tipo != tipo.trim()).toList();
      final combinados = [...mantidos, ...lista]
        ..sort((a, b) => a.nome.toLowerCase().compareTo(b.nome.toLowerCase()));
      _parceiros = List<Parceiro>.unmodifiable(combinados);
      await store.saveParceiros(combinados);
    }
  }

  Future<void> _fetchAndCacheParametros(LocalStore store) async {
    final remote = await _client.getParametros();
    if (_parametrosRemotosConfigurados(remote) || !store.hasSavedParametros()) {
      if (_parametrosRemotosConfigurados(remote)) {
        _parametros = remote;
        await store.saveParametros(remote);
      }
    }
  }

  bool _parametrosRemotosConfigurados(Parametros remote) {
    return (remote.id != null && remote.id!.isNotEmpty) ||
        remote.precoVendaEsperadoCentavos > 0 ||
        remote.custoRotaCentavos > 0 ||
        remote.perdaMinBps > 0 ||
        remote.perdaMaxBps > 0;
  }

  Future<void> _upsertParceiroLocal(LocalStore store, Parceiro parceiro) async {
    final atualizada = _parceiros
        .where((p) =>
            (parceiro.id != null && p.id != parceiro.id) ||
            (parceiro.id == null && p != parceiro))
        .toList()
      ..add(parceiro)
      ..sort((a, b) => a.nome.toLowerCase().compareTo(b.nome.toLowerCase()));
    _parceiros = List<Parceiro>.unmodifiable(atualizada);
    await store.saveParceiros(atualizada);
  }

  Future<void> _aplicarFechamentoCompra(
    LocalStore store,
    FecharCompraResponse resp,
  ) async {
    final atual = _viagemAtual;
    final mesmaViagem = atual?.viagem?.id != null &&
        resp.viagem.id != null &&
        atual!.viagem!.id == resp.viagem.id;

    final lancamentosAtualizados = <LancamentoViagemItem>[
      if (mesmaViagem)
        ...atual.lancamentos.where((item) => item.id != resp.lancamento.id),
      resp.lancamento,
    ];

    final fiadoTotal =
        atual?.fiadoTotalEmAbertoCentavos ?? _fiado?.totalEmAbertoCentavos ?? 0;

    final novaViagemAtual = ViagemAtualPayload(
      viagem: resp.viagem,
      metricas: resp.metricas,
      lancamentos: lancamentosAtualizados,
      fiadoTotalEmAbertoCentavos: fiadoTotal,
    );
    _viagemAtual = novaViagemAtual;
    await store.saveViagemAtual(novaViagemAtual);

    final itemHistorico = ViagemHistoricoItem(
      viagem: resp.viagem,
      resumo: resp.metricas.resumo,
      metricas: resp.metricas,
    );
    final novoHistorico = <ViagemHistoricoItem>[
      itemHistorico,
      ..._historicoViagens.where((h) => h.viagem.id != resp.viagem.id),
    ];
    _historicoViagens = List<ViagemHistoricoItem>.unmodifiable(novoHistorico);
    await store.saveHistoricoViagens(novoHistorico);

    final pid = resp.lancamento.parceiroId;
    final pNome = resp.lancamento.parceiroNome;
    if (pid != null &&
        pid.isNotEmpty &&
        pNome != null &&
        pNome.isNotEmpty &&
        !_parceiros.any((p) => p.id == pid)) {
      await _upsertParceiroLocal(
        store,
        Parceiro(
          id: pid,
          ownerId: resp.compra.ownerId,
          tipo: tipoFornecedor,
          nome: pNome,
        ),
      );
    }
  }

  Future<void> _aplicarAberturaViagem(
    LocalStore store,
    AbrirViagemResponse resp, {
    required bool encerrarAnterior,
  }) async {
    final fiadoTotal = _viagemAtual?.fiadoTotalEmAbertoCentavos ??
        _fiado?.totalEmAbertoCentavos ??
        0;

    final novaViagemAtual = ViagemAtualPayload(
      viagem: resp.viagem,
      metricas: resp.metricas,
      lancamentos: const [],
      fiadoTotalEmAbertoCentavos: fiadoTotal,
    );
    _viagemAtual = novaViagemAtual;
    await store.saveViagemAtual(novaViagemAtual);

    final historicoAtualizado = <ViagemHistoricoItem>[
      ViagemHistoricoItem(
        viagem: resp.viagem,
        resumo: resp.metricas.resumo,
        metricas: resp.metricas,
      ),
      for (final item in _historicoViagens)
        if (item.viagem.id != resp.viagem.id)
          if (encerrarAnterior && item.viagem.status == viagemAberta)
            ViagemHistoricoItem(
              viagem: Viagem(
                id: item.viagem.id,
                ownerId: item.viagem.ownerId,
                data: item.viagem.data,
                origem: item.viagem.origem,
                produto: item.viagem.produto,
                unidade: item.viagem.unidade,
                status: viagemEncerrada,
              ),
              resumo: item.resumo,
              metricas: item.metricas,
            )
          else
            item,
    ];
    _historicoViagens = List<ViagemHistoricoItem>.unmodifiable(
      historicoAtualizado,
    );
    await store.saveHistoricoViagens(historicoAtualizado);
  }

  Future<void> _marcarSyncSucesso(LocalStore store) async {
    final agora = DateTime.now().toUtc();
    _isOffline = false;
    _erroSync = null;
    _ultimoStatusCodeErro = null;
    _lastSyncAt = agora;
    await store.saveLastSyncAt(agora);
  }

  void _registrarErro(CargaApiException e) {
    _isOffline = e.isNetworkError;
    _erroSync = e.message;
    _ultimoStatusCodeErro = e.statusCode;
  }
}
