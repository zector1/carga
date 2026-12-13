/// Assinatura visual (BrandMark) e conjunto único de ícones lineares (1,9 px) do Carga.
library;

import 'dart:math' as math;

import 'package:material_ui/material_ui.dart';

import 'theme.dart';

/// Nomes dos ícones oficiais do Carga (estilo linear 1,9 px, cantos arredondados).
enum CargaIconName {
  truck,
  scale,
  history,
  note,
  menu,
  packagePlus,
  tag,
  search,
  filter,
  whatsapp,
  check,
  close,
}

/// Ícone linear desenhado em vetor nativo (`viewBox 0 0 24 24`, traço 1,9 px).
class CargaIcon extends StatelessWidget {
  final CargaIconName name;
  final double size;
  final Color? color;

  const CargaIcon({
    super.key,
    required this.name,
    this.size = 22,
    this.color,
  });

  @override
  Widget build(BuildContext context) {
    final effectiveColor =
        color ?? IconTheme.of(context).color ?? CargaColors.of(context).ink;
    return SizedBox(
      width: size,
      height: size,
      child: CustomPaint(
        painter: _CargaIconPainter(name: name, color: effectiveColor),
      ),
    );
  }
}

class _CargaIconPainter extends CustomPainter {
  final CargaIconName name;
  final Color color;

  const _CargaIconPainter({
    required this.name,
    required this.color,
  });

