/// Componentes visuais compartilhados da identidade "Papel de Feira + Tinta de Carimbo".
library;

import 'package:carga_app/domain/domain.dart';
import 'package:carga_app/state/carga_store.dart';
import 'package:material_ui/material_ui.dart';

import 'carga_icons.dart';
import 'theme.dart';

/// Formata uma taxa em basis points (`bps` inteiros) como percentual em pt-BR.
///
/// Exemplo: `400 -> "4%"`, `1635 -> "16,35%"`, `-250 -> "-2,5%"`.
String formatarBpsPercentual(int bps, {bool incluirSimbolo = true}) {
  final negativo = bps < 0;
  final absBps = negativo ? -bps : bps;
  final inteiro = absBps ~/ 100;
  final frac = absBps % 100;

  final String numero;
  if (frac == 0) {
    numero = '$inteiro';
  } else if (frac % 10 == 0) {
    numero = '$inteiro,${frac ~/ 10}';
  } else {
    numero = '$inteiro,${frac.toString().padLeft(2, '0')}';
  }

  final sinal = negativo ? '-' : '';
  return incluirSimbolo ? '$sinal$numero%' : '$sinal$numero';
}

/// Converte texto de percentual (ex.: `"4"`, `"4%"`, `"4,5"`) para `bps` inteiros.
///
/// Retorna `null` se vazio, inválido ou fora da faixa `[0, 10000]`. Zero `double`.
int? parsePercentualParaBps(String texto) {
  var s = texto.trim();
  if (s.isEmpty) return null;
  if (s.endsWith('%')) {
    s = s.substring(0, s.length - 1).trim();
  }
  if (s.isEmpty) return null;

  s = s.replaceAll(',', '.');
  final partes = s.split('.');
  if (partes.length > 2) return null;

  final parteIntStr = partes[0];
  final parteDecStr = partes.length == 2 ? partes[1] : '';

  if (parteIntStr.isEmpty && parteDecStr.isEmpty) return null;
  if (parteIntStr.isNotEmpty && !RegExp(r'^\d+$').hasMatch(parteIntStr)) {
    return null;
  }
  if (parteDecStr.isNotEmpty && !RegExp(r'^\d{1,2}$').hasMatch(parteDecStr)) {
    return null;
  }

  final inteira = parteIntStr.isEmpty ? 0 : int.tryParse(parteIntStr);
  final dec = parteDecStr.isEmpty
      ? 0
      : int.tryParse(parteDecStr.padRight(2, '0'));
  if (inteira == null || dec == null) return null;

  final bps = inteira * 100 + dec;
  if (bps < 0 || bps > 10000) return null;
  return bps;
}

/// Cartão de papel com cantos retos (4 px) e borda 1 px sem sombra difusa.
class CargaCard extends StatelessWidget {
  final Widget child;
  final Color? backgroundColor;
  final Color? borderColor;
  final double borderWidth;
  final EdgeInsetsGeometry padding;
  final VoidCallback? onTap;

  const CargaCard({
    super.key,
    required this.child,
    this.backgroundColor,
    this.borderColor,
    this.borderWidth = 1,
    this.padding = const EdgeInsets.all(14),
    this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    final c = CargaColors.of(context);
    final bg = backgroundColor ?? c.paper;
    final border = borderColor ?? c.borderSoft;
    final shape = RoundedRectangleBorder(
      borderRadius: BorderRadius.circular(CargaRadii.sm),
      side: BorderSide(color: border, width: borderWidth),
    );

    if (onTap == null) {
      return Material(
        color: bg,
        shape: shape,
        clipBehavior: Clip.antiAlias,
        child: Padding(
          padding: padding,
          child: child,
        ),
      );
    }

    return Material(
      color: bg,
      shape: shape,
      clipBehavior: Clip.antiAlias,
      child: InkWell(
        onTap: onTap,
        child: Padding(
          padding: padding,
          child: child,
        ),
      ),
    );
  }
}

/// Tons semânticos disponíveis para o carimbo oficial [CargaStamp].
enum CargaStampTone { green, amber, gray, red }

/// Selo carimbado de balcão (inclinado -2°, borda dupla fina, caixa alta).
class CargaStamp extends StatelessWidget {
  final String label;
  final CargaStampTone tone;

