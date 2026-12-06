/// Aba 2: Radar offline de preço, margem e fechamento de compra.
library;

import 'package:carga_app/data/api_models.dart';
import 'package:carga_app/domain/domain.dart';
import 'package:carga_app/state/carga_store.dart';
import 'package:material_ui/material_ui.dart';

import 'theme.dart';
import 'widgets.dart';

/// Simulador instantâneo e 100% offline para avaliar compras antes de fechar carga.
class RadarScreen extends StatefulWidget {
  final CargaStore store;
  final VoidCallback onCompraFechada;

  const RadarScreen({
    super.key,
    required this.store,
    required this.onCompraFechada,
  });

  @override
  State<RadarScreen> createState() => _RadarScreenState();
}

class _RadarScreenState extends State<RadarScreen> {
  late final TextEditingController _qtdController;
  late final TextEditingController _precoCompraController;
  late final TextEditingController _precoVendaController;
  late final TextEditingController _custoRotaController;
  late final TextEditingController _perdaController;

  late Parametros _ultimoParametroSincronizado;

  @override
  void initState() {
    super.initState();
    final params = widget.store.parametros;
    _ultimoParametroSincronizado = params;

    _qtdController = TextEditingController(text: '100');
    _precoCompraController = TextEditingController(text: '30,00');
    _precoVendaController = TextEditingController(
      text: formatarBrlCentavos(
        params.precoVendaEsperadoCentavos,
        incluirSimbolo: false,
      ),
    );
    _custoRotaController = TextEditingController(
      text: formatarBrlCentavos(
        params.custoRotaCentavos,
        incluirSimbolo: false,
      ),
    );
    final perdaMediaBps = (params.perdaMinBps + params.perdaMaxBps) ~/ 2;
    _perdaController = TextEditingController(
      text: formatarBpsPercentual(perdaMediaBps, incluirSimbolo: false),
    );

    widget.store.addListener(_onStoreChanged);
  }

  @override
  void dispose() {
    widget.store.removeListener(_onStoreChanged);
    _qtdController.dispose();
    _precoCompraController.dispose();
    _precoVendaController.dispose();
    _custoRotaController.dispose();
    _perdaController.dispose();
    super.dispose();
  }

  void _onStoreChanged() {
    final atual = widget.store.parametros;
    if (atual != _ultimoParametroSincronizado) {
      _ultimoParametroSincronizado = atual;
      _precoVendaController.text = formatarBrlCentavos(
        atual.precoVendaEsperadoCentavos,
        incluirSimbolo: false,
      );
      _custoRotaController.text = formatarBrlCentavos(
        atual.custoRotaCentavos,
        incluirSimbolo: false,
      );
      final perdaMediaBps = (atual.perdaMinBps + atual.perdaMaxBps) ~/ 2;
      _perdaController.text = formatarBpsPercentual(
        perdaMediaBps,
        incluirSimbolo: false,
      );
      if (mounted) {
        setState(() {});
      }
    }
  }

  _RadarInputs _parseInputs() {
    final qtd = int.tryParse(_qtdController.text.trim());
    final precoCompra = parseBrlParaCentavos(_precoCompraController.text);
    final precoVenda = parseBrlParaCentavos(_precoVendaController.text);
    final custoRota = parseBrlParaCentavos(_custoRotaController.text);
    final perdaBps = parsePercentualParaBps(_perdaController.text);

    return _RadarInputs(
      qtd: (qtd != null && qtd > 0) ? qtd : null,
      qtdErro: (qtd == null || qtd <= 0) ? 'Informe quantidade maior que 0' : null,
      precoCompraCentavos:
          (precoCompra != null && precoCompra >= 0) ? precoCompra : null,
      precoCompraErro: (precoCompra == null || precoCompra < 0)
          ? 'Valor em R\$ inválido'
          : null,
      precoVendaCentavos:
          (precoVenda != null && precoVenda >= 0) ? precoVenda : null,
      precoVendaErro: (precoVenda == null || precoVenda < 0)
          ? 'Valor em R\$ inválido'
          : null,
      custoRotaCentavos:
          (custoRota != null && custoRota >= 0) ? custoRota : null,
      custoRotaErro: (custoRota == null || custoRota < 0)
          ? 'Valor em R\$ inválido'
          : null,
      perdaBps: perdaBps,
      perdaErro: perdaBps == null ? 'Use 0% a 100%' : null,
    );
  }