  @override
  void paint(Canvas canvas, Size size) {
    final sx = size.width / 24.0;
    final sy = size.height / 24.0;
    canvas.save();
    canvas.scale(sx, sy);

    final paint = Paint()
      ..color = color
      ..style = PaintingStyle.stroke
      ..strokeWidth = 1.9
      ..strokeCap = StrokeCap.round
      ..strokeJoin = StrokeJoin.round;

    switch (name) {
      case CargaIconName.truck:
        canvas.drawRect(const Rect.fromLTWH(3, 6, 11, 10), paint);
        final cab = Path()
          ..moveTo(14, 10)
          ..lineTo(18, 10)
          ..lineTo(21, 13)
          ..lineTo(21, 16)
          ..lineTo(14, 16)
          ..close();
        canvas.drawPath(cab, paint);
        canvas.drawCircle(const Offset(7, 18), 2, paint);
        canvas.drawCircle(const Offset(18, 18), 2, paint);

      case CargaIconName.scale:
        canvas.drawLine(const Offset(12, 4), const Offset(12, 20), paint);
        canvas.drawLine(const Offset(5, 7), const Offset(19, 7), paint);
        final leftPan = Path()
          ..moveTo(7, 7)
          ..lineTo(3, 14)
          ..lineTo(11, 14)
          ..close();
        final rightPan = Path()
          ..moveTo(17, 7)
          ..lineTo(13, 14)
          ..lineTo(21, 14)
          ..close();
        canvas.drawPath(leftPan, paint);
        canvas.drawPath(rightPan, paint);
        canvas.drawLine(const Offset(8, 20), const Offset(16, 20), paint);

      case CargaIconName.history:
        final arcRect = Rect.fromCircle(center: const Offset(12, 12), radius: 8);
        canvas.drawArc(
          arcRect,
          -math.pi * 0.85,
          math.pi * 1.68,
          false,
          paint,
        );
        final arrow = Path()
          ..moveTo(4, 5)
          ..lineTo(4, 9)
          ..lineTo(8, 9);
        canvas.drawPath(arrow, paint);
        final hands = Path()
          ..moveTo(12, 8)
          ..lineTo(12, 13)
          ..lineTo(15, 15);
        canvas.drawPath(hands, paint);

      case CargaIconName.note:
        final doc = Path()
          ..moveTo(6, 3)
          ..lineTo(18, 3)
          ..lineTo(18, 21)
          ..lineTo(15, 19)
          ..lineTo(12, 21)
          ..lineTo(9, 19)
          ..lineTo(6, 21)
          ..close();
        canvas.drawPath(doc, paint);
        canvas.drawLine(const Offset(9, 8), const Offset(15, 8), paint);
        canvas.drawLine(const Offset(9, 12), const Offset(15, 12), paint);
        canvas.drawLine(const Offset(9, 16), const Offset(12, 16), paint);

      case CargaIconName.menu:
        canvas.drawCircle(const Offset(12, 8), 3, paint);
        final shoulders = Path()
          ..moveTo(5, 20)
          ..cubicTo(5.8, 16, 8, 14, 12, 14)
          ..cubicTo(16, 14, 18.2, 16, 19, 20);
        canvas.drawPath(shoulders, paint);
        canvas.drawLine(const Offset(3, 3.5), const Offset(6, 3.5), paint);
        canvas.drawLine(const Offset(3, 6.5), const Offset(5, 6.5), paint);

      case CargaIconName.packagePlus:
        final box = Path()
          ..moveTo(4, 7)
          ..lineTo(12, 3)
          ..lineTo(20, 7)
          ..lineTo(20, 17)
          ..lineTo(12, 21)
          ..lineTo(4, 17)
          ..close();
        canvas.drawPath(box, paint);
        final crease = Path()
          ..moveTo(4, 7)
          ..lineTo(12, 11)
          ..lineTo(20, 7);
        canvas.drawPath(crease, paint);
        canvas.drawLine(const Offset(12, 11), const Offset(12, 21), paint);
        canvas.drawLine(const Offset(8, 5), const Offset(16, 9), paint);
        canvas.drawLine(const Offset(18, 14), const Offset(18, 19), paint);
        canvas.drawLine(const Offset(15.5, 16.5), const Offset(20.5, 16.5), paint);

      case CargaIconName.tag:
        final tagPath = Path()
          ..moveTo(20, 13)
          ..lineTo(13, 20)
          ..lineTo(4, 11)
          ..lineTo(4, 4)
          ..lineTo(11, 4)
          ..close();
        canvas.drawPath(tagPath, paint);
        canvas.drawCircle(const Offset(8.5, 8.5), 1.2, paint);
        canvas.drawLine(const Offset(12, 14), const Offset(15, 11), paint);

      case CargaIconName.search:
        canvas.drawCircle(const Offset(10.5, 10.5), 6.5, paint);
        canvas.drawLine(const Offset(16, 16), const Offset(20.5, 20.5), paint);

      case CargaIconName.filter:
        canvas.drawLine(const Offset(4, 6), const Offset(20, 6), paint);
        canvas.drawLine(const Offset(7, 12), const Offset(17, 12), paint);
        canvas.drawLine(const Offset(10, 18), const Offset(14, 18), paint);

      case CargaIconName.whatsapp:
        final bubble = Path()
          ..moveTo(20, 11.5)
          ..arcToPoint(
            const Offset(8.2, 18.5),
            radius: const Radius.circular(8),
            largeArc: false,
            clockwise: true,
          )
          ..lineTo(4, 20)
          ..lineTo(5.5, 16)
          ..arcToPoint(
            const Offset(20, 11.5),
            radius: const Radius.circular(8),
            largeArc: true,
            clockwise: true,
          );
        canvas.drawPath(bubble, paint);
        final handset = Path()
          ..moveTo(8.5, 8.5)
          ..quadraticBezierTo(9.8, 12.6, 14, 14.5)
          ..lineTo(15.4, 13.1);
        canvas.drawPath(handset, paint);

      case CargaIconName.check:
        final tick = Path()
          ..moveTo(5, 12)
          ..lineTo(9, 16)
          ..lineTo(19, 6);
        canvas.drawPath(tick, paint);

      case CargaIconName.close:
        canvas.drawLine(const Offset(6, 6), const Offset(18, 18), paint);
        canvas.drawLine(const Offset(18, 6), const Offset(6, 18), paint);
    }

    canvas.restore();
  }

