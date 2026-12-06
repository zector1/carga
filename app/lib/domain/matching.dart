/// Normalização de nomes e matching aproximado de parceiros sem pacotes externos.
library;

import 'aritmetica.dart';
import 'entidades.dart';

final RegExp _reNaoAlnum = RegExp(r'[^a-z0-9\s]');
final RegExp _reEspacos = RegExp(r'\s+');

/// Mapeamento NFKD para caracteres latinos/compatibilidade (paridade com Python `unicodedata.normalize("NFKD")`).
const Map<int, String> _nfkdMap = {
  0x00AA: 'a',
  0x00B2: '2',
  0x00B3: '3',
  0x00B9: '1',
  0x00BA: 'o',
  0x00BC: '1 4',
  0x00BD: '1 2',
  0x00BE: '3 4',
  0x00C0: 'a',
  0x00C1: 'a',
  0x00C2: 'a',
  0x00C3: 'a',
  0x00C4: 'a',
  0x00C5: 'a',
  0x00C7: 'c',
  0x00C8: 'e',
  0x00C9: 'e',
  0x00CA: 'e',
  0x00CB: 'e',
  0x00CC: 'i',
  0x00CD: 'i',
  0x00CE: 'i',
  0x00CF: 'i',
  0x00D1: 'n',
  0x00D2: 'o',
  0x00D3: 'o',
  0x00D4: 'o',
  0x00D5: 'o',
  0x00D6: 'o',
  0x00D9: 'u',
  0x00DA: 'u',
  0x00DB: 'u',
  0x00DC: 'u',
  0x00DD: 'y',
  0x00E0: 'a',
  0x00E1: 'a',
  0x00E2: 'a',
  0x00E3: 'a',
  0x00E4: 'a',
  0x00E5: 'a',
  0x00E7: 'c',
  0x00E8: 'e',
  0x00E9: 'e',
  0x00EA: 'e',
  0x00EB: 'e',
  0x00EC: 'i',
  0x00ED: 'i',
  0x00EE: 'i',
  0x00EF: 'i',
  0x00F1: 'n',
  0x00F2: 'o',
  0x00F3: 'o',
  0x00F4: 'o',
  0x00F5: 'o',
  0x00F6: 'o',
  0x00F9: 'u',
  0x00FA: 'u',
  0x00FB: 'u',
  0x00FC: 'u',
  0x00FD: 'y',
  0x00FF: 'y',
  0x0100: 'a',
  0x0101: 'a',
  0x0102: 'a',
  0x0103: 'a',
  0x0104: 'a',
  0x0105: 'a',
  0x0106: 'c',
  0x0107: 'c',
  0x0108: 'c',
  0x0109: 'c',
  0x010A: 'c',
  0x010B: 'c',
  0x010C: 'c',
  0x010D: 'c',
  0x010E: 'd',
  0x010F: 'd',
  0x0112: 'e',
  0x0113: 'e',
  0x0114: 'e',
  0x0115: 'e',
  0x0116: 'e',
  0x0117: 'e',
  0x0118: 'e',
  0x0119: 'e',
  0x011A: 'e',
  0x011B: 'e',
  0x011C: 'g',
  0x011D: 'g',
  0x011E: 'g',
  0x011F: 'g',
  0x0120: 'g',
  0x0121: 'g',
  0x0122: 'g',
  0x0123: 'g',
  0x0124: 'h',
  0x0125: 'h',
  0x0128: 'i',
  0x0129: 'i',
  0x012A: 'i',
  0x012B: 'i',
  0x012C: 'i',
  0x012D: 'i',
  0x012E: 'i',
  0x012F: 'i',
  0x0130: 'i',
  0x0132: 'ij',
  0x0133: 'ij',
  0x0134: 'j',
  0x0135: 'j',
  0x0136: 'k',
  0x0137: 'k',
  0x0139: 'l',
  0x013A: 'l',
  0x013B: 'l',
  0x013C: 'l',
  0x013D: 'l',
  0x013E: 'l',
  0x013F: 'l',
  0x0140: 'l',
  0x0143: 'n',
  0x0144: 'n',
  0x0145: 'n',
  0x0146: 'n',
  0x0147: 'n',
  0x0148: 'n',
  0x0149: 'n',
  0x014C: 'o',
  0x014D: 'o',
  0x014E: 'o',
  0x014F: 'o',
  0x0150: 'o',
  0x0151: 'o',
  0x0154: 'r',
  0x0155: 'r',
  0x0156: 'r',
  0x0157: 'r',
  0x0158: 'r',
  0x0159: 'r',
  0x015A: 's',
  0x015B: 's',
  0x015C: 's',
  0x015D: 's',
  0x015E: 's',
  0x015F: 's',
  0x0160: 's',
  0x0161: 's',
  0x0162: 't',
  0x0163: 't',
  0x0164: 't',
  0x0165: 't',
  0x0168: 'u',
  0x0169: 'u',
  0x016A: 'u',
  0x016B: 'u',
  0x016C: 'u',
  0x016D: 'u',
  0x016E: 'u',
  0x016F: 'u',
  0x0170: 'u',
  0x0171: 'u',
  0x0172: 'u',
  0x0173: 'u',
  0x0174: 'w',
  0x0175: 'w',
  0x0176: 'y',
  0x0177: 'y',
  0x0178: 'y',
  0x0179: 'z',
  0x017A: 'z',
  0x017B: 'z',
  0x017C: 'z',
  0x017D: 'z',
  0x017E: 'z',
  0x017F: 's',
  0x01A0: 'o',
  0x01A1: 'o',
  0x01AF: 'u',
  0x01B0: 'u',
  0x01C4: 'dz',
  0x01C5: 'dz',
  0x01C6: 'dz',
  0x01C7: 'lj',
  0x01C8: 'lj',
  0x01C9: 'lj',
  0x01CA: 'nj',
  0x01CB: 'nj',
  0x01CC: 'nj',
  0x01CD: 'a',
  0x01CE: 'a',
  0x01CF: 'i',
  0x01D0: 'i',
  0x01D1: 'o',
  0x01D2: 'o',
  0x01D3: 'u',
  0x01D4: 'u',
  0x01D5: 'u',
  0x01D6: 'u',
  0x01D7: 'u',
  0x01D8: 'u',
  0x01D9: 'u',
  0x01DA: 'u',
  0x01DB: 'u',
  0x01DC: 'u',
  0x01DE: 'a',
  0x01DF: 'a',
  0x01E0: 'a',
  0x01E1: 'a',
  0x01E6: 'g',
  0x01E7: 'g',
  0x01E8: 'k',
  0x01E9: 'k',
  0x01EA: 'o',
  0x01EB: 'o',
  0x01EC: 'o',
  0x01ED: 'o',
  0x01F0: 'j',
  0x01F1: 'dz',
  0x01F2: 'dz',
  0x01F3: 'dz',
  0x01F4: 'g',
  0x01F5: 'g',
  0x01F8: 'n',
  0x01F9: 'n',
  0x01FA: 'a',
  0x01FB: 'a',
  0x0200: 'a',
  0x0201: 'a',
  0x0202: 'a',
  0x0203: 'a',
  0x0204: 'e',
  0x0205: 'e',
  0x0206: 'e',
  0x0207: 'e',
  0x0208: 'i',
  0x0209: 'i',
  0x020A: 'i',
  0x020B: 'i',
  0x020C: 'o',
  0x020D: 'o',
  0x020E: 'o',
  0x020F: 'o',
  0x0210: 'r',
  0x0211: 'r',
  0x0212: 'r',
  0x0213: 'r',
  0x0214: 'u',
  0x0215: 'u',
  0x0216: 'u',
  0x0217: 'u',
  0x0218: 's',
  0x0219: 's',
  0x021A: 't',
  0x021B: 't',
  0x021E: 'h',
  0x021F: 'h',
  0x0226: 'a',
  0x0227: 'a',
  0x0228: 'e',
  0x0229: 'e',
  0x022A: 'o',
  0x022B: 'o',
  0x022C: 'o',
  0x022D: 'o',
  0x022E: 'o',
  0x022F: 'o',
  0x0230: 'o',
  0x0231: 'o',
  0x0232: 'y',
  0x0233: 'y',
  0xFB00: 'ff',
  0xFB01: 'fi',
  0xFB02: 'fl',
  0xFB03: 'ffi',
  0xFB04: 'ffl',
  0xFB05: 'st',
  0xFB06: 'st',
};