  Future<void> _salvarPadrao(_RadarInputs inputs) async {
    if (inputs.precoVendaCentavos == null ||
        inputs.custoRotaCentavos == null ||
        inputs.perdaBps == null) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Corrija venda esperada, rota e perda antes de salvar.'),
        ),
      );
      return;
    }

    final current = widget.store.parametros;
    final perdaBps = inputs.perdaBps!;
    final currentMid = (current.perdaMinBps + current.perdaMaxBps) ~/ 2;

    final int minBps;
    final int maxBps;
    if (perdaBps == currentMid) {
      minBps = current.perdaMinBps;
      maxBps = current.perdaMaxBps;
    } else {
      final delta = perdaBps < 200
          ? perdaBps
          : (perdaBps > 9800 ? 10000 - perdaBps : 200);
      minBps = perdaBps - delta;
      maxBps = perdaBps + delta;
    }

    final novos = Parametros(
      ownerId: widget.store.config.ownerId,
      precoVendaEsperadoCentavos: inputs.precoVendaCentavos!,
      custoRotaCentavos: inputs.custoRotaCentavos!,
      perdaMinBps: minBps,
      perdaMaxBps: maxBps,
      id: current.id,
    );
    _ultimoParametroSincronizado = novos;

    final sincronizou = await widget.store.salvarParametros(novos);
    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text(
          sincronizou
              ? 'Padrão do Radar salvo e sincronizado.'
              : 'Padrão do Radar salvo no aparelho.',
        ),
      ),
    );
  }

  Future<void> _abrirFecharCompra(_RadarInputs inputs) async {
    if (inputs.qtd == null || inputs.precoCompraCentavos == null) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Informe quantidade e preço de compra válidos.'),
        ),
      );
      return;
    }

    final fechou = await showModalBottomSheet<bool>(
      context: context,
      isScrollControlled: true,
      builder: (context) => _FecharCompraSheet(
        store: widget.store,
        quantidade: inputs.qtd!,
        precoUnitCentavos: inputs.precoCompraCentavos!,
      ),
    );

    if (fechou == true && mounted) {
      widget.onCompraFechada();
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Compra fechada e registrada na viagem.'),
        ),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    final inputs = _parseInputs();
    final resultado = inputs.isValid
        ? widget.store.simularRadar(
            qtd: inputs.qtd!,
            precoCompraCentavos: inputs.precoCompraCentavos!,
            precoVendaCentavos: inputs.precoVendaCentavos!,
            custoRotaCentavos: inputs.custoRotaCentavos!,
            perdaBps: inputs.perdaBps!,
          )
        : null;

    return SingleChildScrollView(
      padding: const EdgeInsets.fromLTRB(16, 16, 16, 28),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          CargaCard(
          padding: const EdgeInsets.all(14),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const Text(
                'Dados da carga',
                style: CargaTextStyles.sectionTitle,
              ),
              const SizedBox(height: 12),
              Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Expanded(
                    child: TextField(
                      key: const Key('radar_qtd_field'),
                      controller: _qtdController,
                      keyboardType: TextInputType.number,
                      style: CargaTextStyles.tabular(CargaTextStyles.body),
                      decoration: InputDecoration(
                        labelText: 'Quantidade',
                        errorText: inputs.qtdErro,
                      ),
                      onChanged: (_) => setState(() {}),
                    ),
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: TextField(
                      key: const Key('radar_perda_field'),
                      controller: _perdaController,
                      keyboardType: const TextInputType.numberWithOptions(
                        decimal: true,
                      ),
                      style: CargaTextStyles.tabular(CargaTextStyles.body),
                      decoration: InputDecoration(
                        labelText: 'Perda esperada (%)',
                        suffixText: '%',
                        errorText: inputs.perdaErro,
                      ),
                      onChanged: (_) => setState(() {}),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 12),
              Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Expanded(
                    child: TextField(
                      key: const Key('radar_preco_compra_field'),
                      controller: _precoCompraController,
                      keyboardType: const TextInputType.numberWithOptions(
                        decimal: true,
                      ),
                      style: CargaTextStyles.tabular(CargaTextStyles.body),
                      decoration: InputDecoration(
                        labelText: 'Preço compra (R\$)',
                        prefixText: 'R\$ ',
                        errorText: inputs.precoCompraErro,
                      ),
                      onChanged: (_) => setState(() {}),
                    ),
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: TextField(
                      key: const Key('radar_preco_venda_field'),
                      controller: _precoVendaController,
                      keyboardType: const TextInputType.numberWithOptions(
                        decimal: true,
                      ),
                      style: CargaTextStyles.tabular(CargaTextStyles.body),
                      decoration: InputDecoration(
                        labelText: 'Venda esperada (R\$)',
                        prefixText: 'R\$ ',
                        errorText: inputs.precoVendaErro,
                      ),
                      onChanged: (_) => setState(() {}),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 12),
              TextField(
                key: const Key('radar_custo_rota_field'),
                controller: _custoRotaController,
                keyboardType: const TextInputType.numberWithOptions(
                  decimal: true,
                ),
                style: CargaTextStyles.tabular(CargaTextStyles.body),
                decoration: InputDecoration(
                  labelText: 'Custo da rota (R\$)',
                  prefixText: 'R\$ ',
                  errorText: inputs.custoRotaErro,
                ),
                onChanged: (_) => setState(() {}),
              ),
            ],
          ),
        ),
        const SizedBox(height: 14),
        if (resultado != null) ...[
          _ResultadoRadarCard(
            resultado: resultado,
            custoRotaCentavos: inputs.custoRotaCentavos!,
            params: widget.store.parametros,
          ),
          const SizedBox(height: 14),
        ],
        SizedBox(
          width: double.infinity,
          child: FilledButton(
            key: const Key('radar_fechar_compra_button'),
            onPressed: inputs.qtd != null && inputs.precoCompraCentavos != null
                ? () => _abrirFecharCompra(inputs)
                : null,
            child: const Text('Fechar compra'),
          ),
        ),
        const SizedBox(height: 10),
        SizedBox(
          width: double.infinity,
          child: OutlinedButton(
            key: const Key('radar_salvar_padrao_button'),
            onPressed: widget.store.isSaving ? null : () => _salvarPadrao(inputs),
            child: const Text('Salvar padrão do Radar'),
          ),
        ),
      ],
      ),
    );
  }
}

