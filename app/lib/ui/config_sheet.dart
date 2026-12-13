/// Folha modal de configuração da conexão com o servidor do Carga.
library;

import 'package:carga_app/data/api_models.dart';
import 'package:carga_app/state/carga_store.dart';
import 'package:material_ui/material_ui.dart';

import 'carga_icons.dart';
import 'theme.dart';

/// Abre a folha modal de configuração da API e sincronização inicial.
Future<void> showConfigSheet(BuildContext context, CargaStore store) {
  return showModalBottomSheet<void>(
    context: context,
    isScrollControlled: true,
    builder: (context) => ConfigSheet(store: store),
  );
}

/// Formulário modal para configurar URL do servidor, token e telefone do dono.
class ConfigSheet extends StatefulWidget {
  final CargaStore store;

  const ConfigSheet({
    super.key,
    required this.store,
  });

  @override
  State<ConfigSheet> createState() => _ConfigSheetState();
}

class _ConfigSheetState extends State<ConfigSheet> {
  final _formKey = GlobalKey<FormState>();
  late final TextEditingController _urlController;
  late final TextEditingController _tokenController;
  late final TextEditingController _ownerController;

  bool _obscureToken = true;
  bool _testingConnection = false;
  bool _savingAndSyncing = false;
  String? _statusMessage;
  bool _statusIsSuccess = false;

  @override
  void initState() {
    super.initState();
    final cfg = widget.store.config;
    _urlController = TextEditingController(text: cfg.baseUrl);
    _tokenController = TextEditingController(text: cfg.token);
    _ownerController = TextEditingController(text: cfg.ownerId);
  }

  @override
  void dispose() {
    _urlController.dispose();
    _tokenController.dispose();
    _ownerController.dispose();
    super.dispose();
  }

  ApiConfig _buildConfigFromInputs() {
    return ApiConfig(
      baseUrl: _urlController.text.trim(),
      token: _tokenController.text.trim(),
      ownerId: _ownerController.text.trim(),
    );
  }

  Future<void> _testarConexao() async {
    if (!(_formKey.currentState?.validate() ?? false)) return;
    setState(() {
      _testingConnection = true;
      _statusMessage = null;
    });

    await widget.store.salvarConfig(_buildConfigFromInputs(), sincronizar: false);
    final ok = await widget.store.testarConexao();

    if (!mounted) return;
    setState(() {
      _testingConnection = false;
      _statusIsSuccess = ok;
      _statusMessage = ok
          ? 'Conexão confirmada com o servidor.'
          : (widget.store.erroSync ?? 'Não foi possível conectar ao servidor.');
    });
  }