bool _isCombiningMark(int cp) =>
    (cp >= 0x0300 && cp <= 0x036F) ||
    (cp >= 0x1AB0 && cp <= 0x1AFF) ||
    (cp >= 0x1DC0 && cp <= 0x1DFF) ||
    (cp >= 0x20D0 && cp <= 0x20FF) ||
    (cp >= 0xFE20 && cp <= 0xFE2F);

/// Normaliza nome para minúsculas, sem acentos, sem pontuação e espaços colapsados.
String normalizarNome(String texto) {
  final buffer = StringBuffer();
  for (final cp in texto.runes) {
    if (_isCombiningMark(cp)) continue;
    final mapped = _nfkdMap[cp];
    if (mapped != null) {
      buffer.write(mapped);
    } else {
      buffer.writeCharCode(cp);
    }
  }
  final minusculo = buffer.toString().toLowerCase();
  final semPontuacao = minusculo.replaceAll(_reNaoAlnum, ' ');
  return semPontuacao.replaceAll(_reEspacos, ' ').trim();
}

/// Par candidato/pontuação avaliado no matching.
class CandidatoMatch {
  final Parceiro parceiro;
  final int score;

  const CandidatoMatch({required this.parceiro, required this.score});

  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      other is CandidatoMatch &&
          parceiro == other.parceiro &&
          score == other.score;

