/// Aba 1: Painel da viagem aberta com métricas e lançamentos confirmados.
library;

import 'package:carga_app/data/api_models.dart';
import 'package:carga_app/domain/domain.dart';
import 'package:carga_app/state/carga_store.dart';
import 'package:material_ui/material_ui.dart';

import 'carga_icons.dart';
import 'theme.dart';
import 'widgets.dart';

/// Painel operacional da viagem atualmente aberta.
class PainelViagemScreen extends StatelessWidget {
  final CargaStore store;
  final VoidCallback onGoToRadar;
  final VoidCallback onGoToFiado;
  final VoidCallback onOpenConfig;

  const PainelViagemScreen({
    super.key,
    required this.store,
    required this.onGoToRadar,
    required this.onGoToFiado,
    required this.onOpenConfig,
  });

  @override
  Widget build(BuildContext context) {
    final c = CargaColors.of(context);
    final payload = store.viagemAtual;
    final temViagem = payload != null && payload.temViagemAberta;

    return RefreshIndicator(
      color: c.ink,
      backgroundColor: c.paper,
      onRefresh: () async {
        await store.sincronizarTudo();
      },
      child: ListView(
        physics: const AlwaysScrollableScrollPhysics(),
        padding: const EdgeInsets.fromLTRB(16, 14, 16, 28),
        children: [
          SyncStatusStrip(
            store: store,
            onSync: () => store.sincronizarTudo(),
            onOpenConfig: onOpenConfig,
          ),
          const SizedBox(height: 16),
          if (!temViagem)
            _PainelSemViagemCard(
              onAbrirViagem: () => _abrirModalViagem(context),
              onGoToRadar: onGoToRadar,
            )
          else ...[
            _ViagemHeroCard(
              payload: payload,
              onGoToFiado: onGoToFiado,
              onOpenDetalhes: payload.metricas == null
                  ? null
                  : () => _abrirMaisDetalhes(context, payload),
            ),
            const SizedBox(height: 22),
            _LancamentosSection(
              lancamentos: payload.lancamentos,
              unidade: payload.viagem?.unidade,
            ),
          ],
        ],
      ),
    );
  }

  Future<void> _abrirModalViagem(BuildContext context) async {
    final c = CargaColors.of(context);
    final abriu = await showModalBottomSheet<bool>(
      context: context,
      isScrollControlled: true,
      backgroundColor: c.ground,
      shape: RoundedRectangleBorder(
        borderRadius: const BorderRadius.vertical(top: Radius.circular(10)),
        side: BorderSide(color: c.ink, width: 1.5),
      ),
      builder: (_) => _AbrirViagemSheet(
        store: store,
        onOpenConfig: onOpenConfig,
      ),
    );
    if (abriu == true && context.mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Viagem aberta com sucesso.'),
        ),
      );
    }
  }

  Future<void> _abrirMaisDetalhes(
    BuildContext context,
    ViagemAtualPayload payload,
  ) async {
    final c = CargaColors.of(context);
    final viagem = payload.viagem;
    final metricas = payload.metricas;
    if (viagem == null || metricas == null) return;

    await showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      backgroundColor: c.ground,
      shape: RoundedRectangleBorder(
        borderRadius: const BorderRadius.vertical(top: Radius.circular(10)),
        side: BorderSide(color: c.ink, width: 1.5),
      ),
      builder: (_) => _MaisDetalhesViagemSheet(
        viagem: viagem,
        metricas: metricas,
        fiadoTotalEmAbertoCentavos: payload.fiadoTotalEmAbertoCentavos,
        onGoToFiado: () {
          Navigator.of(context).pop();
          onGoToFiado();
        },
      ),
    );
  }
}

class _PainelSemViagemCard extends StatelessWidget {
  final VoidCallback onAbrirViagem;
  final VoidCallback onGoToRadar;

  const _PainelSemViagemCard({
    required this.onAbrirViagem,
    required this.onGoToRadar,
  });