class _RadarInputs {
  final int? qtd;
  final String? qtdErro;
  final int? precoCompraCentavos;
  final String? precoCompraErro;
  final int? precoVendaCentavos;
  final String? precoVendaErro;
  final int? custoRotaCentavos;
  final String? custoRotaErro;
  final int? perdaBps;
  final String? perdaErro;

  const _RadarInputs({
    required this.qtd,
    required this.qtdErro,
    required this.precoCompraCentavos,
    required this.precoCompraErro,
    required this.precoVendaCentavos,
    required this.precoVendaErro,
    required this.custoRotaCentavos,
    required this.custoRotaErro,
    required this.perdaBps,
    required this.perdaErro,
  });

  bool get isValid =>
      qtd != null &&
      precoCompraCentavos != null &&
      precoVendaCentavos != null &&
      custoRotaCentavos != null &&
      perdaBps != null;
}

class _ResultadoRadarCard extends StatelessWidget {
  final ResultadoRadar resultado;
  final int custoRotaCentavos;
  final Parametros params;

  const _ResultadoRadarCard({
    required this.resultado,
    required this.custoRotaCentavos,
    required this.params,
  });

  @override
  Widget build(BuildContext context) {
    final esperada = resultado.cenarios['esperada']!;
    final margemBps = esperada.vendaEstimadaCentavos > 0
        ? divArred(
            esperada.lucroLiquidoCentavos * 10000,
            esperada.vendaEstimadaCentavos,
          )
        : 0;

    final (veredito, pill, bg, border, corLucro) =
        esperada.lucroLiquidoCentavos <= 0
            ? (
                'Prejuízo',
                StatusPill.danger('Prejuízo'),
                CargaColors.dangerBg,
                CargaColors.dangerBorder,
                CargaColors.danger,
              )
            : margemBps < 1000
                ? (
                    'Margem apertada',
                    StatusPill.warning('Margem apertada'),
                    CargaColors.warningBg,
                    CargaColors.warningBorder,
                    CargaColors.warning,
                  )
                : (
                    'Vale a compra',
                    StatusPill.positive('Vale a compra'),
                    CargaColors.surfaceSoft,
                    CargaColors.positiveBorder,
                    CargaColors.positive,
                  );

    final minCenario = resultado.cenarios['min'];
    final maxCenario = resultado.cenarios['max'];
    final mostrarFaixa = params.perdaMinBps != params.perdaMaxBps &&
        minCenario != null &&
        maxCenario != null;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        CargaCard(
          backgroundColor: bg,
          borderColor: border,
          padding: const EdgeInsets.all(16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  const Expanded(
                    child: Text(
                      'Lucro líquido esperado',
                      style: CargaTextStyles.label,
                    ),
                  ),
                  pill,
                ],
              ),
              const SizedBox(height: 6),
              Text(
                formatarBrlCentavos(esperada.lucroLiquidoCentavos),
                key: Key('radar_lucro_${veredito.toLowerCase()}'),
                style: CargaTextStyles.metricHero.copyWith(color: corLucro),
              ),
              const SizedBox(height: 14),
              Row(
                children: [
                  Expanded(
                    child: MetricTile(
                      label: 'Margem líquida',
                      value: formatarBpsPercentual(margemBps),
                      valueColor: corLucro,
                      backgroundColor: CargaColors.background,
                    ),
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: MetricTile(
                      label: 'Ponto de equilíbrio',
                      value: formatarBrlCentavos(esperada.precoEmpateCentavos),
                      helper: 'Teto unitário de compra',
                      backgroundColor: CargaColors.background,
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 10),
              Row(
                children: [
                  Expanded(
                    child: MetricTile(
                      label: 'Custo total',
                      value: formatarBrlCentavos(
                        resultado.capitalNecessarioCentavos,
                      ),
                      helper:
                          'Compra ${formatarBrlCentavos(resultado.investimentoCentavos)}',
                      backgroundColor: CargaColors.background,
                    ),
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: MetricTile(
                      label: 'Receita esperada',
                      value: formatarBrlCentavos(
                        esperada.vendaEstimadaCentavos,
                      ),
                      helper: '${esperada.vendaveis} un. vendáveis',
                      backgroundColor: CargaColors.background,
                    ),
                  ),
                ],
              ),
            ],
          ),
        ),
        if (mostrarFaixa) ...[
          const SizedBox(height: 12),
          CargaCard(
            padding: const EdgeInsets.all(14),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text(
                  'Faixa por cenário de perda',
                  style: CargaTextStyles.sectionTitle,
                ),
                const SizedBox(height: 10),
                _CenarioLinha(
                  titulo:
                      'Conservador (${formatarBpsPercentual(maxCenario.perdaBps)})',
                  cenario: maxCenario,
                ),
                const Divider(),
                _CenarioLinha(
                  titulo: 'Base (${formatarBpsPercentual(esperada.perdaBps)})',
                  cenario: esperada,
                ),
                const Divider(),
                _CenarioLinha(
                  titulo:
                      'Otimista (${formatarBpsPercentual(minCenario.perdaBps)})',
                  cenario: minCenario,
                ),
              ],
            ),
          ),
        ],
      ],
    );
  }
}