  const CargaStamp({
    super.key,
    required this.label,
    this.tone = CargaStampTone.green,
  });

  factory CargaStamp.green(String label, {Key? key}) =>
      CargaStamp(key: key, label: label, tone: CargaStampTone.green);

  factory CargaStamp.amber(String label, {Key? key}) =>
      CargaStamp(key: key, label: label, tone: CargaStampTone.amber);

  factory CargaStamp.gray(String label, {Key? key}) =>
      CargaStamp(key: key, label: label, tone: CargaStampTone.gray);

  factory CargaStamp.red(String label, {Key? key}) =>
      CargaStamp(key: key, label: label, tone: CargaStampTone.red);

  Color _colorFor(CargaPalette c) => switch (tone) {
        CargaStampTone.green => c.positive,
        CargaStampTone.amber => c.warning,
        CargaStampTone.gray => c.neutralDark,
        CargaStampTone.red => c.danger,
      };

  @override
  Widget build(BuildContext context) {
    final color = _colorFor(CargaColors.of(context));
    return Transform.rotate(
      angle: -0.035,
      child: Container(
        padding: const EdgeInsets.all(1.5),
        decoration: BoxDecoration(
          borderRadius: BorderRadius.circular(3),
          border: Border.all(color: color, width: 1.4),
        ),
        child: Container(
          padding: const EdgeInsets.symmetric(horizontal: 7, vertical: 3),
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(1.5),
            border: Border.all(color: color, width: 0.9),
          ),
          child: Text(
            label.toUpperCase(),
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            style: TextStyle(
              fontFamily: CargaTextStyles.fontNumber,
              fontSize: 13,
              fontWeight: FontWeight.w800,
              letterSpacing: 1.0,
              color: color,
              height: 1.0,
            ),
          ),
        ),
      ),
    );
  }
}

/// Pílula discreta de status com cantos retos (mantida para compatibilidade auxiliar).
class StatusPill extends StatelessWidget {
  final String label;
  final Color foreground;
  final Color background;
  final Color border;

  const StatusPill({
    super.key,
    required this.label,
    required this.foreground,
    required this.background,
    required this.border,
  });

  factory StatusPill.positive(String label) => StatusPill(
        label: label,
        foreground: CargaColors.positive,
        background: CargaColors.positiveBg,
        border: CargaColors.positiveBorder,
      );

  factory StatusPill.warning(String label) => StatusPill(
        label: label,
        foreground: CargaColors.warning,
        background: CargaColors.warningBg,
        border: CargaColors.warningBorder,
      );

  factory StatusPill.danger(String label) => StatusPill(
        label: label,
        foreground: CargaColors.danger,
        background: CargaColors.dangerBg,
        border: CargaColors.dangerBorder,
      );

  factory StatusPill.neutral(String label) => StatusPill(
        label: label,
        foreground: CargaColors.inkMuted,
        background: CargaColors.surfaceSubtle,
        border: CargaColors.border,
      );

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
      decoration: BoxDecoration(
        color: background,
        borderRadius: BorderRadius.circular(CargaRadii.sm),
        border: Border.all(color: border, width: 1),
      ),
      child: Text(
        label,
        maxLines: 1,
        overflow: TextOverflow.ellipsis,
        style: TextStyle(
          fontFamily: CargaTextStyles.fontText,
          fontSize: 11,
          fontWeight: FontWeight.w700,
          color: foreground,
          height: 1.1,
        ),
      ),
    );
  }
}

/// Linha tracejada estilo nota de balcão para separar blocos de resumo.
class ReceiptRule extends StatelessWidget {
  final Color? color;
  final double dashWidth;
  final double gapWidth;

