/// Aba 2: Radar offline de preço, margem e fechamento de compra.
library;

import 'package:carga_app/data/api_models.dart';
import 'package:carga_app/domain/domain.dart';
import 'package:carga_app/state/carga_store.dart';
import 'package:material_ui/material_ui.dart';

import 'carga_icons.dart';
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
  late String _unidadeSelecionada;

  @override
  void initState() {
    super.initState();
    final params = widget.store.parametros;
    _ultimoParametroSincronizado = params;
    _unidadeSelecionada =
        normalizarUnidade(widget.store.viagemAtual?.viagem?.unidade) ?? 'un';

    _qtdController = TextEditingController(text: '200');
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
        unidadeInicial: _unidadeSelecionada,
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
    final c = CargaColors.of(context);
    final t = CargaTextStyles.of(context);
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
    final params = widget.store.parametros;
    final minCenario = resultado?.cenarios['min'];
    final esperadaCenario = resultado?.cenarios['esperada'];
    final maxCenario = resultado?.cenarios['max'];
    final mostrarFaixa = resultado != null &&
        params.perdaMinBps != params.perdaMaxBps &&
        minCenario != null &&
        esperadaCenario != null &&
        maxCenario != null;

    final numericFieldStyle = CargaTextStyles.tabular(
      t.metricMedium,
    ).copyWith(fontSize: 20, fontWeight: FontWeight.w700);
    final affixStyle = t.label.copyWith(
      fontSize: 13,
      fontWeight: FontWeight.w700,
      color: c.inkMuted,
    );
    const fieldPadding = EdgeInsets.symmetric(horizontal: 10, vertical: 10);
    final podeFecharCompra =
        inputs.qtd != null && inputs.precoCompraCentavos != null;

    return SingleChildScrollView(
      padding: const EdgeInsets.fromLTRB(16, 12, 16, 24),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          if (resultado != null)
            _ResultadoRadarCard(
              key: const Key('radar_resultado_card'),
              resultado: resultado,
              qtd: inputs.qtd!,
              precoCompraCentavos: inputs.precoCompraCentavos!,
              unidade: _unidadeSelecionada,
            )
          else
            const _ResultadoInvalidoCard(
              key: Key('radar_resultado_invalido_card'),
            ),
          const SizedBox(height: 10),
          CargaCard(
            key: const Key('radar_dados_carga_card'),
            backgroundColor: c.paper,
            borderColor: c.inputBorder,
            padding: const EdgeInsets.all(12),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  'Dados da carga',
                  style: t.eyebrow,
                ),
                const SizedBox(height: 8),
                Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Expanded(
                      child: TextField(
                        key: const Key('radar_qtd_field'),
                        controller: _qtdController,
                        keyboardType: TextInputType.number,
                        style: numericFieldStyle,
                        decoration: InputDecoration(
                          isDense: true,
                          contentPadding: fieldPadding,
                          labelText: 'Quantidade',
                          errorText: inputs.qtdErro,
                        ),
                        onChanged: (_) => setState(() {}),
                      ),
                    ),
                    const SizedBox(width: 8),
                    Expanded(
                      child: TextField(
                        key: const Key('radar_perda_field'),
                        controller: _perdaController,
                        keyboardType: const TextInputType.numberWithOptions(
                          decimal: true,
                        ),
                        style: numericFieldStyle,
                        decoration: InputDecoration(
                          isDense: true,
                          contentPadding: fieldPadding,
                          labelText: 'Perda esperada (%)',
                          suffixText: '%',
                          suffixStyle: affixStyle,
                          errorText: inputs.perdaErro,
                        ),
                        onChanged: (_) => setState(() {}),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 8),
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
                        style: numericFieldStyle,
                        decoration: InputDecoration(
                          isDense: true,
                          contentPadding: fieldPadding,
                          labelText: 'Preço compra (R\$)',
                          prefixText: 'R\$ ',
                          prefixStyle: affixStyle,
                          errorText: inputs.precoCompraErro,
                        ),
                        onChanged: (_) => setState(() {}),
                      ),
                    ),
                    const SizedBox(width: 8),
                    Expanded(
                      child: TextField(
                        key: const Key('radar_preco_venda_field'),
                        controller: _precoVendaController,
                        keyboardType: const TextInputType.numberWithOptions(
                          decimal: true,
                        ),
                        style: numericFieldStyle,
                        decoration: InputDecoration(
                          isDense: true,
                          contentPadding: fieldPadding,
                          labelText: 'Venda esperada (R\$)',
                          prefixText: 'R\$ ',
                          prefixStyle: affixStyle,
                          errorText: inputs.precoVendaErro,
                        ),
                        onChanged: (_) => setState(() {}),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 8),
                TextField(
                  key: const Key('radar_custo_rota_field'),
                  controller: _custoRotaController,
                  keyboardType: const TextInputType.numberWithOptions(
                    decimal: true,
                  ),
                  style: numericFieldStyle,
                  decoration: InputDecoration(
                    isDense: true,
                    contentPadding: fieldPadding,
                    labelText: 'Custo da rota (R\$)',
                    prefixText: 'R\$ ',
                    prefixStyle: affixStyle,
                    errorText: inputs.custoRotaErro,
                  ),
                  onChanged: (_) => setState(() {}),
                ),
                const SizedBox(height: 10),
                Text(
                  'Unidade da carga',
                  style: t.label,
                ),
                const SizedBox(height: 6),
                UnidadeQuickChips(
                  key: const Key('radar_unidade_chips'),
                  selecionada: _unidadeSelecionada,
                  onSelected: (unidade) {
                    setState(() {
                      _unidadeSelecionada = unidade;
                    });
                  },
                ),
              ],
            ),
          ),
          if (mostrarFaixa) ...[
            const SizedBox(height: 12),
            _FaixaCenariosCard(
              minCenario: minCenario,
              baseCenario: esperadaCenario,
              maxCenario: maxCenario,
            ),
          ],
          const SizedBox(height: 14),
          SizedBox(
            width: double.infinity,
            child: FilledButton(
              key: const Key('radar_fechar_compra_button'),
              onPressed:
                  podeFecharCompra ? () => _abrirFecharCompra(inputs) : null,
              child: Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  CargaIcon(
                    name: CargaIconName.packagePlus,
                    size: 20,
                    color: podeFecharCompra ? c.onAccent : c.inkMuted,
                  ),
                  const SizedBox(width: 8),
                  const Text('Fechar compra'),
                ],
              ),
            ),
          ),
          const SizedBox(height: 10),
          SizedBox(
            width: double.infinity,
            child: OutlinedButton(
              key: const Key('radar_salvar_padrao_button'),
              onPressed:
                  widget.store.isSaving ? null : () => _salvarPadrao(inputs),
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
  final int qtd;
  final int precoCompraCentavos;
  final String unidade;

  const _ResultadoRadarCard({
    super.key,
    required this.resultado,
    required this.qtd,
    required this.precoCompraCentavos,
    this.unidade = 'un',
  });

  @override
  Widget build(BuildContext context) {
    final c = CargaColors.of(context);
    final t = CargaTextStyles.of(context);
    final esperada = resultado.cenarios['esperada']!;
    final perdasEstimadas = qtd - esperada.vendaveis;
    final unidadeCurta = formatarUnidadeExibicao(unidade);
    final receitaHelper = perdasEstimadas == 0
        ? '$qtd $unidadeCurta sem perda = ${esperada.vendaveis} vendáveis'
        : '$qtd $unidadeCurta − $perdasEstimadas ${perdasEstimadas == 1 ? 'perda' : 'perdas'} = ${esperada.vendaveis} vendáveis';
    final margemBps = esperada.vendaEstimadaCentavos > 0
        ? divArred(
            esperada.lucroLiquidoCentavos * 10000,
            esperada.vendaEstimadaCentavos,
          )
        : 0;
    final diffTetoCentavos =
        precoCompraCentavos - esperada.precoEmpateCentavos;
    final (tetoMensagem, tetoCor, tetoBg, tetoBorder, tetoIconeWidget) =
        diffTetoCentavos > 0
            ? (
                'Você está pagando ${formatarBrlCentavos(diffTetoCentavos)} acima do teto',
                c.warning,
                c.warningBg,
                c.warningBorder,
                Icon(
                  Icons.warning_amber_rounded,
                  size: 16,
                  color: c.warning,
                ),
              )
            : diffTetoCentavos == 0
                ? (
                    'Preço no limite do teto de compra',
                    c.inkMuted,
                    c.surfaceSubtle,
                    c.border,
                    Icon(
                      Icons.info_outline,
                      size: 16,
                      color: c.inkMuted,
                    ),
                  )
                : (
                    '${formatarBrlCentavos(-diffTetoCentavos)} abaixo do teto de compra',
                    c.positive,
                    c.positiveBg,
                    c.positiveBorder,
                    CargaIcon(
                      name: CargaIconName.check,
                      size: 16,
                      color: c.positive,
                    ),
                  );

    final (veredito, stamp, corLucro) = esperada.lucroLiquidoCentavos < 0
        ? (
            'Prejuízo',
            CargaStamp.red('PREJUÍZO'),
            c.danger,
          )
        : esperada.lucroLiquidoCentavos == 0
            ? (
                'Empate',
                CargaStamp.gray('EMPATE'),
                c.neutral,
              )
            : margemBps < 1000
                ? (
                    'Margem apertada',
                    CargaStamp.amber('MARGEM APERTADA'),
                    c.warning,
                  )
                : (
                    'Vale a compra',
                    CargaStamp.green('VALE A COMPRA'),
                    c.positive,
                  );

    const tilePadding = EdgeInsets.symmetric(horizontal: 10, vertical: 8);

    return CargaCard(
      backgroundColor: c.paper,
      borderColor: c.ink,
      borderWidth: 2,
      padding: const EdgeInsets.all(12),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      'Lucro líquido esperado',
                      style: t.eyebrow,
                    ),
                    const SizedBox(height: 2),
                    FittedBox(
                      fit: BoxFit.scaleDown,
                      alignment: Alignment.centerLeft,
                      child: Text(
                        formatarBrlCentavos(esperada.lucroLiquidoCentavos),
                        key: Key('radar_lucro_${veredito.toLowerCase()}'),
                        style: t.metricHero.copyWith(
                          fontSize: 32,
                          color: corLucro,
                        ),
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(width: 8),
              Padding(
                padding: const EdgeInsets.only(top: 2),
                child: stamp,
              ),
            ],
          ),
          const SizedBox(height: 8),
          IntrinsicHeight(
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Expanded(
                  child: MetricTile(
                    label: 'Margem líquida',
                    value: formatarBpsPercentual(margemBps),
                    valueColor: corLucro,
                    backgroundColor: c.ground,
                    padding: tilePadding,
                  ),
                ),
                const SizedBox(width: 8),
                Expanded(
                  child: MetricTile(
                    label: 'Ponto de equilíbrio',
                    value: formatarBrlCentavos(esperada.precoEmpateCentavos),
                    helper: 'Teto máximo p/ não perder',
                    backgroundColor: c.ground,
                    padding: tilePadding,
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(height: 8),
          IntrinsicHeight(
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Expanded(
                  child: MetricTile(
                    label: 'Custo total',
                    value: formatarBrlCentavos(
                      resultado.capitalNecessarioCentavos,
                    ),
                    helper:
                        'Compra ${formatarBrlCentavos(resultado.investimentoCentavos)}',
                    backgroundColor: c.ground,
                    padding: tilePadding,
                  ),
                ),
                const SizedBox(width: 8),
                Expanded(
                  child: MetricTile(
                    label: 'Receita esperada',
                    value: formatarBrlCentavos(
                      esperada.vendaEstimadaCentavos,
                    ),
                    helper: receitaHelper,
                    backgroundColor: c.ground,
                    padding: tilePadding,
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(height: 8),
          const ReceiptRule(),
          const SizedBox(height: 8),
          Container(
            key: const Key('radar_teto_alerta'),
            width: double.infinity,
            padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
            decoration: BoxDecoration(
              color: tetoBg,
              borderRadius: BorderRadius.circular(CargaRadii.sm),
              border: Border.all(color: tetoBorder, width: 1),
            ),
            child: Row(
              children: [
                tetoIconeWidget,
                const SizedBox(width: 6),
                Expanded(
                  child: Text(
                    tetoMensagem,
                    style: CargaTextStyles.tabular(t.body).copyWith(
                      fontSize: 12,
                      fontWeight: FontWeight.w700,
                      color: tetoCor,
                      height: 1.2,
                    ),
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _ResultadoInvalidoCard extends StatelessWidget {
  const _ResultadoInvalidoCard({super.key});

  @override
  Widget build(BuildContext context) {
    final c = CargaColors.of(context);
    final t = CargaTextStyles.of(context);
    return CargaCard(
      backgroundColor: c.warningBg,
      borderColor: c.warningBorder,
      borderWidth: 1.5,
      padding: const EdgeInsets.all(12),
      child: Row(
        children: [
          Icon(
            Icons.info_outline,
            color: c.warning,
            size: 20,
          ),
          const SizedBox(width: 10),
          Expanded(
            child: Text(
              'Há campos inválidos. Corrija os dados da carga para calcular o resultado.',
              style: t.body.copyWith(
                color: c.warning,
                fontSize: 13,
                fontWeight: FontWeight.w600,
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _FaixaCenariosCard extends StatelessWidget {
  final CenarioRadar minCenario;
  final CenarioRadar baseCenario;
  final CenarioRadar maxCenario;

  const _FaixaCenariosCard({
    required this.minCenario,
    required this.baseCenario,
    required this.maxCenario,
  });

  @override
  Widget build(BuildContext context) {
    final c = CargaColors.of(context);
    final t = CargaTextStyles.of(context);
    return CargaCard(
      backgroundColor: c.paper,
      borderColor: c.inputBorder,
      padding: const EdgeInsets.all(12),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Expanded(
                child: Text(
                  'Faixa por cenário de perda',
                  style: t.sectionTitle,
                ),
              ),
              const SizedBox(width: 8),
              Text(
                'Lucro estimado',
                style: t.label,
              ),
            ],
          ),
          const SizedBox(height: 10),
          ClipRRect(
            borderRadius: BorderRadius.circular(CargaRadii.sm),
            child: Container(
              decoration: BoxDecoration(
                color: c.ground,
                borderRadius: BorderRadius.circular(CargaRadii.sm),
                border: Border.all(color: c.borderSoft, width: 1),
              ),
              child: IntrinsicHeight(
                child: Row(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Expanded(
                      child: _CenarioColuna(
                        titulo:
                            'Conservador (${formatarBpsPercentual(maxCenario.perdaBps)})',
                        cenario: maxCenario,
                      ),
                    ),
                    Container(width: 1, color: c.borderSoft),
                    Expanded(
                      child: _CenarioColuna(
                        titulo:
                            'Base (${formatarBpsPercentual(baseCenario.perdaBps)})',
                        cenario: baseCenario,
                        destaque: true,
                      ),
                    ),
                    Container(width: 1, color: c.borderSoft),
                    Expanded(
                      child: _CenarioColuna(
                        titulo:
                            'Otimista (${formatarBpsPercentual(minCenario.perdaBps)})',
                        cenario: minCenario,
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _CenarioColuna extends StatelessWidget {
  final String titulo;
  final CenarioRadar cenario;
  final bool destaque;

  const _CenarioColuna({
    required this.titulo,
    required this.cenario,
    this.destaque = false,
  });

  @override
  Widget build(BuildContext context) {
    final c = CargaColors.of(context);
    final t = CargaTextStyles.of(context);
    final (rotulo, corRotulo) = cenario.lucroLiquidoCentavos > 0
        ? ('Lucro', c.positive)
        : cenario.lucroLiquidoCentavos == 0
            ? ('Empate', c.neutralDark)
            : ('Prejuízo', c.danger);

    return Container(
      color: destaque ? c.paper : c.ground,
      padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 8),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          FittedBox(
            fit: BoxFit.scaleDown,
            child: Text(
              titulo,
              maxLines: 1,
              style: CargaTextStyles.tabular(t.label).copyWith(
                fontSize: 11,
                fontWeight: FontWeight.w700,
                color: c.ink,
              ),
            ),
          ),
          const SizedBox(height: 4),
          Text(
            rotulo,
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            style: t.label.copyWith(
              fontSize: 10.5,
              fontWeight: FontWeight.w700,
              color: corRotulo,
            ),
          ),
          const SizedBox(height: 2),
          FittedBox(
            fit: BoxFit.scaleDown,
            child: Text(
              formatarBrlCentavos(cenario.lucroLiquidoCentavos),
              maxLines: 1,
              style: t.metricSmall.copyWith(
                fontSize: 18,
                fontWeight: FontWeight.w800,
                color: corRotulo,
              ),
            ),
          ),
          const SizedBox(height: 3),
          FittedBox(
            fit: BoxFit.scaleDown,
            child: Text(
              'teto ${formatarBrlCentavos(cenario.precoEmpateCentavos)}',
              maxLines: 1,
              style:
                  CargaTextStyles.tabular(t.bodyMuted).copyWith(fontSize: 11),
            ),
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
  final String unidadeInicial;

  const _FecharCompraSheet({
    required this.store,
    required this.quantidade,
    required this.precoUnitCentavos,
    this.unidadeInicial = 'un',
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
  bool _unidadeEditadaManualmente = false;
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
    final unViagem = normalizarUnidade(viagem?.unidade);
    final unPadrao = unViagem ?? normalizarUnidade(widget.unidadeInicial);
    if (viagem != null) {
      _produtoController.text = viagem.produto ?? '';
      _origemController.text = viagem.origem;
    }
    if (unPadrao != null) {
      _unidadeController.text = unPadrao;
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

    final unidadeTexto = _unidadeController.text.trim();
    final unidadeNormalizada = normalizarUnidade(unidadeTexto);
    if (unidadeTexto.isNotEmpty && unidadeNormalizada == null) {
      setState(() {
        _erroModal = 'Informe uma unidade válida (ex.: un, cx, kg, sc).';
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
        unidade: unidadeNormalizada,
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
    final c = CargaColors.of(context);
    final t = CargaTextStyles.of(context);
    final fornecedores = widget.store.fornecedores;
    final viewInsets = MediaQuery.viewInsetsOf(context).bottom;
    final viewPadding = MediaQuery.viewPaddingOf(context).bottom;
    final totalCompra = widget.quantidade * widget.precoUnitCentavos;
    final busy = _salvandoFornecedor || _enviandoCompra;
    final unidadeResumo = formatarUnidadeExibicao(_unidadeController.text);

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
                Expanded(
                  child: Text(
                    'Fechar compra',
                    style: t.pageTitle,
                  ),
                ),
                IconButton(
                  onPressed: busy ? null : () => Navigator.of(context).pop(),
                  tooltip: 'Fechar',
                  icon: CargaIcon(
                    name: CargaIconName.close,
                    size: 20,
                    color: c.ink,
                  ),
                ),
              ],
            ),
            const SizedBox(height: 8),
            CargaCard(
              backgroundColor: c.paper,
              borderColor: c.ink,
              borderWidth: 1.5,
              padding: const EdgeInsets.all(12),
              child: Row(
                children: [
                  Expanded(
                    child: Text(
                      '${widget.quantidade} $unidadeResumo x ${formatarBrlCentavos(widget.precoUnitCentavos)}',
                      style: CargaTextStyles.tabular(t.body)
                          .copyWith(fontWeight: FontWeight.w600),
                    ),
                  ),
                  Text(
                    formatarBrlCentavos(totalCompra),
                    style: t.metricMedium.copyWith(
                      color: c.ink,
                    ),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 12),
            const ReceiptRule(),
            const SizedBox(height: 12),
            Row(
              children: [
                Expanded(
                  child: Text(
                    'Fornecedor',
                    style: t.sectionTitle,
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
                backgroundColor: c.paper,
                borderColor: c.inputBorder,
                padding: const EdgeInsets.all(12),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      'Cadastro rápido de fornecedor',
                      style: t.cardTitle,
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
                      style: CargaTextStyles.tabular(t.body),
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
                            ? SizedBox(
                                width: 18,
                                height: 18,
                                child: CircularProgressIndicator(
                                  strokeWidth: 2,
                                  color: c.ink,
                                ),
                              )
                            : const Text('Salvar fornecedor'),
                      ),
                    ),
                  ],
                ),
              ),
            ],
            const SizedBox(height: 12),
            const ReceiptRule(),
            const SizedBox(height: 12),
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
                    onChanged: (valor) {
                      if (_unidadeController.text.trim().isEmpty ||
                          !_unidadeEditadaManualmente) {
                        final sugerida =
                            widget.store.unidadeParaProduto(valor);
                        if (sugerida != null &&
                            sugerida != _unidadeController.text) {
                          _unidadeController.text = sugerida;
                        }
                      }
                      setState(() {});
                    },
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
                    onChanged: (valor) {
                      _unidadeEditadaManualmente = valor.trim().isNotEmpty;
                      setState(() {});
                    },
                  ),
                ),
              ],
            ),
            const SizedBox(height: 8),
            UnidadeQuickChips(
              key: const Key('compra_unidade_chips'),
              selecionada: _unidadeController.text,
              enabled: !busy,
              onSelected: (unidade) {
                setState(() {
                  _unidadeEditadaManualmente = true;
                  _unidadeController.text = unidade;
                });
              },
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
                  color: c.dangerBg,
                  borderRadius: BorderRadius.circular(CargaRadii.sm),
                  border: Border.all(color: c.dangerBorder),
                ),
                child: Text(
                  _erroModal!,
                  style: t.body.copyWith(
                    color: c.danger,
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
                    ? SizedBox(
                        width: 18,
                        height: 18,
                        child: CircularProgressIndicator(
                          strokeWidth: 2,
                          color: c.onAccent,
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