class _CenarioLinha extends StatelessWidget {
  final String titulo;
  final CenarioRadar cenario;

  const _CenarioLinha({
    required this.titulo,
    required this.cenario,
  });

  @override
  Widget build(BuildContext context) {
    final cor = cenario.lucroLiquidoCentavos >= 0
        ? CargaColors.positive
        : CargaColors.danger;
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 8),
      child: Row(
        children: [
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  titulo,
                  style: CargaTextStyles.tabular(CargaTextStyles.cardTitle),
                ),
                const SizedBox(height: 2),
                Text(
                  '${cenario.vendaveis} vendáveis — empate ${formatarBrlCentavos(cenario.precoEmpateCentavos)}',
                  style: CargaTextStyles.tabular(CargaTextStyles.bodyMuted)
                      .copyWith(fontSize: 12),
                ),
              ],
            ),
          ),
          const SizedBox(width: 10),
          Text(
            formatarBrlCentavos(cenario.lucroLiquidoCentavos),
            style: CargaTextStyles.metricSmall.copyWith(color: cor),
          ),
        ],
      ),
    );
  }
}

class _FecharCompraSheet extends StatefulWidget {
  final CargaStore store;
  final int quantidade;
  final int precoUnitCentavos;

  const _FecharCompraSheet({
    required this.store,
    required this.quantidade,
    required this.precoUnitCentavos,
  });