  const ReceiptRule({
    super.key,
    this.color,
    this.dashWidth = 7,
    this.gapWidth = 5,
  });

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      height: 1,
      width: double.infinity,
      child: CustomPaint(
        painter: _ReceiptRulePainter(
          color: color ?? CargaColors.of(context).border,
          dashWidth: dashWidth,
          gapWidth: gapWidth,
        ),
      ),
    );
  }
}

class _ReceiptRulePainter extends CustomPainter {
  final Color color;
  final double dashWidth;
  final double gapWidth;

  const _ReceiptRulePainter({
    required this.color,
    required this.dashWidth,
    required this.gapWidth,
  });

  @override
  void paint(Canvas canvas, Size size) {
    final paint = Paint()
      ..color = color
      ..strokeWidth = 1;
    double x = 0;
    while (x < size.width) {
      final endX = (x + dashWidth).clamp(0.0, size.width);
      canvas.drawLine(Offset(x, 0.5), Offset(endX, 0.5), paint);
      x += dashWidth + gapWidth;
    }
  }

  @override
  bool shouldRepaint(covariant _ReceiptRulePainter oldDelegate) =>
      oldDelegate.color != color ||
      oldDelegate.dashWidth != dashWidth ||
      oldDelegate.gapWidth != gapWidth;
}

/// Cabeçalho de seção em caixa alta (eyebrow) com ação/contador opcional à direita.
class CargaSectionLabel extends StatelessWidget {
  final String label;
  final Widget? action;

  const CargaSectionLabel({
    super.key,
    required this.label,
    this.action,
  });

  @override
  Widget build(BuildContext context) {
    final t = CargaTextStyles.of(context);
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 6),
      child: Row(
        children: [
          Expanded(
            child: Text(
              label.toUpperCase(),
              style: t.eyebrow,
            ),
          ),
          if (action != null) ...[
            const SizedBox(width: 8),
            action!,
          ],
        ],
      ),
    );
  }
}

/// Tipos visuais de movimentação no livro-razão (definem a cor da faixa lateral de 4 px).
enum CargaLedgerType { compra, venda, fiado, gasto, perda }

/// Item de lista de movimentação em papel `#FFFBF2` com faixa lateral colorida de 4 px.
class CargaLedgerTile extends StatelessWidget {
  final CargaLedgerType type;
  final String title;
  final String? meta;
  final String? secondaryMeta;
  final String value;
  final Color? valueColor;
  final Widget? trailingBadge;
  final VoidCallback? onTap;

  const CargaLedgerTile({
    super.key,
    required this.type,
    required this.title,
    this.meta,
    this.secondaryMeta,
    required this.value,
    this.valueColor,
    this.trailingBadge,
    this.onTap,
  });

  Color _stripeColor(CargaPalette c) => switch (type) {
        CargaLedgerType.compra => c.positive,
        CargaLedgerType.venda => c.accent,
        CargaLedgerType.fiado => c.fiadoBar,
        CargaLedgerType.gasto => c.neutral,
        CargaLedgerType.perda => c.danger,
      };

  CargaIconName get _iconName => switch (type) {
        CargaLedgerType.compra => CargaIconName.packagePlus,
        CargaLedgerType.venda => CargaIconName.tag,
        CargaLedgerType.fiado => CargaIconName.note,
        CargaLedgerType.gasto => CargaIconName.truck,
        CargaLedgerType.perda => CargaIconName.close,
      };

