/// Formatação e parsing determinístico de valores monetários em BRL (centavos inteiros).
library;

/// Formata [centavos] em padrão brasileiro (ex.: `153000 -> "R$ 1.530,00"`, `-200 -> "-R$ 2,00"`).
String formatarBrlCentavos(int centavos, {bool incluirSimbolo = true}) {
  final negativo = centavos < 0;
  final absCentavos = negativo ? -centavos : centavos;
  final reais = absCentavos ~/ 100;
  final cents = absCentavos % 100;

  final reaisStr = _formatarMilhares(reais.toString());
  final centsStr = cents.toString().padLeft(2, '0');
  final valor = '$reaisStr,$centsStr';

  if (!incluirSimbolo) {
    return negativo ? '-$valor' : valor;
  }
  return negativo ? '-R\$ $valor' : 'R\$ $valor';
}

String _formatarMilhares(String digitos) {
  if (digitos.length <= 3) return digitos;
  final buffer = StringBuffer();
  final resto = digitos.length % 3;
  var i = 0;
  if (resto > 0) {
    buffer.write(digitos.substring(0, resto));
    i = resto;
  }
  while (i < digitos.length) {
    if (buffer.isNotEmpty) buffer.write('.');
    buffer.write(digitos.substring(i, i + 3));
    i += 3;
  }
  return buffer.toString();
}

final _reApenasPermitidos = RegExp(r'^[0-9.,]+$');
final _reDigitos = RegExp(r'^\d+$');
final _reDecimais = RegExp(r'^\d{1,2}$');
final _reMilharesPonto = RegExp(r'^\d{1,3}(\.\d{3})+$');
final _reMilharesVirgula = RegExp(r'^\d{1,3}(,\d{3})+$');

/// Converte uma string monetária BRL para centavos inteiros sem usar `double`.
///
/// Aceita formatos como `"R$ 1.530,00"`, `"-R$ 2,00"`, `"1530,5"`, `"1530"`,
/// `"1.530"`, `"1530.50"`. Retorna `null` para entradas vazias ou inválidas.
int? parseBrlParaCentavos(String texto) {
  var s = texto.trim();
  if (s.isEmpty) return null;

  var negativo = false;
  var sinalEncontrado = false;

  if (s.startsWith('-') || s.startsWith('+')) {
    negativo = s.startsWith('-');
    sinalEncontrado = true;
    s = s.substring(1).trimLeft();
  }

  if (s.length >= 2 && s.substring(0, 2).toUpperCase() == 'R\$') {
    s = s.substring(2).trimLeft();
  }

  if (!sinalEncontrado && (s.startsWith('-') || s.startsWith('+'))) {
    negativo = s.startsWith('-');
    s = s.substring(1).trimLeft();
  }

  s = s.trim();
  if (s.isEmpty || !_reApenasPermitidos.hasMatch(s)) return null;

  final temVirgula = s.contains(',');
  final temPonto = s.contains('.');

  String parteInteira;
  String parteDecimal;

  if (temVirgula && temPonto) {
    final ultimaVirgula = s.lastIndexOf(',');
    final ultimoPonto = s.lastIndexOf('.');
    if (ultimaVirgula > ultimoPonto) {
      // Padrão pt-BR: 1.530,50
      if (s.indexOf(',') != ultimaVirgula) return null;
      parteInteira = s.substring(0, ultimaVirgula);
      parteDecimal = s.substring(ultimaVirgula + 1);
      if (!_reMilharesPonto.hasMatch(parteInteira) ||
          !_reDecimais.hasMatch(parteDecimal)) {
        return null;
      }
      parteInteira = parteInteira.replaceAll('.', '');
    } else {
      // Padrão US: 1,530.50
      if (s.indexOf('.') != ultimoPonto) return null;
      parteInteira = s.substring(0, ultimoPonto);
      parteDecimal = s.substring(ultimoPonto + 1);
      if (!_reMilharesVirgula.hasMatch(parteInteira) ||
          !_reDecimais.hasMatch(parteDecimal)) {
        return null;
      }
      parteInteira = parteInteira.replaceAll(',', '');
    }
  } else if (temVirgula) {
    final idx = s.indexOf(',');
    if (idx != s.lastIndexOf(',')) return null;
    parteInteira = s.substring(0, idx);
    parteDecimal = s.substring(idx + 1);
    if ((parteInteira.isNotEmpty && !_reDigitos.hasMatch(parteInteira)) ||
        !_reDecimais.hasMatch(parteDecimal)) {
      return null;
    }
  } else if (temPonto) {
    final primeiroPonto = s.indexOf('.');
    final ultimoPonto = s.lastIndexOf('.');
    if (primeiroPonto != ultimoPonto) {
      if (!_reMilharesPonto.hasMatch(s)) return null;
      parteInteira = s.replaceAll('.', '');
      parteDecimal = '00';
    } else {
      final esquerda = s.substring(0, primeiroPonto);
      final direita = s.substring(primeiroPonto + 1);
      if (direita.isEmpty) return null;
      if (direita.length == 3 &&
          esquerda.isNotEmpty &&
          esquerda.length <= 3 &&
          _reDigitos.hasMatch(esquerda) &&
          _reDigitos.hasMatch(direita) &&
          int.parse(esquerda) > 0) {
        parteInteira = '$esquerda$direita';
        parteDecimal = '00';
      } else if ((esquerda.isEmpty || _reDigitos.hasMatch(esquerda)) &&
          _reDecimais.hasMatch(direita)) {
        parteInteira = esquerda;
        parteDecimal = direita;
      } else {
        return null;
      }
    }
  } else {
    if (!_reDigitos.hasMatch(s)) return null;
    parteInteira = s;
    parteDecimal = '00';
  }

  final reais = parteInteira.isEmpty ? 0 : int.tryParse(parteInteira);
  final cents = int.tryParse(parteDecimal.padRight(2, '0'));
  if (reais == null || cents == null) return null;

  // Evita overflow de inteiro de 64 bits em entradas exageradas.
  if (reais > 92233720368547758) return null;
  final total = reais * 100 + cents;
  return negativo ? -total : total;
}
