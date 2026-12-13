/// Aba 4: Caderneta consolidada de fiado em aberto por cliente.
library;

import 'package:carga_app/data/api_models.dart';
import 'package:carga_app/domain/domain.dart';
import 'package:carga_app/state/carga_store.dart';
import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';
import 'package:url_launcher/url_launcher.dart';

import 'carga_icons.dart';
import 'theme.dart';
import 'widgets.dart';

/// Monta o texto padrão de cobrança amigável para envio manual pelo próprio usuário.
String montarMensagemCobrancaFiado(ClienteFiadoItem cliente) {
  return 'Olá ${cliente.nome}, tudo bem? Passando para lembrar do saldo em aberto de ${formatarBrlCentavos(cliente.saldoDevedorCentavos)}.';
}

/// Constrói a URI local `https://wa.me/...` com a mensagem de cobrança preenchida.
///
/// Extrai apenas os dígitos do telefone do cliente; telefones brasileiros com 10
/// ou 11 dígitos sem DDI recebem o prefixo `55`. Sem telefone válido, abre a rota
/// raiz `https://wa.me/?text=...` para o usuário escolher o contato no aparelho.
Uri construirUriWhatsAppCobranca(ClienteFiadoItem cliente) {
  final mensagem = montarMensagemCobrancaFiado(cliente);
  var digitos = (cliente.telefone ?? '').replaceAll(RegExp(r'\D'), '');
  if (digitos.length == 10 || digitos.length == 11) {
    digitos = '55$digitos';
  }
  if (digitos.length >= 10) {
    return Uri.https('wa.me', '/$digitos', {'text': mensagem});
  }
  return Uri.https('wa.me', '/', {'text': mensagem});
}

/// Tela de acompanhamento de saldos em fiado por cliente no estilo caderneta.
class FiadoScreen extends StatelessWidget {
  final CargaStore store;
  final Future<bool> Function(Uri uri)? onLaunchWhatsApp;

  const FiadoScreen({
    super.key,
    required this.store,
    this.onLaunchWhatsApp,
  });

  static Future<bool> _abrirWhatsAppPadrao(Uri uri) async {
    try {
      return await launchUrl(uri, mode: LaunchMode.externalApplication);
    } catch (_) {
      return false;
    }
  }

  Future<void> _abrirRegistrarPagamento(
    BuildContext context,
    ClienteFiadoItem cliente,
  ) async {
    final messenger = ScaffoldMessenger.maybeOf(context);
    final salvou = await showModalBottomSheet<bool>(
      context: context,
      isScrollControlled: true,
      builder: (_) => _RegistrarPagamentoSheet(
        store: store,
        cliente: cliente,
      ),
    );
    if (salvou == true && messenger != null && messenger.mounted) {
      messenger.hideCurrentSnackBar();
      messenger.showSnackBar(
        const SnackBar(
          content: Text('Pagamento registrado com sucesso.'),
        ),
      );
    }
  }