  @override
  Widget build(BuildContext context) {
    final c = CargaColors.of(context);
    final t = CargaTextStyles.of(context);
    final stripe = _stripeColor(c);
    final content = IntrinsicHeight(
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Container(width: 4, color: stripe),
          Expanded(
            child: Padding(
              padding: const EdgeInsets.fromLTRB(10, 10, 12, 10),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.center,
                children: [
                  Container(
                    width: 36,
                    height: 36,
                    decoration: BoxDecoration(
                      color: c.paper,
                      borderRadius: BorderRadius.circular(CargaRadii.sm),
                      border: Border.all(
                        color: c.hairlineInk,
                        width: 1,
                      ),
                    ),
                    child: Center(
                      child: CargaIcon(
                        name: _iconName,
                        size: 20,
                        color: type == CargaLedgerType.perda
                            ? c.danger
                            : c.ink,
                      ),
                    ),
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      mainAxisAlignment: MainAxisAlignment.center,
                      children: [
                        Text(
                          title,
                          style: t.cardTitle.copyWith(fontSize: 13.5),
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                        ),
                        if (meta != null && meta!.isNotEmpty) ...[
                          const SizedBox(height: 2),
                          Text(
                            meta!,
                            style: CargaTextStyles.tabular(t.bodyMuted)
                                .copyWith(fontSize: 11.5),
                          ),
                        ],
                        if (secondaryMeta != null &&
                            secondaryMeta!.isNotEmpty) ...[
                          const SizedBox(height: 2),
                          Text(
                            secondaryMeta!,
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                            style: CargaTextStyles.tabular(t.label)
                                .copyWith(fontSize: 11),
                          ),
                        ],
                      ],
                    ),
                  ),
                  const SizedBox(width: 10),
                  Column(
                    crossAxisAlignment: CrossAxisAlignment.end,
                    mainAxisAlignment: MainAxisAlignment.center,
                    children: [
                      Text(
                        value,
                        style: t.metricSmall.copyWith(
                          color: valueColor ?? c.ink,
                        ),
                      ),
                      if (trailingBadge != null) ...[
                        const SizedBox(height: 5),
                        trailingBadge!,
                      ],
                    ],
                  ),
                ],
              ),
            ),
          ),
        ],
      ),
    );

    final decoration = BoxDecoration(
      color: c.paper,
      borderRadius: BorderRadius.circular(CargaRadii.sm),
      border: Border.all(color: c.borderSoft, width: 1),
    );

    if (onTap == null) {
      return ClipRRect(
        borderRadius: BorderRadius.circular(CargaRadii.sm),
        child: DecoratedBox(
          decoration: decoration,
          child: content,
        ),
      );
    }

    return Material(
      color: c.paper,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(CargaRadii.sm),
        side: BorderSide(color: c.borderSoft, width: 1),
      ),
      clipBehavior: Clip.antiAlias,
      child: InkWell(
        onTap: onTap,
        child: content,
      ),
    );
  }
}

/// Bloco de métrica com rótulo legível e valor numérico tabular em `BarlowCondensed`.
class MetricTile extends StatelessWidget {
  final String label;
  final String value;
  final String? helper;
  final Color? valueColor;
  final Color? backgroundColor;
  final EdgeInsetsGeometry padding;

  const MetricTile({
    super.key,
    required this.label,
    required this.value,
    this.helper,
    this.valueColor,
    this.backgroundColor,
    this.padding = const EdgeInsets.all(10),
  });

  @override
  Widget build(BuildContext context) {
    final c = CargaColors.of(context);
    final t = CargaTextStyles.of(context);
    return Container(
      padding: padding,
      decoration: BoxDecoration(
        color: backgroundColor ?? c.ground,
        borderRadius: BorderRadius.circular(CargaRadii.sm),
        border: Border.all(color: c.borderSoft, width: 1),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        mainAxisSize: MainAxisSize.min,
        children: [
          Text(
            label,
            style: t.label.copyWith(fontSize: 11),
          ),
          const SizedBox(height: 4),
          Text(
            value,
            style: t.metricMedium.copyWith(
              fontSize: 21,
              color: valueColor ?? c.ink,
            ),
          ),
          if (helper != null && helper!.isNotEmpty) ...[
            const SizedBox(height: 3),
            Text(
              helper!,
              style: CargaTextStyles.tabular(t.bodyMuted)
                  .copyWith(fontSize: 11.5),
            ),
          ],
        ],
      ),
    );
  }
}

