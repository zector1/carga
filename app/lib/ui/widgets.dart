/// Componentes visuais compartilhados e helpers inteiros de formatação na UI.
library;

import 'package:carga_app/state/carga_store.dart';
import 'package:material_ui/material_ui.dart';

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

/// Cartão estrutural limpo com borda 1px e zero sombra difusa.
class CargaCard extends StatelessWidget {
  final Widget child;
  final Color backgroundColor;
  final Color borderColor;
  final EdgeInsetsGeometry padding;
  final VoidCallback? onTap;

  const CargaCard({
    super.key,
    required this.child,
    this.backgroundColor = CargaColors.background,
    this.borderColor = CargaColors.border,
    this.padding = const EdgeInsets.all(16),
    this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    final shape = RoundedRectangleBorder(
      borderRadius: BorderRadius.circular(12),
      side: BorderSide(color: borderColor, width: 1),
    );

    if (onTap == null) {
      return Container(
        decoration: BoxDecoration(
          color: backgroundColor,
          borderRadius: BorderRadius.circular(12),
          border: Border.all(color: borderColor, width: 1),
        ),
        padding: padding,
        child: child,
      );
    }

    return Material(
      color: backgroundColor,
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

/// Pílula discreta de status em sentence case (nunca caixa alta).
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
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
      decoration: BoxDecoration(
        color: background,
        borderRadius: BorderRadius.circular(999),
        border: Border.all(color: border, width: 1),
      ),
      child: Text(
        label,
        maxLines: 1,
        overflow: TextOverflow.ellipsis,
        style: TextStyle(
          fontSize: 12,
          fontWeight: FontWeight.w600,
          color: foreground,
          height: 1.1,
        ),
      ),
    );
  }
}

/// Bloco de métrica com rótulo legível e valor numérico tabular.
class MetricTile extends StatelessWidget {
  final String label;
  final String value;
  final String? helper;
  final Color valueColor;
  final Color backgroundColor;

  const MetricTile({
    super.key,
    required this.label,
    required this.value,
    this.helper,
    this.valueColor = CargaColors.ink,
    this.backgroundColor = CargaColors.surfaceSubtle,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: backgroundColor,
        borderRadius: BorderRadius.circular(10),
        border: Border.all(color: CargaColors.border, width: 1),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        mainAxisSize: MainAxisSize.min,
        children: [
          Text(
            label,
            style: CargaTextStyles.label,
          ),
          const SizedBox(height: 6),
          Text(
            value,
            style: CargaTextStyles.metricMedium.copyWith(color: valueColor),
          ),
          if (helper != null && helper!.isNotEmpty) ...[
            const SizedBox(height: 4),
            Text(
              helper!,
              style: CargaTextStyles.tabular(CargaTextStyles.bodyMuted)
                  .copyWith(fontSize: 12),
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
  final Color valueColor;
  final FontWeight valueWeight;

  const KeyValueRow({
    super.key,
    required this.label,
    required this.value,
    this.valueColor = CargaColors.ink,
    this.valueWeight = FontWeight.w600,
  });

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 6),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Expanded(
            child: Text(
              label,
              style: CargaTextStyles.bodyMuted,
            ),
          ),
          const SizedBox(width: 12),
          Text(
            value,
            textAlign: TextAlign.right,
            style: CargaTextStyles.tabular(CargaTextStyles.body).copyWith(
              color: valueColor,
              fontWeight: valueWeight,
            ),
          ),
        ],
      ),
    );
  }
}

/// Painel de estado vazio direto com chamada para ação.
class EmptyStatePanel extends StatelessWidget {
  final IconData icon;
  final String title;
  final String description;
  final String? actionLabel;
  final VoidCallback? onAction;

  const EmptyStatePanel({
    super.key,
    required this.icon,
    required this.title,
    required this.description,
    this.actionLabel,
    this.onAction,
  });

  @override
  Widget build(BuildContext context) {
    return CargaCard(
      backgroundColor: CargaColors.surfaceSubtle,
      padding: const EdgeInsets.all(20),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Container(
            width: 44,
            height: 44,
            decoration: BoxDecoration(
              color: CargaColors.accentSoft,
              borderRadius: BorderRadius.circular(10),
              border: Border.all(color: CargaColors.positiveBorder),
            ),
            child: Icon(icon, color: CargaColors.primary, size: 22),
          ),
          const SizedBox(height: 14),
          Text(title, style: CargaTextStyles.sectionTitle),
          const SizedBox(height: 6),
          Text(description, style: CargaTextStyles.bodyMuted),
          if (actionLabel != null && onAction != null) ...[
            const SizedBox(height: 16),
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

/// Faixa discreta de sincronização e alertas de rede/configuração.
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

  @override
  Widget build(BuildContext context) {
    final hasError = store.erroSync != null && store.erroSync!.isNotEmpty;
    final configured = store.isApiConfigured;

    final Color bgColor;
    final Color borderColor;
    final String statusText;

    if (hasError) {
      bgColor = CargaColors.warningBg;
      borderColor = CargaColors.warningBorder;
      statusText = store.erroSync!;
    } else if (!configured) {
      bgColor = CargaColors.surfaceSubtle;
      borderColor = CargaColors.border;
      statusText = 'Servidor não configurado. Radar funciona sem internet.';
    } else if (store.isSyncing) {
      bgColor = CargaColors.accentSoft;
      borderColor = CargaColors.positiveBorder;
      statusText = 'Atualizando dados da viagem...';
    } else if (store.isOffline) {
      bgColor = CargaColors.warningBg;
      borderColor = CargaColors.warningBorder;
      statusText = 'Modo offline: exibindo último cache salvo.';
    } else if (store.lastSyncAt != null) {
      bgColor = CargaColors.surfaceSubtle;
      borderColor = CargaColors.border;
      statusText =
          'Sincronizado às ${_formatarHoraSync(store.lastSyncAt!)}';
    } else {
      bgColor = CargaColors.surfaceSubtle;
      borderColor = CargaColors.border;
      statusText = 'Pronto para atualizar com o servidor.';
    }

    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
      decoration: BoxDecoration(
        color: bgColor,
        borderRadius: BorderRadius.circular(10),
        border: Border.all(color: borderColor, width: 1),
      ),
      child: Row(
        children: [
          Icon(
            hasError || store.isOffline
                ? Icons.cloud_off_outlined
                : configured
                    ? Icons.cloud_done_outlined
                    : Icons.settings_outlined,
            size: 18,
            color: hasError || store.isOffline
                ? CargaColors.warning
                : CargaColors.primary,
          ),
          const SizedBox(width: 10),
          Expanded(
            child: Text(
              statusText,
              style: CargaTextStyles.tabular(CargaTextStyles.bodyMuted).copyWith(
                color: CargaColors.ink,
                fontSize: 12,
              ),
              maxLines: 2,
              overflow: TextOverflow.ellipsis,
            ),
          ),
          const SizedBox(width: 8),
          if (!configured)
            TextButton(
              onPressed: onOpenConfig,
              child: const Text('Configurar'),
            )
          else
            OutlinedButton(
              onPressed: store.isSyncing ? null : onSync,
              style: OutlinedButton.styleFrom(
                minimumSize: const Size(48, 48),
                padding: const EdgeInsets.symmetric(horizontal: 12),
              ),
              child: store.isSyncing
                  ? const SizedBox(
                      width: 16,
                      height: 16,
                      child: CircularProgressIndicator(
                        strokeWidth: 2,
                        color: CargaColors.primary,
                      ),
                    )
                  : const Text('Atualizar'),
            ),
        ],
      ),
    );
  }
}