  Future<void> _cobrarNoWhatsApp(
    BuildContext context,
    ClienteFiadoItem cliente,
  ) async {
    final messenger = ScaffoldMessenger.maybeOf(context);
    final mensagem = montarMensagemCobrancaFiado(cliente);
    final uri = construirUriWhatsAppCobranca(cliente);
    await Clipboard.setData(ClipboardData(text: mensagem));

    final launcher = onLaunchWhatsApp ?? _abrirWhatsAppPadrao;
    var abriu = false;
    try {
      abriu = await launcher(uri);
    } catch (_) {
      abriu = false;
    }

    if (messenger == null || !messenger.mounted) return;
    messenger.hideCurrentSnackBar();
    messenger.showSnackBar(
      SnackBar(
        content: Text(
          abriu
              ? 'Cobrança pronta no WhatsApp (mensagem copiada).'
              : 'Mensagem de cobrança copiada para enviar no WhatsApp.',
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: store,
      builder: (context, _) {
        final c = CargaColors.of(context);
        final t = CargaTextStyles.of(context);
        final fiado = store.fiado;
        final clientesOrdenados = [
          ...(fiado?.clientes ?? const <ClienteFiadoItem>[])
        ]..sort((a, b) {
            final cmpSaldo =
                b.saldoDevedorCentavos.compareTo(a.saldoDevedorCentavos);
            if (cmpSaldo != 0) return cmpSaldo;
            return a.nome.toLowerCase().compareTo(b.nome.toLowerCase());
          });

        final totalAberto = fiado?.totalEmAbertoCentavos ?? 0;
        final qtdDevedores =
            clientesOrdenados.where((item) => item.saldoDevedorCentavos > 0).length;

        return RefreshIndicator(
          color: c.primary,
          backgroundColor: c.paper,
          onRefresh: () async {
            await store.atualizarFiado();
          },
          child: ListView(
            physics: const AlwaysScrollableScrollPhysics(),
            padding: const EdgeInsets.fromLTRB(16, 16, 16, 28),
            children: [
              Text(
                'CADERNETA',
                style: t.eyebrow,
              ),
              const SizedBox(height: 2),
              Text(
                'Fiado',
                style: t.pageTitle,
              ),
              const SizedBox(height: 18),
              Text(
                'Total de fiado em aberto',
                style: t.label,
              ),
              const SizedBox(height: 4),
              Text(
                formatarBrlCentavos(totalAberto),
                style: t.metricHero.copyWith(
                  fontSize: 44,
                  fontWeight: FontWeight.w800,
                  letterSpacing: -0.6,
                  height: 1.0,
                  color: totalAberto > 0 ? c.warning : c.positive,
                ),
              ),
              const SizedBox(height: 6),
              Text(
                qtdDevedores == 1
                    ? '1 cliente com saldo a receber'
                    : '$qtdDevedores clientes com saldo a receber',
                style: CargaTextStyles.tabular(t.bodyMuted),
              ),
              const SizedBox(height: 16),
              const ReceiptRule(),
              const SizedBox(height: 12),
              const CargaSectionLabel(label: 'Quem está devendo'),
              const SizedBox(height: 6),
              if (clientesOrdenados.isEmpty)
                EmptyStatePanel(
                  cargaIcon: CargaIconName.note,
                  centered: true,
                  title: 'Nenhum registro de fiado',
                  description:
                      'Quando houver vendas a prazo ou recebimentos por cliente, os saldos consolidados aparecerão aqui.',
                  actionLabel: store.isApiConfigured ? 'Atualizar fiado' : null,
                  onAction: store.isApiConfigured
                      ? () => store.atualizarFiado()
                      : null,
                )
              else
                ListView.separated(
                  shrinkWrap: true,
                  physics: const NeverScrollableScrollPhysics(),
                  itemCount: clientesOrdenados.length,
                  separatorBuilder: (_, _) => const SizedBox(height: 10),
                  itemBuilder: (context, index) {
                    final cliente = clientesOrdenados[index];
                    return _ClienteFiadoCard(
                      cliente: cliente,
                      onRegistrarPagamento: () =>
                          _abrirRegistrarPagamento(context, cliente),
                      onCobrarWhatsApp: () =>
                          _cobrarNoWhatsApp(context, cliente),
                    );
                  },
                ),
            ],
          ),
        );
      },
    );
  }
}

class _ClienteFiadoCard extends StatelessWidget {
  final ClienteFiadoItem cliente;
  final VoidCallback onRegistrarPagamento;
  final VoidCallback onCobrarWhatsApp;

  const _ClienteFiadoCard({
    required this.cliente,
    required this.onRegistrarPagamento,
    required this.onCobrarWhatsApp,
  });

  static String _iniciais(String nome) {
    final partes = nome
        .trim()
        .split(RegExp(r'\s+'))
        .where((p) => p.isNotEmpty)
        .toList();
    if (partes.isEmpty) return '--';
    if (partes.length == 1) {
      final runes = partes.first.runes.take(2).toList();
      return String.fromCharCodes(runes).toUpperCase();
    }
    final primeira = String.fromCharCode(partes.first.runes.first);
    final segunda = String.fromCharCode(partes[1].runes.first);
    return '$primeira$segunda'.toUpperCase();
  }

  @override
  Widget build(BuildContext context) {
    final c = CargaColors.of(context);
    final t = CargaTextStyles.of(context);
    final temDivida = cliente.saldoDevedorCentavos > 0;
    final temCredito = !temDivida && cliente.creditoCentavos > 0;

    final CargaStamp stamp;
    if (temDivida) {
      stamp = CargaStamp.amber('FIADO');
    } else if (temCredito) {
      stamp = CargaStamp.green('COM CRÉDITO');
    } else {
      stamp = CargaStamp.gray('QUITADO');
    }

    final saldoLabel = temDivida
        ? 'DEVE'
        : temCredito
            ? 'CRÉDITO'
            : 'SALDO';
    final saldoValor = temDivida
        ? cliente.saldoDevedorCentavos
        : temCredito
            ? cliente.creditoCentavos
            : 0;
    final saldoCor = temDivida
        ? c.warning
        : temCredito
            ? c.positive
            : c.inkMuted;

    final telefone = cliente.telefone?.trim() ?? '';

    return CargaCard(
      backgroundColor: c.paper,
      borderColor: c.borderSoft,
      padding: const EdgeInsets.all(14),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            crossAxisAlignment: CrossAxisAlignment.center,
            children: [
              Container(
                width: 38,
                height: 38,
                decoration: BoxDecoration(
                  color: c.ground,
                  shape: BoxShape.circle,
                  border: Border.all(
                    color: c.hairlineInk,
                    width: 1.2,
                  ),
                ),
                alignment: Alignment.center,
                child: Text(
                  _iniciais(cliente.nome),
                  style: TextStyle(
                    fontFamily: CargaTextStyles.fontNumber,
                    fontSize: 16,
                    fontWeight: FontWeight.w800,
                    color: c.ink,
                    height: 1.0,
                    letterSpacing: 0.4,
                  ),
                ),
              ),
              const SizedBox(width: 10),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      cliente.nome,
                      style: t.cardTitle,
                    ),
                    if (telefone.isNotEmpty) ...[
                      const SizedBox(height: 2),
                      Text(
                        telefone,
                        style: CargaTextStyles.tabular(
                          t.bodyMuted,
                        ),
                      ),
                    ],
                  ],
                ),
              ),
              const SizedBox(width: 10),
              stamp,
            ],
          ),
          const SizedBox(height: 10),
          KeyValueRow(
            label: 'Total vendido',
            value: formatarBrlCentavos(cliente.totalVendidoCentavos),
          ),
          KeyValueRow(
            label: 'Total pago',
            value: formatarBrlCentavos(cliente.totalPagoCentavos),
            valueColor: c.positive,
          ),
          const SizedBox(height: 6),
          const ReceiptRule(),
          const SizedBox(height: 10),
          Row(
            crossAxisAlignment: CrossAxisAlignment.center,
            children: [
              Text(
                saldoLabel,
                style: t.eyebrow,
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Text(
                  formatarBrlCentavos(saldoValor),
                  textAlign: TextAlign.right,
                  style: t.metricMedium.copyWith(
                    fontSize: 28,
                    fontWeight: FontWeight.w800,
                    color: saldoCor,
                    height: 1.05,
                  ),
                ),
              ),
            ],
          ),
          if (temDivida) ...[
            const SizedBox(height: 12),
            SizedBox(
              width: double.infinity,
              child: FilledButton(
                key: Key('fiado_registrar_pagamento_${cliente.parceiroId}'),
                onPressed: onRegistrarPagamento,
                child: FittedBox(
                  fit: BoxFit.scaleDown,
                  child: Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      CargaIcon(
                        name: CargaIconName.check,
                        size: 18,
                        color: c.onAccent,
                      ),
                      const SizedBox(width: 8),
                      const Text('Registrar pagamento'),
                    ],
                  ),
                ),
              ),
            ),
            const SizedBox(height: 8),
            SizedBox(
              width: double.infinity,
              child: OutlinedButton(
                key: Key('fiado_cobrar_whatsapp_${cliente.parceiroId}'),
                onPressed: onCobrarWhatsApp,
                child: FittedBox(
                  fit: BoxFit.scaleDown,
                  child: Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      CargaIcon(
                        name: CargaIconName.whatsapp,
                        size: 18,
                        color: c.ink,
                      ),
                      const SizedBox(width: 8),
                      const Text('Cobrar no WhatsApp'),
                    ],
                  ),
                ),
              ),
            ),
          ],
        ],
      ),
    );
  }
}