/// Linha de chave e valor alinhada com algarismos tabulares.
class KeyValueRow extends StatelessWidget {
  final String label;
  final String value;
  final Color? valueColor;
  final FontWeight valueWeight;

  const KeyValueRow({
    super.key,
    required this.label,
    required this.value,
    this.valueColor,
    this.valueWeight = FontWeight.w700,
  });

  @override
  Widget build(BuildContext context) {
    final c = CargaColors.of(context);
    final t = CargaTextStyles.of(context);
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 6),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Expanded(
            child: Text(
              label,
              style: t.bodyMuted,
            ),
          ),
          const SizedBox(width: 12),
          Text(
            value,
            textAlign: TextAlign.right,
            style: CargaTextStyles.tabular(t.body).copyWith(
              fontFamily: CargaTextStyles.fontNumber,
              fontSize: 17,
              color: valueColor ?? c.ink,
              fontWeight: valueWeight,
            ),
          ),
        ],
      ),
    );
  }
}

/// Painel de estado vazio com estética de caderno/balcão e chamada para ação.
class EmptyStatePanel extends StatelessWidget {
  final IconData? icon;
  final CargaIconName? cargaIcon;
  final String title;
  final String description;
  final String? actionLabel;
  final VoidCallback? onAction;
  final bool centered;

  const EmptyStatePanel({
    super.key,
    this.icon,
    this.cargaIcon,
    required this.title,
    required this.description,
    this.actionLabel,
    this.onAction,
    this.centered = false,
  });

  @override
  Widget build(BuildContext context) {
    final c = CargaColors.of(context);
    final t = CargaTextStyles.of(context);
    final Widget iconWidget = cargaIcon != null
        ? CargaIcon(name: cargaIcon!, size: 26, color: c.ink)
        : Icon(icon ?? Icons.info_outline, color: c.ink, size: 24);

    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(18),
      decoration: BoxDecoration(
        color: c.paper,
        borderRadius: BorderRadius.circular(CargaRadii.sm),
        border: Border.all(color: c.inputBorder, width: 1),
      ),
      child: Column(
        crossAxisAlignment:
            centered ? CrossAxisAlignment.center : CrossAxisAlignment.start,
        children: [
          iconWidget,
          const SizedBox(height: 10),
          Text(
            title,
            textAlign: centered ? TextAlign.center : TextAlign.start,
            style: t.sectionTitle,
          ),
          const SizedBox(height: 4),
          Text(
            description,
            textAlign: centered ? TextAlign.center : TextAlign.start,
            style: t.bodyMuted,
          ),
          if (actionLabel != null && onAction != null) ...[
            const SizedBox(height: 14),
            SizedBox(
              width: double.infinity,
              child: FilledButton(
                onPressed: onAction,
                child: Text(actionLabel!),
              ),
            ),
          ],
        ],
      ),
    );
  }
}

/// Faixa discreta de sincronização e estado offline (sem alarme laranja).
class SyncStatusStrip extends StatelessWidget {
  final CargaStore store;
  final VoidCallback onSync;
  final VoidCallback onOpenConfig;

  const SyncStatusStrip({
    super.key,
    required this.store,
    required this.onSync,
    required this.onOpenConfig,
  });

  String _formatarHoraSync(DateTime dt) {
    final local = dt.toLocal();
    final hh = local.hour.toString().padLeft(2, '0');
    final mm = local.minute.toString().padLeft(2, '0');
    return '$hh:$mm';
  }

  String _formatarTempoAtras(DateTime dt) {
    final diff = DateTime.now().difference(dt.toLocal());
    if (diff.inMinutes < 1) return 'agora';
    if (diff.inMinutes < 60) return 'há ${diff.inMinutes} min';
    if (diff.inHours < 24) return 'há ${diff.inHours} h';
    return 'às ${_formatarHoraSync(dt)}';
  }