  @override
  int get hashCode => Object.hash(parceiro, score);
}

/// Resultado do matching aproximado de um parceiro.
class ResultadoMatch {
  final Parceiro? parceiro;
  final int score;
  final List<CandidatoMatch> candidatos;
  final bool ambiguo;

  ResultadoMatch({
    required this.parceiro,
    required this.score,
    required List<CandidatoMatch> candidatos,
    required this.ambiguo,
  }) : candidatos = List<CandidatoMatch>.unmodifiable(candidatos);
}

class _Fracao {
  final int num;
  final int den;

  const _Fracao(this.num, this.den);

  bool operator >(_Fracao other) => num * other.den > other.num * den;

  _Fracao escalar(int fNum, int fDen) => _Fracao(num * fNum, den * fDen);
}

_Fracao _maxFrac(_Fracao a, _Fracao b) => a > b ? a : b;

int _lcsLength(List<int> a, List<int> b) {
  if (a.isEmpty || b.isEmpty) return 0;
  final List<int> x;
  final List<int> y;
  if (a.length < b.length) {
    x = b;
    y = a;
  } else {
    x = a;
    y = b;
  }
  final dp = List<int>.filled(y.length + 1, 0);
  for (var i = 0; i < x.length; i++) {
    var prev = 0;
    final xi = x[i];
    for (var j = 0; j < y.length; j++) {
      final temp = dp[j + 1];
      if (xi == y[j]) {
        dp[j + 1] = prev + 1;
      } else if (dp[j] > dp[j + 1]) {
        dp[j + 1] = dp[j];
      }
      prev = temp;
    }
  }
  return dp[y.length];
}

_Fracao _ratioFrac(List<int> a, List<int> b) {
  if (a.isEmpty && b.isEmpty) return const _Fracao(100, 1);
  if (a.isEmpty || b.isEmpty) return const _Fracao(0, 1);
  final lcs = _lcsLength(a, b);
  return _Fracao(200 * lcs, a.length + b.length);
}

_Fracao _partialRatioImpl(List<int> shorter, List<int> longer) {
  final len1 = shorter.length;
  final len2 = longer.length;
  final s1CharSet = shorter.toSet();

  var best = const _Fracao(0, 1);

  for (var i = 1; i < len1; i++) {
    if (!s1CharSet.contains(longer[i - 1])) continue;
    final r = _ratioFrac(shorter, longer.sublist(0, i));
    if (r > best) {
      best = r;
      if (best.num == 100 * best.den) return const _Fracao(100, 1);
    }
  }

  for (var i = 0; i < len2 - len1; i++) {
    if (!s1CharSet.contains(longer[i + len1 - 1])) continue;
    final r = _ratioFrac(shorter, longer.sublist(i, i + len1));
    if (r > best) {
      best = r;
      if (best.num == 100 * best.den) return const _Fracao(100, 1);
    }
  }

  for (var i = len2 - len1; i < len2; i++) {
    if (!s1CharSet.contains(longer[i])) continue;
    final r = _ratioFrac(shorter, longer.sublist(i));
    if (r > best) {
      best = r;
      if (best.num == 100 * best.den) return const _Fracao(100, 1);
    }
  }

  return best;
}