class _RegistrarPagamentoSheet extends StatefulWidget {
  final CargaStore store;
  final ClienteFiadoItem cliente;

  const _RegistrarPagamentoSheet({
    required this.store,
    required this.cliente,
  });

  @override
  State<_RegistrarPagamentoSheet> createState() =>
      _RegistrarPagamentoSheetState();
}

class _RegistrarPagamentoSheetState extends State<_RegistrarPagamentoSheet> {
  late final TextEditingController _valorController;
  String _origem = origemManual;
  bool _enviando = false;
  String? _erroModal;

  @override
  void initState() {
    super.initState();
    _valorController = TextEditingController(
      text: formatarBrlCentavos(
        widget.cliente.saldoDevedorCentavos,
        incluirSimbolo: false,
      ),
    );
  }

  @override
  void dispose() {
    _valorController.dispose();
    super.dispose();
  }

  void _preencherQuitarTudo() {
    final texto = formatarBrlCentavos(
      widget.cliente.saldoDevedorCentavos,
      incluirSimbolo: false,
    );
    setState(() {
      _valorController.value = TextEditingValue(
        text: texto,
        selection: TextSelection.collapsed(offset: texto.length),
      );
      _erroModal = null;
    });
  }

  Future<void> _confirmarPagamento() async {
    final valorCentavos = parseBrlParaCentavos(_valorController.text);
    if (valorCentavos == null || valorCentavos <= 0) {
      setState(() {
        _erroModal = 'Informe um valor válido maior que zero.';
      });
      return;
    }

    setState(() {
      _enviando = true;
      _erroModal = null;
    });

    final resp = await widget.store.registrarPagamento(
      parceiroId: widget.cliente.parceiroId,
      valorCentavos: valorCentavos,
      origem: _origem,
    );

    if (!mounted) return;
    if (resp == null) {
      setState(() {
        _enviando = false;
        _erroModal =
            widget.store.erroSync ?? 'Não foi possível registrar o pagamento.';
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
                        'RECEBIMENTO',
                        style: t.eyebrow,
                      ),
                      const SizedBox(height: 2),
                      Text(
                        'Registrar pagamento',
                        style: t.pageTitle,
                      ),
                    ],
                  ),
                ),
                IconButton(
                  onPressed:
                      _enviando ? null : () => Navigator.of(context).pop(false),
                  icon: CargaIcon(
                    name: CargaIconName.close,
                    size: 20,
                    color: c.ink,
                  ),
                  tooltip: 'Fechar',
                ),
              ],
            ),
            const SizedBox(height: 10),
            CargaCard(
              backgroundColor: c.paper,
              borderColor: c.borderSoft,
              padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.center,
                children: [
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          widget.cliente.nome,
                          style: t.cardTitle,
                        ),
                        const SizedBox(height: 2),
                        Text(
                          'Saldo devedor atual',
                          style: t.label,
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(width: 12),
                  Text(
                    formatarBrlCentavos(widget.cliente.saldoDevedorCentavos),
                    style: t.metricMedium.copyWith(
                      color: c.warning,
                    ),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 14),
            const ReceiptRule(),
            const SizedBox(height: 16),
            TextField(
              key: const Key('pagamento_valor_field'),
              controller: _valorController,
              enabled: !_enviando,
              keyboardType:
                  const TextInputType.numberWithOptions(decimal: true),
              style: CargaTextStyles.tabular(t.body),
              decoration: const InputDecoration(
                labelText: 'Valor recebido',
                prefixText: 'R\$ ',
                hintText: '0,00',
              ),
              onChanged: (_) {
                if (_erroModal != null) {
                  setState(() {
                    _erroModal = null;
                  });
                }
              },
            ),
            const SizedBox(height: 10),
            Align(
              alignment: Alignment.centerLeft,
              child: Material(
                color: c.paper,
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(CargaRadii.sm),
                  side: BorderSide(color: c.inputBorder, width: 1),
                ),
                clipBehavior: Clip.antiAlias,
                child: InkWell(
                  key: const Key('pagamento_quitar_tudo_chip'),
                  onTap: _enviando ? null : _preencherQuitarTudo,
                  child: ConstrainedBox(
                    constraints: const BoxConstraints(minHeight: 40),
                    child: Padding(
                      padding: const EdgeInsets.symmetric(
                        horizontal: 12,
                        vertical: 8,
                      ),
                      child: Row(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          CargaIcon(
                            name: CargaIconName.check,
                            size: 16,
                            color: c.ink,
                          ),
                          const SizedBox(width: 6),
                          Text(
                            'Quitar tudo',
                            style: t.label.copyWith(
                              color: c.ink,
                              fontWeight: FontWeight.w700,
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
                ),
              ),
            ),
            const SizedBox(height: 16),
            Text(
              'ORIGEM DO PAGAMENTO',
              style: t.eyebrow,
            ),
            const SizedBox(height: 8),
            Row(
              children: [
                Expanded(
                  child: _OrigemPagamentoChip(
                    key: const Key('pagamento_origem_manual'),
                    label: 'Manual',
                    selecionado: _origem == origemManual,
                    enabled: !_enviando,
                    onTap: () {
                      setState(() {
                        _origem = origemManual;
                      });
                    },
                  ),
                ),
                const SizedBox(width: 10),
                Expanded(
                  child: _OrigemPagamentoChip(
                    key: const Key('pagamento_origem_pix'),
                    label: 'Pix',
                    selecionado: _origem == origemPix,
                    enabled: !_enviando,
                    onTap: () {
                      setState(() {
                        _origem = origemPix;
                      });
                    },
                  ),
                ),
              ],
            ),
            if (_erroModal != null) ...[
              const SizedBox(height: 14),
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
                  style: t.body.copyWith(color: c.danger),
                ),
              ),
            ],
            const SizedBox(height: 18),
            SizedBox(
              width: double.infinity,
              child: FilledButton(
                key: const Key('pagamento_confirmar_button'),
                onPressed: _enviando ? null : _confirmarPagamento,
                child: _enviando
                    ? SizedBox(
                        width: 20,
                        height: 20,
                        child: CircularProgressIndicator(
                          strokeWidth: 2.2,
                          color: c.onAccent,
                        ),
                      )
                    : const Text('Confirmar pagamento'),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _OrigemPagamentoChip extends StatelessWidget {
  final String label;
  final bool selecionado;
  final bool enabled;
  final VoidCallback onTap;

  const _OrigemPagamentoChip({
    super.key,
    required this.label,
    required this.selecionado,
    required this.enabled,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    final c = CargaColors.of(context);
    final bg = selecionado ? c.ink : c.paper;
    final fg = selecionado ? c.paper : c.ink;
    final border = selecionado ? c.ink : c.inputBorder;

    return Material(
      color: bg,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(CargaRadii.sm),
        side: BorderSide(color: border, width: 1.2),
      ),
      clipBehavior: Clip.antiAlias,
      child: InkWell(
        onTap: enabled ? onTap : null,
        child: ConstrainedBox(
          constraints: const BoxConstraints(minHeight: 48),
          child: Center(
            child: Text(
              label,
              style: TextStyle(
                fontFamily: CargaTextStyles.fontText,
                fontSize: 14,
                fontWeight: FontWeight.w700,
                color: enabled ? fg : c.inkMuted,
              ),
            ),
          ),
        ),
      ),
    );
  }
}