  @override
  Widget build(BuildContext context) {
    final c = CargaColors.of(context);
    final t = CargaTextStyles.of(context);

    return CargaCard(
      backgroundColor: c.paper,
      borderColor: c.border,
      padding: const EdgeInsets.all(20),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Container(
                width: 44,
                height: 44,
                decoration: BoxDecoration(
                  color: c.ground,
                  borderRadius: BorderRadius.circular(CargaRadii.sm),
                  border: Border.all(color: c.border, width: 1),
                ),
                child: Center(
                  child: CargaIcon(
                    name: CargaIconName.truck,
                    color: c.ink,
                    size: 22,
                  ),
                ),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      'VIAGEM ATUAL',
                      style: t.eyebrow,
                    ),
                    const SizedBox(height: 2),
                    Text(
                      'Nenhuma viagem aberta no momento',
                      style: t.sectionTitle,
                    ),
                  ],
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          Text(
            'Abra uma viagem para acompanhar gastos e lançamentos desde a saída, ou simule uma compra no Radar.',
            style: t.bodyMuted,
          ),
          const SizedBox(height: 16),
          const ReceiptRule(),
          const SizedBox(height: 16),
          SizedBox(
            width: double.infinity,
            child: FilledButton(
              key: const Key('painel_abrir_viagem_button'),
              onPressed: onAbrirViagem,
              child: const Text('Abrir viagem'),
            ),
          ),
          const SizedBox(height: 10),
          SizedBox(
            width: double.infinity,
            child: OutlinedButton(
              onPressed: onGoToRadar,
              child: const Text('Simular compra no Radar'),
            ),
          ),
        ],
      ),
    );
  }
}

class _AbrirViagemSheet extends StatefulWidget {
  final CargaStore store;
  final VoidCallback onOpenConfig;

  const _AbrirViagemSheet({
    required this.store,
    required this.onOpenConfig,
  });

  @override
  State<_AbrirViagemSheet> createState() => _AbrirViagemSheetState();
}

class _AbrirViagemSheetState extends State<_AbrirViagemSheet> {
  final _origemController = TextEditingController();
  final _produtoController = TextEditingController();
  final _unidadeController = TextEditingController();

  bool _enviando = false;
  bool _unidadeEditadaManualmente = false;
  String? _erroModal;

  @override
  void dispose() {
    _origemController.dispose();
    _produtoController.dispose();
    _unidadeController.dispose();
    super.dispose();
  }

