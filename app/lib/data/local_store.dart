/// Persistência local com [SharedPreferences] para funcionamento offline-first.
library;

import 'dart:convert';

import 'package:carga_app/domain/domain.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'api_models.dart';

/// Repositório local de configuração, parâmetros padrão do Radar e caches da API.
class LocalStore {
  static const String _keyApiConfig = 'carga_v1_api_config';
  static const String _keyParametros = 'carga_v1_parametros';
  static const String _keyViagemAtual = 'carga_v1_viagem_atual';
  static const String _keyHistoricoViagens = 'carga_v1_historico_viagens';
  static const String _keyFiado = 'carga_v1_fiado';
  static const String _keyParceiros = 'carga_v1_parceiros';
  static const String _keyProdutos = 'carga_v1_produtos';
  static const String _keyLastSyncAt = 'carga_v1_last_sync_at';
  static const String _keyThemeMode = 'carga_v1_theme_mode';

  final SharedPreferences _prefs;

  const LocalStore(this._prefs);

  /// Obtém uma instância de [LocalStore] usando [SharedPreferences.getInstance].
  static Future<LocalStore> getInstance() async {
    final prefs = await SharedPreferences.getInstance();
    return LocalStore(prefs);
  }

  /// Parâmetros padrão úteis para o Radar operar 100% offline antes da primeira sincronização.
  static Parametros defaultParametros({String ownerId = ''}) => Parametros(
        ownerId: ownerId,
        precoVendaEsperadoCentavos: 5000,
        custoRotaCentavos: 200000,
        perdaMinBps: 300,
        perdaMaxBps: 1000,
      );

  ApiConfig loadApiConfig() {
    final raw = _prefs.getString(_keyApiConfig);
    if (raw == null || raw.isEmpty) return const ApiConfig();
    try {
      final decoded = jsonDecode(raw) as Map<String, dynamic>;
      return ApiConfig.fromJson(decoded);
    } catch (_) {
      return const ApiConfig();
    }
  }

  Future<void> saveApiConfig(ApiConfig config) async {
    await _prefs.setString(_keyApiConfig, jsonEncode(config.toJson()));
  }

  bool hasSavedParametros() => _prefs.containsKey(_keyParametros);

  Parametros loadParametros({String ownerId = ''}) {
    final raw = _prefs.getString(_keyParametros);
    if (raw == null || raw.isEmpty) {
      return defaultParametros(ownerId: ownerId);
    }
    try {
      final decoded = jsonDecode(raw) as Map<String, dynamic>;
      return Parametros.fromJson(decoded);
    } catch (_) {
      return defaultParametros(ownerId: ownerId);
    }
  }

  Future<void> saveParametros(Parametros params) async {
    await _prefs.setString(_keyParametros, jsonEncode(params.toJson()));
  }

  ViagemAtualPayload? loadViagemAtual() {
    final raw = _prefs.getString(_keyViagemAtual);
    if (raw == null || raw.isEmpty) return null;
    try {
      final decoded = jsonDecode(raw) as Map<String, dynamic>;
      return ViagemAtualPayload.fromJson(decoded);
    } catch (_) {
      return null;
    }
  }

  Future<void> saveViagemAtual(ViagemAtualPayload payload) async {
    await _prefs.setString(_keyViagemAtual, jsonEncode(payload.toJson()));
  }

  List<ViagemHistoricoItem> loadHistoricoViagens() {
    final raw = _prefs.getString(_keyHistoricoViagens);
    if (raw == null || raw.isEmpty) return const [];
    try {
      final decoded = jsonDecode(raw) as List<dynamic>;
      return decoded
          .map((e) => ViagemHistoricoItem.fromJson(e as Map<String, dynamic>))
          .toList();
    } catch (_) {
      return const [];
    }
  }

  Future<void> saveHistoricoViagens(List<ViagemHistoricoItem> items) async {
    final encoded = jsonEncode(items.map((e) => e.toJson()).toList());
    await _prefs.setString(_keyHistoricoViagens, encoded);
  }

  FiadoPayload? loadFiado() {
    final raw = _prefs.getString(_keyFiado);
    if (raw == null || raw.isEmpty) return null;
    try {
      final decoded = jsonDecode(raw) as Map<String, dynamic>;
      return FiadoPayload.fromJson(decoded);
    } catch (_) {
      return null;
    }
  }

  Future<void> saveFiado(FiadoPayload payload) async {
    await _prefs.setString(_keyFiado, jsonEncode(payload.toJson()));
  }

  List<Parceiro> loadParceiros() {
    final raw = _prefs.getString(_keyParceiros);
    if (raw == null || raw.isEmpty) return const [];
    try {
      final decoded = jsonDecode(raw) as List<dynamic>;
      return decoded
          .map((e) => Parceiro.fromJson(e as Map<String, dynamic>))
          .toList();
    } catch (_) {
      return const [];
    }
  }

  Future<void> saveParceiros(List<Parceiro> parceiros) async {
    final encoded = jsonEncode(parceiros.map((e) => e.toJson()).toList());
    await _prefs.setString(_keyParceiros, encoded);
  }

  List<Produto> loadProdutos() {
    final raw = _prefs.getString(_keyProdutos);
    if (raw == null || raw.isEmpty) return const [];
    try {
      final decoded = jsonDecode(raw) as List<dynamic>;
      return decoded
          .map((e) => Produto.fromJson(e as Map<String, dynamic>))
          .toList();
    } catch (_) {
      return const [];
    }
  }

  Future<void> saveProdutos(List<Produto> produtos) async {
    final encoded = jsonEncode(produtos.map((e) => e.toJson()).toList());
    await _prefs.setString(_keyProdutos, encoded);
  }

  DateTime? loadLastSyncAt() {
    final raw = _prefs.getString(_keyLastSyncAt);
    if (raw == null || raw.isEmpty) return null;
    return DateTime.tryParse(raw);
  }

  Future<void> saveLastSyncAt(DateTime timestamp) async {
    await _prefs.setString(_keyLastSyncAt, timestamp.toUtc().toIso8601String());
  }

  String loadThemeMode() {
    final raw = _prefs.getString(_keyThemeMode);
    if (raw == 'light' || raw == 'dark' || raw == 'system') {
      return raw!;
    }
    return 'system';
  }

  Future<void> saveThemeMode(String mode) async {
    await _prefs.setString(_keyThemeMode, mode);
  }

  /// Remove apenas os caches de dados sincronizados, mantendo [ApiConfig] e [Parametros].
  Future<void> clearCaches() async {
    await Future.wait([
      _prefs.remove(_keyViagemAtual),
      _prefs.remove(_keyHistoricoViagens),
      _prefs.remove(_keyFiado),
      _prefs.remove(_keyParceiros),
      _prefs.remove(_keyProdutos),
      _prefs.remove(_keyLastSyncAt),
    ]);
  }
}