  @override
  State<_FecharCompraSheet> createState() => _FecharCompraSheetState();
}

class _FecharCompraSheetState extends State<_FecharCompraSheet> {
  final _produtoController = TextEditingController();
  final _unidadeController = TextEditingController();
  final _origemController = TextEditingController();
  final _novoFornecedorNomeController = TextEditingController();
  final _novoFornecedorTelefoneController = TextEditingController();

  String? _fornecedorSelecionadoId;
  bool _exibirNovoFornecedor = false;
  bool _salvandoFornecedor = false;
  bool _enviandoCompra = false;
  String? _erroModal;

  @override
  void initState() {
    super.initState();
    final fornecedores = widget.store.fornecedores;
    if (fornecedores.isNotEmpty) {
      _fornecedorSelecionadoId = fornecedores.first.id;
    } else {
      _exibirNovoFornecedor = true;
    }
    final viagem = widget.store.viagemAtual?.viagem;
    if (viagem != null) {
      _produtoController.text = viagem.produto ?? '';
      _unidadeController.text = viagem.unidade ?? '';
      _origemController.text = viagem.origem;
    }
  }

  @override
  void dispose() {
    _produtoController.dispose();
    _unidadeController.dispose();
    _origemController.dispose();
    _novoFornecedorNomeController.dispose();
    _novoFornecedorTelefoneController.dispose();
    super.dispose();
  }

  Future<void> _cadastrarFornecedor() async {
    final nome = _novoFornecedorNomeController.text.trim();
    if (nome.isEmpty) {
      setState(() {
        _erroModal = 'Informe o nome do fornecedor.';
      });
      return;
    }

    setState(() {
      _salvandoFornecedor = true;
      _erroModal = null;
    });

    final tel = _novoFornecedorTelefoneController.text.trim();
    final criado = await widget.store.cadastrarFornecedor(
      nome: nome,
      telefone: tel.isEmpty ? null : tel,
    );

    if (!mounted) return;
    if (criado == null) {
      setState(() {
        _salvandoFornecedor = false;
        _erroModal = widget.store.erroSync ??
            'Não foi possível cadastrar o fornecedor.';
      });
      return;
    }

    setState(() {
      _salvandoFornecedor = false;
      _fornecedorSelecionadoId = criado.id;
      _exibirNovoFornecedor = false;
      _novoFornecedorNomeController.clear();
      _novoFornecedorTelefoneController.clear();
    });
  }