  Future<void> _confirmarAbertura() async {
    final origem = _origemController.text.trim();
    if (origem.isEmpty) {
      setState(() {
        _erroModal = 'Informe a origem ou rota da viagem.';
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
      _enviando = true;
      _erroModal = null;
    });

    final resp = await widget.store.abrirViagem(
      input: AbrirViagemInput(
        origem: origem,
        produto: _produtoController.text.trim().isEmpty
            ? null
            : _produtoController.text.trim(),
        unidade: unidadeNormalizada,
      ),
    );

    if (!mounted) return;
    if (resp == null) {
      setState(() {
        _enviando = false;
        _erroModal =
            widget.store.erroSync ?? 'Não foi possível abrir a viagem.';
      });
      return;
    }

    Navigator.of(context).pop(true);
  }

  @override
  Widget build(BuildContext context) {
    final c = CargaColors.of(context);
    final t = CargaTextStyles.of(context);
    final bottomInset = MediaQuery.of(context).viewInsets.bottom;
    final configured = widget.store.isApiConfigured;

    return Padding(
      padding: EdgeInsets.fromLTRB(20, 18, 20, bottomInset + 24),
      child: SingleChildScrollView(
        child: Column(
          mainAxisSize: MainAxisSize.min,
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
                        'NOVA VIAGEM',
                        style: t.eyebrow,
                      ),
                      const SizedBox(height: 2),
                      Text(
                        'Abrir nova viagem',
                        style: t.pageTitle,
                      ),
                    ],
                  ),
                ),
                IconButton(
                  onPressed: _enviando ? null : () => Navigator.of(context).pop(),
                  icon: CargaIcon(
                    name: CargaIconName.close,
                    size: 20,
                    color: c.ink,
                  ),
                  tooltip: 'Fechar',
                ),
              ],
            ),
            const SizedBox(height: 6),
            Text(
              'Informe a rota para começar a registrar despesas, compras e vendas desta viagem.',
              style: t.bodyMuted,
            ),
            const SizedBox(height: 14),
            const ReceiptRule(),
            const SizedBox(height: 16),
            TextField(
              key: const Key('abrir_viagem_origem_field'),
              controller: _origemController,
              textCapitalization: TextCapitalization.sentences,
              decoration: const InputDecoration(
                labelText: 'Origem ou rota',
                hintText: 'Ex.: CEASA Caruaru',
              ),
            ),
            const SizedBox(height: 12),
            Row(
              children: [
                Expanded(
                  flex: 3,
                  child: TextField(
                    key: const Key('abrir_viagem_produto_field'),
                    controller: _produtoController,
                    textCapitalization: TextCapitalization.sentences,
                    decoration: const InputDecoration(
                      labelText: 'Produto (opcional)',
                      hintText: 'Ex.: Tomate',
                    ),
                    onChanged: (texto) {
                      if (_unidadeController.text.trim().isEmpty ||
                          !_unidadeEditadaManualmente) {
                        final sugerida =
                            widget.store.unidadeParaProduto(texto);
                        if (sugerida != null &&
                            sugerida != _unidadeController.text) {
                          setState(() {
                            _unidadeController.text = sugerida;
                          });
                        }
                      }
                    },
                  ),
                ),
                const SizedBox(width: 10),
                Expanded(
                  flex: 2,
                  child: TextField(
                    key: const Key('abrir_viagem_unidade_field'),
                    controller: _unidadeController,
                    decoration: const InputDecoration(
                      labelText: 'Unidade',
                      hintText: 'cx, kg, un',
                    ),
                    onChanged: (texto) {
                      setState(() {
                        _unidadeEditadaManualmente = texto.trim().isNotEmpty;
                      });
                    },
                  ),
                ),
              ],
            ),
            const SizedBox(height: 8),
            UnidadeQuickChips(
              key: const Key('abrir_viagem_unidade_chips'),
              selecionada: _unidadeController.text,
              enabled: !_enviando,
              onSelected: (unidade) {
                setState(() {
                  _unidadeEditadaManualmente = true;
                  _unidadeController.text = unidade;
                });
              },
            ),
            if (!configured) ...[
              const SizedBox(height: 12),
              Container(
                width: double.infinity,
                padding: const EdgeInsets.all(12),
                decoration: BoxDecoration(
                  color: c.warningBg,
                  borderRadius: BorderRadius.circular(CargaRadii.sm),
                  border: Border.all(color: c.warningBorder),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      'Servidor não configurado. Configure a URL e o token da API para abrir a viagem.',
                      style: t.bodyMuted,
                    ),
                    const SizedBox(height: 8),
                    OutlinedButton(
                      onPressed: () {
                        Navigator.of(context).pop(false);
                        widget.onOpenConfig();
                      },
                      child: const Text('Configurar servidor'),
                    ),
                  ],
                ),
              ),
            ],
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
                  ),
                ),
              ),
            ],
            const SizedBox(height: 18),
            SizedBox(
              width: double.infinity,
              child: FilledButton(
                key: const Key('abrir_viagem_confirmar_button'),
                onPressed: _enviando ? null : _confirmarAbertura,
                child: _enviando
                    ? SizedBox(
                        width: 20,
                        height: 20,
                        child: CircularProgressIndicator(
                          strokeWidth: 2.2,
                          color: c.onAccent,
                        ),
                      )
                    : const Text('Abrir viagem'),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _ViagemHeroCard extends StatelessWidget {
  final ViagemAtualPayload payload;
  final VoidCallback onGoToFiado;
  final VoidCallback? onOpenDetalhes;

  const _ViagemHeroCard({
    required this.payload,
    required this.onGoToFiado,
    this.onOpenDetalhes,
  });

  @override
  Widget build(BuildContext context) {
    final c = CargaColors.of(context);
    final t = CargaTextStyles.of(context);
    final viagem = payload.viagem!;
    final metricas = payload.metricas;
    final resumo = metricas?.resumo;

    final unidadeLimpa = normalizarUnidade(viagem.unidade);
    final unidadeLabel = unidadeLimpa != null ? ' $unidadeLimpa' : ' un.';
    final produtoLabel = [
      if (viagem.produto != null && viagem.produto!.trim().isNotEmpty)
        viagem.produto!.trim(),
      if (unidadeLimpa != null) '($unidadeLimpa)',
    ].join(' ');

    final estoque = resumo?.estoque ?? 0;
    final qtdComprada = metricas?.qtdComprada ?? 0;
    final qtdVendida = metricas?.qtdVendida ?? 0;
    final qtdPerdida = metricas?.qtdPerdida ?? 0;
    final totalVendas = resumo?.totalVendasCentavos ?? 0;
    final totalRecebido = metricas?.totalRecebidoVendasCentavos ?? 0;
    final fiadoViagem = metricas?.totalFiadoVendasCentavos ?? 0;
    final fiadoGeral = payload.fiadoTotalEmAbertoCentavos;
    final custosTotais =
        (resumo?.totalComprasCentavos ?? 0) + (resumo?.totalGastosCentavos ?? 0);
    final exibirInvestidoSemVendas =
        qtdVendida == 0 && totalVendas == 0 && custosTotais > 0;

    final quebraEstoque = [
      'Compra $qtdComprada',
      'Venda $qtdVendida',
      if (qtdPerdida > 0) 'Perda $qtdPerdida',
    ].join(' / ');

    final int? vendidoBps = qtdComprada > 0
        ? divArred(qtdVendida * 10000, qtdComprada).clamp(0, 10000)
        : null;
    final double? progressoVendido = qtdComprada > 0
        ? (qtdVendida / qtdComprada).clamp(0.0, 1.0)
        : null;

    final fiadoHelper = fiadoGeral != fiadoViagem
        ? 'Geral ${formatarBrlCentavos(fiadoGeral)}'
        : 'Ver clientes';
    final fiadoSubtitle =
        fiadoHelper == 'Ver clientes' ? 'Ver clientes →' : fiadoHelper;

    return Column(
      key: const Key('painel_viagem_hero_card'),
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
                    'VIAGEM ATUAL',
                    style: t.eyebrow,
                  ),
                  const SizedBox(height: 4),
                  Text(
                    viagem.origem.isNotEmpty ? viagem.origem : 'Viagem atual',
                    style: t.pageTitle,
                  ),
                  const SizedBox(height: 4),
                  Wrap(
                    spacing: 10,
                    runSpacing: 2,
                    crossAxisAlignment: WrapCrossAlignment.center,
                    children: [
                      if (produtoLabel.isNotEmpty)
                        Text(
                          produtoLabel,
                          style: t.bodyMuted.copyWith(
                            color: c.ink,
                            fontWeight: FontWeight.w600,
                          ),
                        ),
                      Text(
                        viagem.data,
                        style: CargaTextStyles.tabular(
                          t.bodyMuted,
                        ),
                      ),
                    ],
                  ),
                ],
              ),
            ),
            const SizedBox(width: 12),
            Padding(
              padding: const EdgeInsets.only(top: 4),
              child: CargaStamp(
                label: viagem.status == viagemAberta ? 'ABERTA' : 'ENCERRADA',
                tone: viagem.status == viagemAberta
                    ? CargaStampTone.green
                    : CargaStampTone.gray,
              ),
            ),
          ],
        ),
        const SizedBox(height: 20),
        Text(
          'ESTOQUE RESTANTE',
          style: t.eyebrow,
        ),
        const SizedBox(height: 4),
        FittedBox(
          fit: BoxFit.scaleDown,
          alignment: Alignment.centerLeft,
          child: Text(
            '$estoque$unidadeLabel',
            style: TextStyle(
              fontFamily: CargaTextStyles.fontNumber,
              fontSize: 52,
              fontWeight: FontWeight.w800,
              color: c.ink,
              letterSpacing: -0.8,
              height: 1.0,
              fontFeatures: CargaTextStyles.tabularFeatures,
            ),
          ),
        ),
        if (progressoVendido != null) ...[
          const SizedBox(height: 10),
          ClipRRect(
            borderRadius: BorderRadius.circular(2),
            child: LinearProgressIndicator(
              key: const Key('painel_progresso_vendido_bar'),
              value: progressoVendido,
              minHeight: 6,
              backgroundColor: c.borderSoft,
              valueColor: AlwaysStoppedAnimation<Color>(
                c.accent,
              ),
            ),
          ),
        ],
        const SizedBox(height: 8),
        Row(
          crossAxisAlignment: CrossAxisAlignment.center,
          children: [
            if (vendidoBps != null) ...[
              Text(
                '${formatarBpsPercentual(vendidoBps)} vendido',
                key: const Key('painel_progresso_vendido_label'),
                style: CargaTextStyles.tabular(t.label).copyWith(
                  color: c.inkMuted,
                ),
              ),
              const SizedBox(width: 10),
            ],
            Expanded(
              child: Text(
                quebraEstoque,
                textAlign: vendidoBps != null ? TextAlign.right : TextAlign.left,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: CargaTextStyles.tabular(t.bodyMuted)
                    .copyWith(fontSize: 12),
              ),
            ),
          ],
        ),
        const SizedBox(height: 16),
        const ReceiptRule(),
        const SizedBox(height: 16),
        IntrinsicHeight(
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Expanded(
                child: Padding(
                  padding: const EdgeInsets.only(right: 14, top: 2, bottom: 2),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      Text(
                        'VENDAS',
                        style: t.eyebrow,
                      ),
                      const SizedBox(height: 4),
                      FittedBox(
                        fit: BoxFit.scaleDown,
                        alignment: Alignment.centerLeft,
                        child: Text(
                          formatarBrlCentavos(totalVendas),
                          style: TextStyle(
                            fontFamily: CargaTextStyles.fontNumber,
                            fontSize: 26,
                            fontWeight: FontWeight.w800,
                            color: totalVendas > 0
                                ? c.positive
                                : c.ink,
                            letterSpacing: -0.3,
                            height: 1.08,
                            fontFeatures: CargaTextStyles.tabularFeatures,
                          ),
                        ),
                      ),
                      const SizedBox(height: 4),
                      Text(
                        'Recebido ${formatarBrlCentavos(totalRecebido)}',
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        style: CargaTextStyles.tabular(
                          t.bodyMuted,
                        ).copyWith(fontSize: 12),
                      ),
                    ],
                  ),
                ),
              ),
              Container(width: 1, color: c.border),
              Expanded(
                child: Material(
                  color: Colors.transparent,
                  child: InkWell(
                    key: const Key('painel_fiado_metric_card'),
                    onTap: onGoToFiado,
                    borderRadius: BorderRadius.circular(CargaRadii.sm),
                    child: Padding(
                      padding:
                          const EdgeInsets.only(left: 14, top: 2, bottom: 2),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        mainAxisAlignment: MainAxisAlignment.spaceBetween,
                        children: [
                          Text(
                            'FIADO',
                            style: t.eyebrow,
                          ),
                          const SizedBox(height: 4),
                          FittedBox(
                            fit: BoxFit.scaleDown,
                            alignment: Alignment.centerLeft,
                            child: Text(
                              formatarBrlCentavos(fiadoViagem),
                              style: TextStyle(
                                fontFamily: CargaTextStyles.fontNumber,
                                fontSize: 26,
                                fontWeight: FontWeight.w800,
                                color: fiadoViagem > 0 || fiadoGeral > 0
                                    ? c.warning
                                    : c.ink,
                                letterSpacing: -0.3,
                                height: 1.08,
                                fontFeatures: CargaTextStyles.tabularFeatures,
                              ),
                            ),
                          ),
                          const SizedBox(height: 4),
                          Text(
                            fiadoSubtitle,
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                            style: CargaTextStyles.tabular(
                              t.bodyMuted,
                            ).copyWith(fontSize: 12),
                          ),
                        ],
                      ),
                    ),
                  ),
                ),
              ),
            ],
          ),
        ),
        if (exibirInvestidoSemVendas) ...[
          const SizedBox(height: 12),
          Container(
            width: double.infinity,
            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
            decoration: BoxDecoration(
              color: c.neutralBg,
              borderRadius: BorderRadius.circular(CargaRadii.sm),
              border: Border.all(color: c.borderSoft, width: 1),
            ),
            child: Row(
              children: [
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        'INVESTIDO',
                        style: t.eyebrow.copyWith(
                          color: c.neutral,
                        ),
                      ),
                      const SizedBox(height: 2),
                      Text(
                        'Viagem aberta, sem vendas',
                        style: t.bodyMuted.copyWith(fontSize: 12),
                      ),
                    ],
                  ),
                ),
                const SizedBox(width: 10),
                Text(
                  formatarBrlCentavos(custosTotais),
                  style: TextStyle(
                    fontFamily: CargaTextStyles.fontNumber,
                    fontSize: 22,
                    fontWeight: FontWeight.w800,
                    color: c.neutral,
                    letterSpacing: -0.2,
                    height: 1.05,
                    fontFeatures: CargaTextStyles.tabularFeatures,
                  ),
                ),
              ],
            ),
          ),
        ],
        if (onOpenDetalhes != null) ...[
          const SizedBox(height: 16),
          Material(
            color: c.paper,
            shape: RoundedRectangleBorder(
              borderRadius: BorderRadius.circular(CargaRadii.sm),
              side: BorderSide(color: c.borderSoft, width: 1),
            ),
            clipBehavior: Clip.antiAlias,
            child: InkWell(
              key: const Key('painel_mais_detalhes_button'),
              onTap: onOpenDetalhes,
              child: ConstrainedBox(
                constraints: const BoxConstraints(minHeight: 48),
                child: Padding(
                  padding:
                      const EdgeInsets.symmetric(horizontal: 14, vertical: 11),
                  child: Row(
                    children: [
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          mainAxisAlignment: MainAxisAlignment.center,
                          children: [
                            Text(
                              'Mais detalhes',
                              style: t.cardTitle,
                            ),
                            const SizedBox(height: 2),
                            Text(
                              'Lucro, custos e indicadores da viagem',
                              style: t.label,
                            ),
                          ],
                        ),
                      ),
                      const SizedBox(width: 8),
                      Icon(
                        Icons.chevron_right,
                        size: 22,
                        color: c.ink,
                      ),
                    ],
                  ),
                ),
              ),
            ),
          ),
        ],
      ],
    );
  }
}