  @override
  bool shouldRepaint(covariant _CargaIconPainter oldDelegate) =>
      oldDelegate.name != name || oldDelegate.color != color;
}

/// Logo oficial do Carga: caixa de feira com seta de carga saindo + tipografia condensada.
class CargaBrandMark extends StatelessWidget {
  final bool compact;
  final bool mono;
  final Color? color;
  final double iconSize;

  const CargaBrandMark({
    super.key,
    this.compact = false,
    this.mono = false,
    this.color,
    this.iconSize = 34,
  });

  @override
  Widget build(BuildContext context) {
    final c = CargaColors.of(context);
    final fg = color ?? c.ink;
    final mark = SizedBox(
      width: iconSize,
      height: iconSize,
      child: CustomPaint(
        painter: _BrandMarkPainter(
          strokeColor: fg,
          arrowFill: mono ? Colors.transparent : c.paper,
        ),
      ),
    );

    if (compact) return mark;

    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        mark,
        const SizedBox(width: 8),
        Text(
          'Carga',
          style: TextStyle(
            fontFamily: CargaTextStyles.fontNumber,
            fontSize: 27,
            fontWeight: FontWeight.w800,
            color: fg,
            letterSpacing: -0.3,
            height: 1.0,
          ),
        ),
      ],
    );
  }
}

class _BrandMarkPainter extends CustomPainter {
  final Color strokeColor;
  final Color arrowFill;

  const _BrandMarkPainter({
    required this.strokeColor,
    required this.arrowFill,
  });

  @override
  void paint(Canvas canvas, Size size) {
    final sx = size.width / 52.0;
    final sy = size.height / 52.0;
    canvas.save();
    canvas.scale(sx, sy);

    final basePaint = Paint()
      ..color = strokeColor
      ..style = PaintingStyle.stroke
      ..strokeWidth = 2.7
      ..strokeCap = StrokeCap.round
      ..strokeJoin = StrokeJoin.round;

    final box = Path()
      ..moveTo(7, 18.5)
      ..lineTo(26, 9)
      ..lineTo(45, 18.5)
      ..lineTo(45, 40.5)
      ..lineTo(26, 47)
      ..lineTo(7, 40.5)
      ..close();
    canvas.drawPath(box, basePaint);

    final fold = Path()
      ..moveTo(7, 18.5)
      ..lineTo(26, 26)
      ..lineTo(45, 18.5);
    canvas.drawPath(fold, basePaint);
    canvas.drawLine(const Offset(26, 26), const Offset(26, 47), basePaint);
    canvas.drawLine(const Offset(15, 14.5), const Offset(34, 22), basePaint);

    if (arrowFill != Colors.transparent) {
      final halo = Paint()
        ..color = arrowFill
        ..style = PaintingStyle.stroke
        ..strokeWidth = 6.2
        ..strokeCap = StrokeCap.round
        ..strokeJoin = StrokeJoin.round;
      canvas.drawLine(const Offset(16, 34), const Offset(34, 34), halo);
      final headHalo = Path()
        ..moveTo(29, 29)
        ..lineTo(34, 34)
        ..lineTo(29, 39);
      canvas.drawPath(headHalo, halo);
    }

    final arrowPaint = Paint()
      ..color = strokeColor
      ..style = PaintingStyle.stroke
      ..strokeWidth = 3.2
      ..strokeCap = StrokeCap.round
      ..strokeJoin = StrokeJoin.round;
    canvas.drawLine(const Offset(16, 34), const Offset(34, 34), arrowPaint);
    final head = Path()
      ..moveTo(29, 29)
      ..lineTo(34, 34)
      ..lineTo(29, 39);
    canvas.drawPath(head, arrowPaint);

    canvas.restore();
  }

  @override
  bool shouldRepaint(covariant _BrandMarkPainter oldDelegate) =>
      oldDelegate.strokeColor != strokeColor ||
      oldDelegate.arrowFill != arrowFill;
}