  Future<void> _confirmarCompra() async {
    final fornecedores = widget.store.fornecedores;
    Parceiro? selecionado;
    for (final f in fornecedores) {
      if (f.id == _fornecedorSelecionadoId) {
        selecionado = f;
        break;
      }
    }

    final nomeDigitado = _novoFornecedorNomeController.text.trim();
    if (selecionado == null && nomeDigitado.isEmpty) {
      setState(() {
        _erroModal = 'Selecione ou cadastre um fornecedor.';
      });
      return;
    }

    setState(() {
      _enviandoCompra = true;
      _erroModal = null;
    });

    final resp = await widget.store.fecharCompra(
      input: FecharCompraInput(
        quantidade: widget.quantidade,
        precoUnitCentavos: widget.precoUnitCentavos,
        parceiroId: selecionado?.id,
        parceiroNome: selecionado?.nome ?? nomeDigitado,
        produto: _produtoController.text.trim().isEmpty
            ? null
            : _produtoController.text.trim(),
        unidade: _unidadeController.text.trim().isEmpty
            ? null
            : _unidadeController.text.trim(),
        origemViagem: _origemController.text.trim().isEmpty
            ? null
            : _origemController.text.trim(),
      ),
    );

    if (!mounted) return;
    if (resp == null) {
      setState(() {
        _enviandoCompra = false;
        _erroModal =
            widget.store.erroSync ?? 'Não foi possível confirmar a compra.';
      });
      return;
    }

    Navigator.of(context).pop(true);
  }

