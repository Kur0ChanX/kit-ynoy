#!/usr/bin/env python3
"""Prova di .claude/hooks/risposte_dovute.py e dei suoi agganci (C35): il caso vero del 02/01, tre domande in un turno e due risposte.
Uso: python3 -I tools/test-risposte-dovute.py"""
import json
import os
import subprocess
import sys
import tempfile

QUI = os.path.dirname(os.path.abspath(__file__))
HOOK = os.path.join(QUI, '..', '.claude', 'hooks')
n = 0


def ok(nome, cond, extra=''):
    global n
    if not cond:
        print('ROSSA:', nome, '·', str(extra)[:400])
        sys.exit(1)
    n += 1


Q1 = 'Poi alcune cose non so se farle fare a Opus 5.6 o a Fable, per un check completo in tutta un\'applicazione.'
Q2 = 'Cioè vorrei semplicemente che tutto il pensiero lo facesse Fable, e le correzioni con Opus. Che dici?'
Q3 = 'cosa significa?'
apre = lambda t, chi='human': {'type': 'user', 'origin': {'kind': chi}, 'message': {'content': t}}  # noqa: E731
coda = lambda t, chi='human': {'type': 'attachment', 'attachment': {'type': 'queued_command', 'prompt': t, 'origin': {'kind': chi}}}  # noqa: E731
mio = lambda t: {'type': 'assistant', 'message': {'model': 'claude-opus-5-6', 'content': [{'type': 'text', 'text': t}]}}  # noqa: E731
VECCHIO = [apre('una domanda del turno di prima, già chiusa'), mio('fatto')]
TRE = VECCHIO + [apre(Q1), mio('Ho capito: cerco i confronti.'), coda(Q2), coda('<task-notification>giro finito bene oggi</task-notification>', 'task-notification'), coda(Q3)]
PERSO = 'Ho capito due cose. L\'avviso vuol dire questo. Su «Cioè vorrei semplicemente che tutto»: sì.'
TUTTE = 'Su «Poi alcune cose non so…»: Opus. Su «Cioè vorrei semplicemente che tutto…»: sì. Su «cosa significa?»: un rifiuto.'

with tempfile.TemporaryDirectory() as d:
    reg = os.path.join(d, 'r.jsonl')
    amb = dict(os.environ, CLAUDE_PROJECT_DIR=d, TURNO_TMP=d)
    subprocess.run(['git', 'init', '-q', d], check=True)

    def scrivi(voci):
        with open(reg, 'w', encoding='utf-8') as f:
            f.write('\n'.join(json.dumps(v, ensure_ascii=False) for v in voci) + '\n')

    def lancia(nome, dati, *a):
        r = subprocess.run([sys.executable, '-I', os.path.join(HOOK, nome), *a], input=json.dumps(dict(dati, transcript_path=reg, session_id='s', cwd=d)),
                           capture_output=True, text=True, env=amb, cwd=d)
        return r.returncode, r.stdout + r.stderr

    def fine(testo, **altro):
        return lancia('domande-chiare.py', dict(altro, last_assistant_message=testo))

    # fine turno
    scrivi(TRE)
    c, out = fine(PERSO)
    ok('tre domande, due risposte: fermo, nomina quelle che mancano e solo quelle', c == 2 and 'Poi alcune cose non so' in out and 'cosa significa?' in out
       and 'Cioè vorrei' not in out and '3 messaggi' in out, out)
    ok('tutte citate: passa', 'Risposta persa' not in fine(TUTTE)[1])
    ok('secondo giro: non ferma ancora', 'Risposta persa' not in fine(PERSO, stop_hook_active=True)[1])
    ok('parole sue senza «»: non basta', c == 2 and 'Poi alcune' in fine(TUTTE.replace('«', '').replace('»', ''))[1])
    amb['DOMANDA_SOLA'] = '1'  # tools/domanda.py prova la domanda da sola: non è il messaggio finale (02/01, MC536 mai nata)
    ok('domanda provata da sola: nessuna risposta persa', 'Risposta persa' not in fine('❓ DOMANDE\nDOMANDA\n📌 Di cosa parliamo: una prova.')[1])
    del amb['DOMANDA_SOLA']
    ok('messaggio intero, subito dopo: ferma ancora', 'Risposta persa' in fine(PERSO)[1])
    scrivi(VECCHIO + [apre(Q1)])
    ok('un messaggio solo: muto', 'Risposta persa' not in fine('Opus.')[1])
    scrivi(VECCHIO + [apre(Q1), coda('ok vai'), coda('<task-notification>giro finito bene oggi</task-notification>', 'task-notification')])
    ok('un cenno e un avviso della macchina: muto', 'Risposta persa' not in fine('Opus.')[1])
    scrivi(VECCHIO + [apre('<task-notification>sveglia</task-notification>', 'task-notification'), coda(Q2), coda(Q3)])
    ok('turno aperto dalla macchina: contano i due di Mario', '2 messaggi' in fine('Fatto.')[1])
    # all'arrivo
    scrivi(TRE[:4])
    ok('nessun messaggio in coda: muto', 'C35' not in lancia('risposte_dovute.py', {}, 'arrivo')[1])
    scrivi(TRE[:5])
    out = lancia('risposte_dovute.py', {}, 'arrivo')[1]
    ok('arriva la seconda: chiede subito la risposta alla prima', 'Poi alcune cose non so' in out and 'Cioè vorrei' not in out, out)
    ok('detto una volta', 'C35' not in lancia('risposte_dovute.py', {}, 'arrivo')[1])
    scrivi(TRE[:4] + [mio('Su «Poi alcune cose non so…»: Opus.')] + TRE[4:5])
    os.remove(os.path.join(d, 'risposte-dovute-s.txt'))
    ok('alla prima ho già risposto: muto', 'C35' not in lancia('risposte_dovute.py', {}, 'arrivo')[1])
    # prima del messaggio
    scrivi(TRE)
    r = subprocess.run([sys.executable, '-I', os.path.join(QUI, 'fine-turno.py'), '--registro', reg, '--progetto', d], capture_output=True, text=True, env=amb, cwd=d)
    ok('fine-turno elenca le tre domande in ordine', 'RISPOSTE DOVUTE' in r.stdout and r.stdout.index('Poi alcune') < r.stdout.index('Cioè vorrei') < r.stdout.index('cosa significa'), r.stdout + r.stderr)
print(f'OK: {n} controlli')