  @override
  Widget build(BuildContext context) {
    final c = CargaColors.of(context);
    final t = CargaTextStyles.of(context);
    final hasError = store.erroSync != null && store.erroSync!.isNotEmpty;
    final configured = store.isApiConfigured;
    final isOfflineState = store.isOffline || hasError;

    final Color stripeColor;
    final Color bgColor;
    final String statusText;

    if (!configured) {
      stripeColor = c.neutral;
      bgColor = c.neutralBg;
      statusText = 'Servidor não configurado · Radar funciona sem internet';
    } else if (store.isSyncing) {
      stripeColor = c.accent;
      bgColor = c.paper;
      statusText = 'Atualizando dados da viagem...';
    } else if (isOfflineState) {
      stripeColor = c.neutral;
      bgColor = c.neutralBg;
      statusText = store.lastSyncAt != null
          ? 'Sem sinal · Atualizado ${_formatarTempoAtras(store.lastSyncAt!)}'
          : (hasError
              ? store.erroSync!
              : 'Sem sinal · Exibindo último cache salvo');
    } else if (store.lastSyncAt != null) {
      stripeColor = c.positive;
      bgColor = c.paper;
      statusText = 'Sincronizado às ${_formatarHoraSync(store.lastSyncAt!)}';
    } else {
      stripeColor = c.border;
      bgColor = c.paper;
      statusText = 'Pronto para atualizar com o servidor';
    }

    return ClipRRect(
      borderRadius: BorderRadius.circular(CargaRadii.sm),
      child: Container(
        key: const Key('sync_status_strip'),
        decoration: BoxDecoration(
          color: bgColor,
          border: Border(
            left: BorderSide(color: stripeColor, width: 3),
            top: BorderSide(color: c.borderSoft, width: 1),
            right: BorderSide(color: c.borderSoft, width: 1),
            bottom: BorderSide(color: c.borderSoft, width: 1),
          ),
        ),
        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
        child: Row(
          children: [
            Container(
              width: 7,
              height: 7,
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                color: stripeColor,
              ),
            ),
            const SizedBox(width: 8),
            Expanded(
              child: Text(
                statusText,
                style: CargaTextStyles.tabular(t.bodyMuted).copyWith(
                  color: c.inkMuted,
                  fontSize: 12,
                  fontWeight: FontWeight.w600,
                ),
                maxLines: 2,
                overflow: TextOverflow.ellipsis,
              ),
            ),
            const SizedBox(width: 8),
            if (!configured)
              TextButton(
                onPressed: onOpenConfig,
                style: TextButton.styleFrom(
                  minimumSize: const Size(48, 40),
                  padding: const EdgeInsets.symmetric(horizontal: 10),
                ),
                child: const Text('Configurar'),
              )
            else
              TextButton(
                onPressed: store.isSyncing ? null : onSync,
                style: TextButton.styleFrom(
                  minimumSize: const Size(48, 40),
                  padding: const EdgeInsets.symmetric(horizontal: 10),
                ),
                child: store.isSyncing
                    ? SizedBox(
                        width: 14,
                        height: 14,
                        child: CircularProgressIndicator(
                          strokeWidth: 2,
                          color: c.ink,
                        ),
                      )
                    : const Text(
                        'Atualizar',
                        style: TextStyle(
                          decoration: TextDecoration.underline,
                        ),
                      ),
              ),
          ],
        ),
      ),
    );
  }
}

/// Apresentação visual do resultado financeiro de uma viagem.
class ResultadoFinanceiroViagemUi {
  final String rotulo;
  final String valorFormatado;
  final String? subtitulo;
  final Color corTexto;
  final Color corFundo;
  final Color corBorda;

  const ResultadoFinanceiroViagemUi({
    required this.rotulo,
    required this.valorFormatado,
    this.subtitulo,
    required this.corTexto,
    required this.corFundo,
    required this.corBorda,
  });
}