  @override
  Widget build(BuildContext context) {
    final fornecedores = widget.store.fornecedores;
    final viewInsets = MediaQuery.viewInsetsOf(context).bottom;
    final viewPadding = MediaQuery.viewPaddingOf(context).bottom;
    final totalCompra = widget.quantidade * widget.precoUnitCentavos;
    final busy = _salvandoFornecedor || _enviandoCompra;

    return SafeArea(
      child: SingleChildScrollView(
        padding: EdgeInsets.fromLTRB(
          20,
          20,
          20,
          20 + viewInsets + viewPadding,
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          mainAxisSize: MainAxisSize.min,
          children: [
            Row(
              children: [
                const Expanded(
                  child: Text(
                    'Fechar compra',
                    style: CargaTextStyles.pageTitle,
                  ),
                ),
                IconButton(
                  onPressed: busy ? null : () => Navigator.of(context).pop(),
                  tooltip: 'Fechar',
                  icon: const Icon(Icons.close),
                ),
              ],
            ),
            const SizedBox(height: 8),
            CargaCard(
              backgroundColor: CargaColors.surfaceSoft,
              borderColor: CargaColors.positiveBorder,
              padding: const EdgeInsets.all(12),
              child: Row(
                children: [
                  Expanded(
                    child: Text(
                      '${widget.quantidade} un. x ${formatarBrlCentavos(widget.precoUnitCentavos)}',
                      style: CargaTextStyles.tabular(CargaTextStyles.body),
                    ),
                  ),
                  Text(
                    formatarBrlCentavos(totalCompra),
                    style: CargaTextStyles.metricMedium.copyWith(
                      color: CargaColors.primary,
                    ),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 16),
            Row(
              children: [
                const Expanded(
                  child: Text(
                    'Fornecedor',
                    style: CargaTextStyles.sectionTitle,
                  ),
                ),
                TextButton(
                  key: const Key('compra_novo_fornecedor_toggle'),
                  onPressed: busy
                      ? null
                      : () {
                          setState(() {
                            _exibirNovoFornecedor = !_exibirNovoFornecedor;
                          });
                        },
                  child: Text(
                    _exibirNovoFornecedor
                        ? 'Usar existente'
                        : 'Novo fornecedor',
                  ),
                ),
              ],
            ),
            const SizedBox(height: 6),
            if (fornecedores.isNotEmpty)
              DropdownButtonFormField<String>(
                key: const Key('compra_fornecedor_dropdown'),
                initialValue: fornecedores.any(
                  (f) => f.id == _fornecedorSelecionadoId,
                )
                    ? _fornecedorSelecionadoId
                    : fornecedores.first.id,
                decoration: const InputDecoration(
                  labelText: 'Fornecedor selecionado',
                ),
                items: fornecedores
                    .where((f) => f.id != null)
                    .map(
                      (f) => DropdownMenuItem<String>(
                        value: f.id!,
                        child: Text(f.nome),
                      ),
                    )
                    .toList(),
                onChanged: busy
                    ? null
                    : (val) {
                        setState(() {
                          _fornecedorSelecionadoId = val;
                        });
                      },
              ),
            if (_exibirNovoFornecedor) ...[
              if (fornecedores.isNotEmpty) const SizedBox(height: 12),
              CargaCard(
                backgroundColor: CargaColors.surfaceSubtle,
                padding: const EdgeInsets.all(12),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text(
                      'Cadastro rápido de fornecedor',
                      style: CargaTextStyles.cardTitle,
                    ),
                    const SizedBox(height: 10),
                    TextField(
                      key: const Key('novo_fornecedor_nome_field'),
                      controller: _novoFornecedorNomeController,
                      decoration: const InputDecoration(
                        labelText: 'Nome do fornecedor',
                        hintText: 'Ex.: Fazenda Sol',
                      ),
                    ),
                    const SizedBox(height: 10),
                    TextField(
                      key: const Key('novo_fornecedor_telefone_field'),
                      controller: _novoFornecedorTelefoneController,
                      keyboardType: TextInputType.phone,
                      style: CargaTextStyles.tabular(CargaTextStyles.body),
                      decoration: const InputDecoration(
                        labelText: 'Telefone (opcional)',
                        hintText: '5511977776666',
                      ),
                    ),
                    const SizedBox(height: 10),
                    SizedBox(
                      width: double.infinity,
                      child: OutlinedButton(
                        key: const Key('novo_fornecedor_salvar_button'),
                        onPressed: busy ? null : _cadastrarFornecedor,
                        child: _salvandoFornecedor
                            ? const SizedBox(
                                width: 18,
                                height: 18,
                                child: CircularProgressIndicator(
                                  strokeWidth: 2,
                                  color: CargaColors.primary,
                                ),
                              )
                            : const Text('Salvar fornecedor'),
                      ),
                    ),
                  ],
                ),
              ),
            ],
            const SizedBox(height: 14),
            Row(
              children: [
                Expanded(
                  flex: 2,
                  child: TextField(
                    key: const Key('compra_produto_field'),
                    controller: _produtoController,
                    decoration: const InputDecoration(
                      labelText: 'Produto (opcional)',
                      hintText: 'Abacaxi',
                    ),
                  ),
                ),
                const SizedBox(width: 10),
                Expanded(
                  child: TextField(
                    key: const Key('compra_unidade_field'),
                    controller: _unidadeController,
                    decoration: const InputDecoration(
                      labelText: 'Unidade',
                      hintText: 'un / cx',
                    ),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 10),
            TextField(
              key: const Key('compra_origem_field'),
              controller: _origemController,
              decoration: const InputDecoration(
                labelText: 'Origem da viagem (opcional)',
                hintText: 'Ex.: Ceasa SP',
              ),
            ),
            if (_erroModal != null) ...[
              const SizedBox(height: 12),
              Container(
                width: double.infinity,
                padding: const EdgeInsets.all(12),
                decoration: BoxDecoration(
                  color: CargaColors.dangerBg,
                  borderRadius: BorderRadius.circular(10),
                  border: Border.all(color: CargaColors.dangerBorder),
                ),
                child: Text(
                  _erroModal!,
                  style: CargaTextStyles.body.copyWith(
                    color: CargaColors.danger,
                    fontSize: 13,
                  ),
                ),
              ),
            ],
            const SizedBox(height: 16),
            SizedBox(
              width: double.infinity,
              child: FilledButton(
                key: const Key('compra_confirmar_button'),
                onPressed: busy ? null : _confirmarCompra,
                child: _enviandoCompra
                    ? const SizedBox(
                        width: 18,
                        height: 18,
                        child: CircularProgressIndicator(
                          strokeWidth: 2,
                          color: Colors.white,
                        ),
                      )
                    : const Text('Confirmar compra'),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