  Future<void> _salvarESincronizar() async {
    if (!(_formKey.currentState?.validate() ?? false)) return;
    setState(() {
      _savingAndSyncing = true;
      _statusMessage = null;
    });

    final novaConfig = _buildConfigFromInputs();
    await widget.store.salvarConfig(novaConfig, sincronizar: true);

    if (!mounted) return;
    final err = widget.store.erroSync;
    if (err == null && novaConfig.isConfigured && !widget.store.isOffline) {
      Navigator.of(context).pop();
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Configuração salva e dados sincronizados.'),
        ),
      );
      return;
    }

    setState(() {
      _savingAndSyncing = false;
      _statusIsSuccess = false;
      _statusMessage = err ??
          'Configuração salva localmente, mas não foi possível sincronizar agora.';
    });
  }

  @override
  Widget build(BuildContext context) {
    final c = CargaColors.of(context);
    final t = CargaTextStyles.of(context);
    final viewInsets = MediaQuery.viewInsetsOf(context).bottom;
    final viewPadding = MediaQuery.viewPaddingOf(context).bottom;
    final busy = _testingConnection || _savingAndSyncing;

    return SafeArea(
      child: SingleChildScrollView(
        padding: EdgeInsets.fromLTRB(
          20,
          20,
          20,
          20 + viewInsets + viewPadding,
        ),
        child: Form(
          key: _formKey,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            mainAxisSize: MainAxisSize.min,
            children: [
              Row(
                children: [
                  Expanded(
                    child: Text(
                      'Configurações do servidor',
                      style: t.pageTitle,
                    ),
                  ),
                  IconButton(
                    onPressed: busy ? null : () => Navigator.of(context).pop(),
                    tooltip: 'Fechar configurações',
                    icon: CargaIcon(
                      name: CargaIconName.close,
                      size: 20,
                      color: c.ink,
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 4),
              Text(
                'Informe o endereço da API e o token para sincronizar viagens, histórico e fiado.',
                style: t.bodyMuted,
              ),
              const SizedBox(height: 16),
              Text('APARÊNCIA', style: t.eyebrow),
              const SizedBox(height: 8),
              ListenableBuilder(
                listenable: widget.store,
                builder: (context, _) {
                  final mode = widget.store.themeMode;
                  return Row(
                    children: [
                      _ThemeModeOption(
                        key: const Key('config_theme_system'),
                        label: 'Sistema',
                        selected: mode == ThemeMode.system,
                        onTap: () => widget.store.setThemeMode(ThemeMode.system),
                      ),
                      const SizedBox(width: 8),
                      _ThemeModeOption(
                        key: const Key('config_theme_light'),
                        label: 'Claro',
                        selected: mode == ThemeMode.light,
                        onTap: () => widget.store.setThemeMode(ThemeMode.light),
                      ),
                      const SizedBox(width: 8),
                      _ThemeModeOption(
                        key: const Key('config_theme_dark'),
                        label: 'Escuro',
                        selected: mode == ThemeMode.dark,
                        onTap: () => widget.store.setThemeMode(ThemeMode.dark),
                      ),
                    ],
                  );
                },
              ),
              const SizedBox(height: 16),
              TextFormField(
                key: const Key('config_url_field'),
                controller: _urlController,
                keyboardType: TextInputType.url,
                textInputAction: TextInputAction.next,
                decoration: const InputDecoration(
                  labelText: 'URL do servidor',
                  hintText: 'http://10.0.2.2:8000',
                ),
                validator: (value) {
                  final v = (value ?? '').trim();
                  if (v.isEmpty) {
                    return 'Informe a URL do servidor.';
                  }
                  final uri = Uri.tryParse(v);
                  if (uri == null || !uri.hasScheme || uri.host.isEmpty) {
                    return 'Informe uma URL válida (ex.: http://10.0.2.2:8000).';
                  }
                  return null;
                },
              ),
              const SizedBox(height: 12),
              TextFormField(
                key: const Key('config_token_field'),
                controller: _tokenController,
                obscureText: _obscureToken,
                textInputAction: TextInputAction.next,
                decoration: InputDecoration(
                  labelText: 'Token da API',
                  hintText: 'Cole o token de acesso',
                  suffixIcon: IconButton(
                    key: const Key('config_toggle_token'),
                    onPressed: () {
                      setState(() {
                        _obscureToken = !_obscureToken;
                      });
                    },
                    tooltip: _obscureToken ? 'Mostrar token' : 'Ocultar token',
                    icon: Icon(
                      _obscureToken
                          ? Icons.visibility_outlined
                          : Icons.visibility_off_outlined,
                      color: c.inkMuted,
                    ),
                  ),
                ),
                validator: (value) {
                  if ((value ?? '').trim().isEmpty) {
                    return 'Informe o token da API.';
                  }
                  return null;
                },
              ),
              const SizedBox(height: 12),
              TextFormField(
                key: const Key('config_owner_field'),
                controller: _ownerController,
                keyboardType: TextInputType.phone,
                textInputAction: TextInputAction.done,
                style: CargaTextStyles.tabular(t.body),
                decoration: const InputDecoration(
                  labelText: 'Telefone do dono (opcional)',
                  hintText: '5511999990000',
                ),
              ),
              if (_statusMessage != null) ...[
                const SizedBox(height: 14),
                Container(
                  width: double.infinity,
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: _statusIsSuccess ? c.positiveBg : c.dangerBg,
                    borderRadius: BorderRadius.circular(CargaRadii.sm),
                    border: Border.all(
                      color:
                          _statusIsSuccess ? c.positiveBorder : c.dangerBorder,
                    ),
                  ),
                  child: Text(
                    _statusMessage!,
                    style: t.body.copyWith(
                      fontSize: 13,
                      color: _statusIsSuccess ? c.positive : c.danger,
                    ),
                  ),
                ),
              ],
              const SizedBox(height: 18),
              SizedBox(
                width: double.infinity,
                child: OutlinedButton(
                  key: const Key('config_test_button'),
                  onPressed: busy ? null : _testarConexao,
                  child: _testingConnection
                      ? SizedBox(
                          width: 18,
                          height: 18,
                          child: CircularProgressIndicator(
                            strokeWidth: 2,
                            color: c.primary,
                          ),
                        )
                      : const Text('Testar conexão'),
                ),
              ),
              const SizedBox(height: 10),
              SizedBox(
                width: double.infinity,
                child: FilledButton(
                  key: const Key('config_save_sync_button'),
                  onPressed: busy ? null : _salvarESincronizar,
                  child: _savingAndSyncing
                      ? SizedBox(
                          width: 18,
                          height: 18,
                          child: CircularProgressIndicator(
                            strokeWidth: 2,
                            color: c.onAccent,
                          ),
                        )
                      : const Text('Salvar e sincronizar'),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _ThemeModeOption extends StatelessWidget {
  final String label;
  final bool selected;
  final VoidCallback onTap;

  const _ThemeModeOption({
    super.key,
    required this.label,
    required this.selected,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    final c = CargaColors.of(context);
    return Expanded(
      child: Material(
        color: selected ? c.ink : c.paper,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(CargaRadii.sm),
          side: BorderSide(
            color: selected ? c.ink : c.inputBorder,
            width: 1,
          ),
        ),
        clipBehavior: Clip.antiAlias,
        child: InkWell(
          onTap: onTap,
          child: ConstrainedBox(
            constraints: const BoxConstraints(minHeight: 42),
            child: Center(
              child: Text(
                label,
                style: TextStyle(
                  fontFamily: CargaTextStyles.fontText,
                  fontSize: 12.5,
                  fontWeight: FontWeight.w700,
                  color: selected ? c.paper : c.ink,
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