_Fracao _partialRatioFrac(List<int> s1, List<int> s2) {
  if (s1.isEmpty && s2.isEmpty) return const _Fracao(100, 1);
  if (s1.isEmpty || s2.isEmpty) return const _Fracao(0, 1);

  final List<int> shorter;
  final List<int> longer;
  if (s1.length <= s2.length) {
    shorter = s1;
    longer = s2;
  } else {
    shorter = s2;
    longer = s1;
  }

  var res = _partialRatioImpl(shorter, longer);
  if (res.num != 100 * res.den && s1.length == s2.length) {
    final res2 = _partialRatioImpl(longer, shorter);
    if (res2 > res) res = res2;
  }
  return res;
}

List<String> _splitTokens(String s) {
  final trimmed = s.trim();
  if (trimmed.isEmpty) return const [];
  return trimmed.split(_reEspacos);
}

_Fracao _tokenSortRatioFrac(String s1, String s2) {
  final t1 = _splitTokens(s1).toList()..sort();
  final t2 = _splitTokens(s2).toList()..sort();
  return _ratioFrac(t1.join(' ').runes.toList(), t2.join(' ').runes.toList());
}

_Fracao _tokenSetRatioFrac(String s1, String s2) {
  final tokensA = _splitTokens(s1).toSet();
  final tokensB = _splitTokens(s2).toSet();
  if (tokensA.isEmpty || tokensB.isEmpty) return const _Fracao(0, 1);

  final intersect = tokensA.intersection(tokensB);
  final diffAb = tokensA.difference(tokensB);
  final diffBa = tokensB.difference(tokensA);

  if (intersect.isNotEmpty && (diffAb.isEmpty || diffBa.isEmpty)) {
    return const _Fracao(100, 1);
  }

  final diffAbJoined = (diffAb.toList()..sort()).join(' ');
  final diffBaJoined = (diffBa.toList()..sort()).join(' ');
  final diffAbRunes = diffAbJoined.runes.toList();
  final diffBaRunes = diffBaJoined.runes.toList();

  final abLen = diffAbRunes.length;
  final baLen = diffBaRunes.length;
  final sectLen = intersect.isEmpty
      ? 0
      : intersect.fold<int>(0, (acc, t) => acc + t.runes.length) +
          (intersect.length - 1);

  final sectSep = sectLen != 0 ? 1 : 0;
  final sectAbLen = sectLen + sectSep + abLen;
  final sectBaLen = sectLen + sectSep + baLen;
  final lenSum = sectAbLen + sectBaLen;

  final lcs = _lcsLength(diffAbRunes, diffBaRunes);
  final dist = abLen + baLen - 2 * lcs;
  var best = lenSum == 0
      ? const _Fracao(100, 1)
      : _Fracao(100 * (lenSum - dist), lenSum);

  if (sectLen == 0) return best;

  final sectAbDist = sectSep + abLen;
  final r1 = _Fracao(
    100 * (sectLen + sectAbLen - sectAbDist),
    sectLen + sectAbLen,
  );
  final sectBaDist = sectSep + baLen;
  final r2 = _Fracao(
    100 * (sectLen + sectBaLen - sectBaDist),
    sectLen + sectBaLen,
  );

  best = _maxFrac(best, r1);
  return _maxFrac(best, r2);
}

_Fracao _partialTokenRatioFrac(String s1, String s2) {
  final tokensSplitA = _splitTokens(s1);
  final tokensSplitB = _splitTokens(s2);
  final tokensA = tokensSplitA.toSet();
  final tokensB = tokensSplitB.toSet();
  if (tokensA.isEmpty || tokensB.isEmpty) return const _Fracao(0, 1);

  if (tokensA.intersection(tokensB).isNotEmpty) {
    return const _Fracao(100, 1);
  }

  final sortedA = (tokensSplitA.toList()..sort()).join(' ');
  final sortedB = (tokensSplitB.toList()..sort()).join(' ');
  final result =
      _partialRatioFrac(sortedA.runes.toList(), sortedB.runes.toList());

  final diffAb = tokensA.difference(tokensB);
  final diffBa = tokensB.difference(tokensA);
  if (tokensSplitA.length == diffAb.length &&
      tokensSplitB.length == diffBa.length) {
    return result;
  }

  final diffAbJoined = (diffAb.toList()..sort()).join(' ');
  final diffBaJoined = (diffBa.toList()..sort()).join(' ');
  return _maxFrac(
    result,
    _partialRatioFrac(diffAbJoined.runes.toList(), diffBaJoined.runes.toList()),
  );
}