class _MaisDetalhesViagemSheet extends StatelessWidget {
  final Viagem viagem;
  final MetricasViagem metricas;
  final int fiadoTotalEmAbertoCentavos;
  final VoidCallback onGoToFiado;

  const _MaisDetalhesViagemSheet({
    required this.viagem,
    required this.metricas,
    required this.fiadoTotalEmAbertoCentavos,
    required this.onGoToFiado,
  });

  @override
  Widget build(BuildContext context) {
    final c = CargaColors.of(context);
    final t = CargaTextStyles.of(context);
    final resumo = metricas.resumo;
    final custosTotais =
        resumo.totalComprasCentavos + resumo.totalGastosCentavos;
    final resultadoUi = descreverResultadoViagem(
      statusViagem: viagem.status,
      resumo: resumo,
      palette: c,
    );
    final rotuloResultado = resumo.lucroCentavos >= 0
        ? 'Lucro / Saldo líquido'
        : resultadoUi.rotulo;
    final unidadeLimpa = normalizarUnidade(viagem.unidade);
    final unidadeLabel = unidadeLimpa != null ? ' $unidadeLimpa' : ' un.';
    final bottomInset = MediaQuery.of(context).viewInsets.bottom;
    final maxSheetHeight = MediaQuery.sizeOf(context).height * 0.86;

    return SafeArea(
      child: ConstrainedBox(
        constraints: BoxConstraints(maxHeight: maxSheetHeight),
        child: Padding(
          padding: EdgeInsets.only(bottom: bottomInset),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Padding(
                padding: const EdgeInsets.fromLTRB(20, 16, 12, 12),
                child: Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            'RESUMO DA VIAGEM',
                            style: t.eyebrow,
                          ),
                          const SizedBox(height: 2),
                          Text(
                            'Mais detalhes',
                            style: t.pageTitle,
                          ),
                          const SizedBox(height: 4),
                          Wrap(
                            spacing: 10,
                            runSpacing: 4,
                            crossAxisAlignment: WrapCrossAlignment.center,
                            children: [
                              Text(
                                viagem.origem.isNotEmpty
                                    ? viagem.origem
                                    : 'Viagem atual',
                                style: t.bodyMuted,
                              ),
                              CargaStamp(
                                label: viagem.status == viagemAberta
                                    ? 'ABERTA'
                                    : 'ENCERRADA',
                                tone: viagem.status == viagemAberta
                                    ? CargaStampTone.green
                                    : CargaStampTone.gray,
                              ),
                            ],
                          ),
                        ],
                      ),
                    ),
                    IconButton(
                      onPressed: () => Navigator.of(context).pop(),
                      icon: CargaIcon(
                        name: CargaIconName.close,
                        size: 20,
                        color: c.ink,
                      ),
                      tooltip: 'Fechar',
                    ),
                  ],
                ),
              ),
              const Padding(
                padding: EdgeInsets.symmetric(horizontal: 20),
                child: ReceiptRule(),
              ),
              Flexible(
                child: SingleChildScrollView(
                  padding: const EdgeInsets.fromLTRB(20, 16, 20, 16),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      CargaCard(
                        backgroundColor: resultadoUi.corFundo,
                        borderColor: resultadoUi.corBorda,
                        padding: const EdgeInsets.all(16),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              rotuloResultado,
                              style: t.label,
                            ),
                            const SizedBox(height: 6),
                            Text(
                              resultadoUi.valorFormatado,
                              style: t.metricHero.copyWith(
                                color: resultadoUi.corTexto,
                              ),
                            ),
                            if (resultadoUi.subtitulo != null) ...[
                              const SizedBox(height: 4),
                              Text(
                                resultadoUi.subtitulo!,
                                style: CargaTextStyles.tabular(
                                  t.bodyMuted,
                                ),
                              ),
                            ],
                            if (metricas.custoMedioUnitCentavos > 0) ...[
                              const SizedBox(height: 4),
                              Text(
                                'Custo médio ${formatarBrlCentavos(metricas.custoMedioUnitCentavos)}${unidadeLimpa != null ? '/$unidadeLimpa' : '/un.'}',
                                style: CargaTextStyles.tabular(
                                  t.bodyMuted,
                                ),
                              ),
                            ],
                          ],
                        ),
                      ),
                      const SizedBox(height: 16),
                      const CargaSectionLabel(label: 'Receita e custos'),
                      const SizedBox(height: 6),
                      CargaCard(
                        backgroundColor: c.paper,
                        child: Column(
                          children: [
                            KeyValueRow(
                              label: 'Total em vendas',
                              value: formatarBrlCentavos(
                                resumo.totalVendasCentavos,
                              ),
                              valueColor: c.positive,
                            ),
                            KeyValueRow(
                              label: 'Total em compras',
                              value: formatarBrlCentavos(
                                resumo.totalComprasCentavos,
                              ),
                            ),
                            KeyValueRow(
                              label: 'Gastos operacionais',
                              value: formatarBrlCentavos(
                                resumo.totalGastosCentavos,
                              ),
                            ),
                            const Padding(
                              padding: EdgeInsets.symmetric(vertical: 6),
                              child: ReceiptRule(),
                            ),
                            KeyValueRow(
                              label: 'Custos totais',
                              value: formatarBrlCentavos(custosTotais),
                              valueWeight: FontWeight.w800,
                            ),
                            if (metricas.custoMedioUnitCentavos > 0)
                              KeyValueRow(
                                label: 'Custo médio unitário',
                                value: formatarBrlCentavos(
                                  metricas.custoMedioUnitCentavos,
                                ),
                              ),
                            if (metricas.precoEmpateRestanteCentavos != null)
                              KeyValueRow(
                                label: 'Preço mínimo do restante',
                                value: formatarBrlCentavos(
                                  metricas.precoEmpateRestanteCentavos!,
                                ),
                              ),
                          ],
                        ),
                      ),
                      const SizedBox(height: 16),
                      const CargaSectionLabel(
                        label: 'Movimentação e recebimentos',
                      ),
                      const SizedBox(height: 6),
                      CargaCard(
                        backgroundColor: c.paper,
                        child: Column(
                          children: [
                            KeyValueRow(
                              label: 'Quantidade comprada',
                              value: '${metricas.qtdComprada}$unidadeLabel',
                            ),
                            KeyValueRow(
                              label: 'Quantidade vendida',
                              value: '${metricas.qtdVendida}$unidadeLabel',
                            ),
                            KeyValueRow(
                              label: 'Perdas registradas',
                              value: '${metricas.qtdPerdida}$unidadeLabel',
                            ),
                            KeyValueRow(
                              label: 'Estoque restante',
                              value: '${resumo.estoque}$unidadeLabel',
                              valueWeight: FontWeight.w800,
                            ),
                            const Padding(
                              padding: EdgeInsets.symmetric(vertical: 6),
                              child: ReceiptRule(),
                            ),
                            KeyValueRow(
                              label: 'Recebido nas vendas',
                              value: formatarBrlCentavos(
                                metricas.totalRecebidoVendasCentavos,
                              ),
                              valueColor: c.positive,
                            ),
                            KeyValueRow(
                              label: 'Fiado da viagem',
                              value: formatarBrlCentavos(
                                metricas.totalFiadoVendasCentavos,
                              ),
                              valueColor: metricas.totalFiadoVendasCentavos > 0
                                  ? c.warning
                                  : c.ink,
                            ),
                            KeyValueRow(
                              label: 'Fiado total em aberto',
                              value: formatarBrlCentavos(
                                fiadoTotalEmAbertoCentavos,
                              ),
                              valueColor: fiadoTotalEmAbertoCentavos > 0
                                  ? c.warning
                                  : c.ink,
                            ),
                          ],
                        ),
                      ),
                    ],
                  ),
                ),
              ),
              const Padding(
                padding: EdgeInsets.symmetric(horizontal: 20),
                child: ReceiptRule(),
              ),
              Padding(
                padding: const EdgeInsets.fromLTRB(20, 12, 20, 16),
                child: Row(
                  children: [
                    Expanded(
                      child: OutlinedButton(
                        onPressed: onGoToFiado,
                        child: const Text('Ver fiado'),
                      ),
                    ),
                    const SizedBox(width: 10),
                    Expanded(
                      child: FilledButton(
                        onPressed: () => Navigator.of(context).pop(),
                        child: const Text('Fechar'),
                      ),
                    ),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _LancamentosSection extends StatelessWidget {
  final List<LancamentoViagemItem> lancamentos;
  final String? unidade;

  const _LancamentosSection({
    required this.lancamentos,
    this.unidade,
  });

  @override
  Widget build(BuildContext context) {
    final confirmados =
        lancamentos.where((item) => item.status == confirmado).toList()
          ..sort((a, b) => a.createdAt.compareTo(b.createdAt));

    final compras = confirmados
        .where((item) => item.tipo == TipoLancamentoViagem.compra)
        .toList();
    final vendas = confirmados
        .where((item) => item.tipo == TipoLancamentoViagem.venda)
        .toList();
    final outros = confirmados
        .where(
          (item) =>
              item.tipo != TipoLancamentoViagem.compra &&
              item.tipo != TipoLancamentoViagem.venda,
        )
        .toList();

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        _LancamentoGrupo(
          titulo: 'Compras',
          itens: compras,
          emptyWidget: const EmptyStatePanel(
            cargaIcon: CargaIconName.packagePlus,
            title: 'Nenhuma compra registrada',
            description: 'Nenhuma compra registrada nesta viagem.',
          ),
          unidade: unidade,
        ),
        const SizedBox(height: 18),
        _LancamentoGrupo(
          titulo: 'Vendas',
          itens: vendas,
          emptyWidget: const EmptyStatePanel(
            cargaIcon: CargaIconName.whatsapp,
            centered: true,
            title: 'Nenhuma venda ainda',
            description:
                'Mande “vendi 20 abacaxi a 3,50 pro mireu” no WhatsApp.',
          ),
          unidade: unidade,
        ),
        if (outros.isNotEmpty) ...[
          const SizedBox(height: 18),
          _LancamentoGrupo(
            titulo: 'Gastos e outros',
            itens: outros,
            unidade: unidade,
          ),
        ],
      ],
    );
  }
}

class _LancamentoGrupo extends StatelessWidget {
  final String titulo;
  final List<LancamentoViagemItem> itens;
  final Widget? emptyWidget;
  final String? unidade;

  const _LancamentoGrupo({
    required this.titulo,
    required this.itens,
    this.emptyWidget,
    this.unidade,
  });

  @override
  Widget build(BuildContext context) {
    final t = CargaTextStyles.of(context);

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        CargaSectionLabel(
          label: titulo,
          action: Text(
            '${itens.length}',
            style: CargaTextStyles.tabular(t.label),
          ),
        ),
        const SizedBox(height: 6),
        if (itens.isEmpty && emptyWidget != null)
          emptyWidget!
        else
          Column(
            children: [
              for (var i = 0; i < itens.length; i++) ...[
                if (i > 0) const SizedBox(height: 7),
                _LancamentoTile(
                  item: itens[i],
                  unidade: unidade,
                ),
              ],
            ],
          ),
      ],
    );
  }
}