/// Descreve o resultado financeiro da viagem sem alarme falso quando aberta.
ResultadoFinanceiroViagemUi descreverResultadoViagem({
  required String statusViagem,
  required ResumoViagem resumo,
  CargaPalette palette = CargaPalette.light,
}) {
  final custosTotais =
      resumo.totalComprasCentavos + resumo.totalGastosCentavos;

  if (statusViagem == viagemAberta && resumo.lucroCentavos < 0) {
    if (resumo.totalVendasCentavos == 0) {
      return ResultadoFinanceiroViagemUi(
        rotulo: 'Investido',
        valorFormatado: formatarBrlCentavos(custosTotais),
        subtitulo: 'Nenhuma venda registrada ainda',
        corTexto: palette.neutral,
        corFundo: palette.paper,
        corBorda: palette.border,
      );
    }
    return ResultadoFinanceiroViagemUi(
      rotulo: 'Saldo investido',
      valorFormatado: formatarBrlCentavos(-resumo.lucroCentavos),
      subtitulo:
          'Investido ${formatarBrlCentavos(custosTotais)} · Vendas ${formatarBrlCentavos(resumo.totalVendasCentavos)}',
      corTexto: palette.neutral,
      corFundo: palette.paper,
      corBorda: palette.border,
    );
  }

  if (resumo.lucroCentavos >= 0) {
    return ResultadoFinanceiroViagemUi(
      rotulo: 'Lucro líquido',
      valorFormatado: formatarBrlCentavos(resumo.lucroCentavos),
      corTexto: palette.positive,
      corFundo: palette.positiveBg,
      corBorda: palette.positiveBorder,
    );
  }

  return ResultadoFinanceiroViagemUi(
    rotulo: 'Prejuízo',
    valorFormatado: formatarBrlCentavos(-resumo.lucroCentavos),
    corTexto: palette.danger,
    corFundo: palette.dangerBg,
    corBorda: palette.dangerBorder,
  );
}

/// Unidades mais comuns usadas no CEASA para seleção rápida.
const List<String> unidadesCeasaComuns = ['cx', 'sc', 'kg', 'dz', 'un'];

/// Formata a unidade para exibição curta na UI (`un` ou nulo -> `'un.'`).
String formatarUnidadeExibicao(String? unidade) {
  final norm = normalizarUnidade(unidade);
  if (norm == null || norm.toLowerCase() == 'un') {
    return 'un.';
  }
  return norm;
}

/// Seletor rápido em grade de 5 botões retos para unidades comuns da CEASA.
class UnidadeQuickChips extends StatelessWidget {
  final String? selecionada;
  final ValueChanged<String> onSelected;
  final bool enabled;

  const UnidadeQuickChips({
    super.key,
    required this.selecionada,
    required this.onSelected,
    this.enabled = true,
  });

  @override
  Widget build(BuildContext context) {
    final atual = normalizarUnidade(selecionada)?.toLowerCase();
    return Row(
      children: [
        for (var i = 0; i < unidadesCeasaComuns.length; i++) ...[
          if (i > 0) const SizedBox(width: 6),
          Expanded(
            child: _UnidadeChip(
              label: unidadesCeasaComuns[i],
              selecionado: atual == unidadesCeasaComuns[i],
              enabled: enabled,
              onTap: () => onSelected(unidadesCeasaComuns[i]),
            ),
          ),
        ],
      ],
    );
  }
}

class _UnidadeChip extends StatelessWidget {
  final String label;
  final bool selecionado;
  final bool enabled;
  final VoidCallback onTap;

  const _UnidadeChip({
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
        side: BorderSide(color: border, width: 1),
      ),
      clipBehavior: Clip.antiAlias,
      child: InkWell(
        onTap: enabled ? onTap : null,
        child: ConstrainedBox(
          constraints: const BoxConstraints(minHeight: 44),
          child: Center(
            child: Text(
              label,
              style: TextStyle(
                fontFamily: CargaTextStyles.fontNumber,
                fontSize: 16,
                fontWeight: FontWeight.w700,
                color: enabled ? fg : c.inkMuted,
                height: 1.0,
              ),
            ),
          ),
        ),
      ),
    );
  }
}