/// Calcula similaridade ponderada equivalente a `rapidfuzz.fuzz.WRatio` arredondada half-up para `int` [0..100].
int wRatioInt(String s1, String s2) {
  final r1 = s1.runes.toList();
  final r2 = s2.runes.toList();
  if (r1.isEmpty || r2.isEmpty) return 0;

  final len1 = r1.length;
  final len2 = r2.length;
  final maxLen = len1 > len2 ? len1 : len2;
  final minLen = len1 < len2 ? len1 : len2;

  var endRatio = _ratioFrac(r1, r2);

  if (2 * maxLen < 3 * minLen) {
    final tokenRatio = _maxFrac(
      _tokenSetRatioFrac(s1, s2),
      _tokenSortRatioFrac(s1, s2),
    ).escalar(19, 20);
    final best = _maxFrac(endRatio, tokenRatio);
    return divArred(best.num, best.den);
  }

  final partialScaleNum = maxLen <= 8 * minLen ? 9 : 6;
  final pr = _partialRatioFrac(r1, r2).escalar(partialScaleNum, 10);
  endRatio = _maxFrac(endRatio, pr);

  final ptr = _partialTokenRatioFrac(s1, s2)
      .escalar(19 * partialScaleNum, 200);
  final best = _maxFrac(endRatio, ptr);
  return divArred(best.num, best.den);
}

/// Encontra o parceiro mais próximo usando algoritmo equivalente a `rapidfuzz.fuzz.WRatio`.
ResultadoMatch encontrarParceiro(
  String nome,
  Iterable<Parceiro> parceiros, {
  String? tipo,
  int limiar = 85,
}) {
  final nomeNorm = normalizarNome(nome);
  if (nomeNorm.isEmpty) {
    return ResultadoMatch(
      parceiro: null,
      score: 0,
      candidatos: const [],
      ambiguo: false,
    );
  }

  final avaliados = <CandidatoMatch>[];
  for (final parceiro in parceiros) {
    if (tipo != null && parceiro.tipo != tipo) continue;

    final alvos = <String>[];
    final brutos = <String>[
      parceiro.nomeNormalizado,
      parceiro.nome,
      ...parceiro.apelidos,
    ];
    for (final bruto in brutos) {
      final norm = normalizarNome(bruto);
      if (norm.isNotEmpty && !alvos.contains(norm)) {
        alvos.add(norm);
      }
    }

    if (alvos.isEmpty) continue;

    var melhorScore = 0;
    for (final alvo in alvos) {
      final s = wRatioInt(nomeNorm, alvo);
      if (s > melhorScore) melhorScore = s;
    }
    avaliados.add(CandidatoMatch(parceiro: parceiro, score: melhorScore));
  }

  if (avaliados.isEmpty) {
    return ResultadoMatch(
      parceiro: null,
      score: 0,
      candidatos: const [],
      ambiguo: false,
    );
  }

  avaliados.sort((a, b) {
    final cmpScore = b.score.compareTo(a.score);
    if (cmpScore != 0) return cmpScore;
    return normalizarNome(a.parceiro.nome)
        .compareTo(normalizarNome(b.parceiro.nome));
  });

  final melhor = avaliados.first;
  if (melhor.score < limiar) {
    return ResultadoMatch(
      parceiro: null,
      score: melhor.score,
      candidatos: avaliados,
      ambiguo: false,
    );
  }

  if (avaliados.length >= 2) {
    final segundoScore = avaliados[1].score;
    if (segundoScore >= limiar && (melhor.score - segundoScore) < 5) {
      return ResultadoMatch(
        parceiro: null,
        score: melhor.score,
        candidatos: avaliados,
        ambiguo: true,
      );
    }
  }

  return ResultadoMatch(
    parceiro: melhor.parceiro,
    score: melhor.score,
    candidatos: avaliados,
    ambiguo: false,
  );
}