class _LancamentoTile extends StatelessWidget {
  final LancamentoViagemItem item;
  final String? unidade;

  const _LancamentoTile({
    required this.item,
    this.unidade,
  });

  @override
  Widget build(BuildContext context) {
    final c = CargaColors.of(context);
    final parceiro = (item.parceiroNome ?? '').trim();
    final isCompraOuVenda = item.tipo == TipoLancamentoViagem.compra ||
        item.tipo == TipoLancamentoViagem.venda;
    final valor = item.valorEfetivoCentavos;
    final isVendaFiado = item.tipo == TipoLancamentoViagem.venda &&
        (item.valorPagoCentavos ?? 0) < valor &&
        valor > 0;

    final (ledgerType, titulo, corValor) = switch (item.tipo) {
      TipoLancamentoViagem.compra => (
          CargaLedgerType.compra,
          parceiro.isNotEmpty ? parceiro : 'Compra',
          c.ink,
        ),
      TipoLancamentoViagem.venda => (
          isVendaFiado ? CargaLedgerType.fiado : CargaLedgerType.venda,
          parceiro.isNotEmpty ? parceiro : 'Venda',
          c.positive,
        ),
      TipoLancamentoViagem.gasto => (
          CargaLedgerType.gasto,
          'Gasto',
          c.ink,
        ),
      TipoLancamentoViagem.perda => (
          CargaLedgerType.perda,
          'Perda',
          c.danger,
        ),
      TipoLancamentoViagem.pagamento => (
          CargaLedgerType.venda,
          'Pagamento',
          c.positive,
        ),
    };

    final detalhes = <String>[];
    if (!isCompraOuVenda && parceiro.isNotEmpty) {
      detalhes.add(parceiro);
    }
    if (item.categoria != null && item.categoria!.trim().isNotEmpty) {
      detalhes.add(item.categoria!.trim());
    }
    if (item.motivo != null && item.motivo!.trim().isNotEmpty) {
      detalhes.add(item.motivo!.trim());
    }
    final unidadeLimpa = normalizarUnidade(unidade);
    final un = unidadeLimpa != null ? ' $unidadeLimpa' : ' un.';
    if (item.quantidade != null) {
      if (item.precoUnitCentavos != null) {
        detalhes.add(
          '${item.quantidade}$un × ${formatarBrlCentavos(item.precoUnitCentavos!)}',
        );
      } else {
        detalhes.add('${item.quantidade}$un');
      }
    }

    final valorText = item.tipo == TipoLancamentoViagem.perda && valor == 0
        ? '${item.quantidade ?? 0}$un'
        : formatarBrlCentavos(valor);

    return CargaLedgerTile(
      type: ledgerType,
      title: titulo,
      meta: detalhes.isNotEmpty ? detalhes.join(' — ') : null,
      value: valorText,
      valueColor: corValor,
    );
  }
}
