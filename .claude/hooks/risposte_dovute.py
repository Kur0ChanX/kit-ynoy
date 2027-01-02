#!/usr/bin/env python3
"""Ogni messaggio di Mario nel turno ha la sua risposta (C35; Mario 02/01: «quando scrivo dopo, tu rispondi subito alla domanda successiva
e ti perdi quella precedente»). Un messaggio scritto mentre la chat lavora entra nello stesso turno: la risposta di prima slittava in fondo,
fusa con l'ultima (16 volte su 23 dal 28/12). «Ha la sua risposta» = nel testo c'è, fra «», un pezzo del messaggio: così la vede anche lui.
Non è un hook: lo usano turno-breve.py (all'arrivo), tools/fine-turno.py (prima del messaggio), domande-chiare.py (a fine turno).
Limite: una foto senza parole non si può citare, quindi non conta. Prova: python3 -I tools/test-risposte-dovute.py"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # con -I la cartella dell'hook non c'è
import mittente  # noqa: E402
from fondo_registro import righe_dal_fondo  # noqa: E402

CENNI = {'ok', 'si', 'sì', 'grazie', 'via', 'vai', 'continua', 'perfetto', 'bene', 'va', 'avanti', 'pure', 'ottimo', 'certo'}


def parole(testo):
    return re.findall(r'\w+', str(testo or '').lower())


def voce(riga):
    """→ le parole di Mario in una riga del registro, '' se non è sua o è solo un cenno («ok, vai»)."""
    if '"tool_result"' in riga or '"user"' not in riga and 'queued_command' not in riga:
        return ''
    try:
        testo = mittente.voce_di_mario(json.loads(riga))
    except ValueError:  # riga tagliata
        return ''
    return '' if testo.startswith(('[AVVIO]', '⏰')) or set(parole(testo)) <= CENNI else testo


def apre(riga):
    """Questa riga apre un turno? (un messaggio vero o un avviso della macchina; non un esito di strumento né il riassunto)"""
    if '"user"' not in riga or '"tool_result"' in riga:
        return False
    try:
        d = json.loads(riga)
    except ValueError:
        return False
    return d.get('type') == 'user' and not any(d.get(k) for k in ('isMeta', 'isSidechain', 'isCompactSummary'))


def del_turno(registro):
    """→ (messaggi di Mario nel turno in corso, dal primo; testi scritti dalla chat nel turno)."""
    suoi, miei = [], []
    for riga in righe_dal_fondo(registro):
        testo = voce(riga)
        if testo and testo not in suoi:
            suoi.append(testo)
        if '"assistant"' in riga and '"text"' in riga:
            try:
                d = json.loads(riga)
                if d.get('type') == 'assistant' and not d.get('isSidechain'):
                    miei.append(mittente.testo_di((d.get('message') or {}).get('content')))
            except ValueError:
                pass
        if apre(riga):
            break
    return suoi[::-1], '\n'.join(miei[::-1])


def scoperti(suoi, testo):
    """→ i messaggi che nel testo non hanno, fra «», un loro pezzo: 4 parole di fila (3 se sono 4 o 5, tutte se meno)."""
    citati = [' %s ' % ' '.join(parole(c)) for c in re.findall(r'«([^«»]+)»', testo or '')]

    def coperto(m):
        p = parole(m)
        n = 4 if len(p) > 5 else min(3, len(p))
        return any(f" {' '.join(p[i:i + n])} " in c for i in range(len(p) - n + 1) for c in citati)
    return [m for m in suoi if not coperto(m)]


def inizio(messaggio, quante=7):
    """→ «le prime parole…», pronte da copiare."""
    p = messaggio.split()
    return '«%s%s»' % (' '.join(p[:quante]).replace('«', '').replace('»', ''), '…' if len(p) > quante else '')


def elenco(messaggi):
    return ' · '.join(inizio(m) for m in messaggi)
