#!/usr/bin/env python3
"""Modo «da solo» (C9, B14 = 2, Mario 14/12 16:10): con «continua da solo» lavoro senza aspettare un suo «vai avanti».

Dal 22/12 parte anche SENZA ordine (C16, Mario 01:42 «deve essere autonomo a capire cosa ha da fare»): se nel piano di
lavoro (tools/richieste.py prossima) c'è una voce di questa chat che si può fare senza di lui, il modo si accende da solo
per ORE_BASE ore dal suo ultimo messaggio, e la ripartenza nomina quella voce. «ferma» lo tiene spento fino a un ordine
o per ORE_BASE ore.

Come continuo (Mario 02/01, pulizia del kit): finito un pezzo scrivo a Mario una riga e chiudo; se nel piano c'è altro lavoro libero lo Stop
mi rimanda al lavoro nello stesso turno. Fino al Kit 152 servivano una sveglia (`send_later`) a ogni pezzo e un turno nuovo: 78 righe per
metterla, contarla, leggerla, cancellarla. I messaggi di Mario entrano anche a turno aperto. Limite della piattaforma (guida hook, 02/01):
8 richiami dello Stop di fila senza uno strumento in mezzo; con gli strumenti il conto riparte.

Due modi, memoria PER SESSIONE in <git>/.git/da-solo/<session_id>.json:
  prompt (UserPromptSubmit): legge il messaggio di Mario:
      ORDINE  «continua da solo», «vai avanti», «fai un altro po'», «ti fermi alle 14», «devi andare avanti» → acceso
      FERMA   «ferma», «fermati», «pausa», «aspetta», «basta» (da solo, non «…, e basta, …»: E714), «stop», «non continuare» → spento
      DOMANDA una frase con «?», o corta (fino a 7 parole) che inizia con cosa/dove/…  → resta com'è (Mario 19/12:
              rispondo e continuo; prima del 19/12 spegneva). Un ordine vince sulla domanda: «si può … fai uno
              studio … vai avanti da solo» e «continua da solo, riesci a finire entro le 14?» = acceso (fino alle 14).
      il resto (richiesta nuova, risposta a una scelta, «ok», aggiunte)               → resta com'è (B14 = 2)
      Conta l'ULTIMO comando del messaggio: «pausa pranzo, continua da solo» = acceso.
      Acceso: una riga con l'ora di fine, solo quando cambia (`cosa_dire`).
  stop (Stop): chiede a `decidi` e, se c'è ancora da fare, rimanda al lavoro.

UN POSTO SOLO (C24-zj, 24/12): `decidi` dice se finito il turno la chat riparte o aspetta Mario, e lo chiedono tutti: lo Stop,
tools/fine-turno.py PRIMA del messaggio (titolo, domande in fondo), domande-chiare.py, nota-turno.py e titolo-giallo.py. Prima ognuno
aveva i suoi criteri e lo Stop leggeva le PAROLE del messaggio: la chat doveva scrivere a Mario, dopo il finale, frasi che servivano
solo al programma. Adesso contano i fatti: lavori in sottofondo, piano, una domanda NUOVA nel messaggio.
      LAVORA   la risveglia qualcosa: un aiutante, un comando in sottofondo con altro da fare, un promemoria entro un'ora
      CONTINUA c'è una voce libera: si prosegue nello stesso turno. Se dall'ultimo richiamo non ha usato nemmeno uno strumento, si ferma
      CERCA    ordine di Mario e nel piano niente di libero: prima di fermarsi cerca altro (Mario 20/12: «Si ferma dopo che ha fatto
               l'ultimo suo compitino, … non ragiona da solo in quello che manca»). Non ce n'è: `fine-turno.py --cercato "…"`, detto al
               programma e non a lui; vale finché Mario non chiede altro (una domanda o un «grazie» no) o nel piano entra una voce libera
      FERMA    aspetta Mario: ha una domanda nuova (❓ DOMANDE o 🛑; Mario 21/12) e niente da fare senza la risposta (22/12), ha cercato,
               oppure il modo è spento o al tetto
      👉 DA FARE TU, domande riproposte «🔁», 🔎 DA PROVARE e ⚠️ ATTENZIONE non fermano: restano in sospeso.
      Tetto: MAX_GIRI richiami di fila senza un messaggio di Mario; scadenza (ora detta, al massimo ORE_MAX ore
      dopo l'ultimo messaggio di Mario; senza ora ORE_BASE). Lì lo Stop chiede UNA volta di dirlo a Mario con una notifica: il
      modo non si ferma mai in silenzio (20/12).
      Legge anche i messaggi di Mario arrivati a metà turno (in coda), una volta sola ciascuno.
Messaggi degli aiutanti (agent_id) e testi di sistema: ignorati. Secondo giro (`stop_hook_active`) e qualunque errore:
silenzio, uscita 0. «Si ferma …», «fermati solo per …», «aspetta però X prima di Y» non spengono (prova del 20/12).
Ora finta per le prove: variabile DA_SOLO_ORA (ISO). Prova: python3 -I tools/test-da-solo.py
Storia: prototipo e 81 casi veri in archivio/C9/rapporti/16-*; la sveglia tolta: archivio/C25/esame-0102-testi/LEGGIMI.md.
"""
import datetime as D, json, os, re, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # con -I la cartella dell'hook non c'è
sys.dont_write_bytecode = True  # niente __pycache__ nel progetto: due chat lo salverebbero in due modi
try:
    import messaggio
    import mittente
except ImportError:  # kit installato a metà: il guasto si vede dentro main, che lo scrive e lascia passare
    messaggio = mittente = None

# B364 «1» (Mario 21/12 08:48): «Tetto lungo: 12 ore e 30 ripartenze (oggi richiami), poi la notifica» (prima 4 ore, al massimo 8, e 10)
ORE_BASE = 12     # senza ora detta: 12 ore dall'ordine
ORE_MAX = 12      # anche con un'ora detta, mai più di 12 ore dall'ultimo messaggio di Mario
MAX_GIRI = 30     # richiami di fila senza un messaggio di Mario
ORE_SFONDO = 4    # un lavoro in sottofondo aperto da più di 4 ore senza notifica non conta più (prima era ORE_BASE)
SEGNO = "Modo «da solo»"

I = re.I
APRI = r"(?:(?:ok|okay|sì|si|poi|e|ed|allora|bene|perfetto|dai|ora|adesso|no|vai|anzi|\d+)[\s,.!:]+)*"
# 20/12 («Si ferma dopo che ha fatto…», «Si ferma e basta»): «si» senza accento e senza punteggiatura è il «si» di «si
# ferma» (descrive), non un «sì»: per fermare vuole la virgola («si, ferma»).
APRI_F = APRI.replace("sì|si|", "sì|si(?=[,.!:])|")
ORDINI = [
    re.compile(r"\bvai\s+avanti\b", I),
    re.compile(r"^\s*" + APRI + r"(?:continua|continuiamo|prosegui|procedi)\b", I),
    re.compile(r"\b(?:vai|lavora|fai|continua|prosegui|procedi)\b[^.?!\n]{0,60}\bda\s+sol[oa]\b", I),
    re.compile(r"\bfai\s+(?:un\s+)?altro\s+po", I),
    re.compile(r"\bnon\s+(?:ti\s+fermare|fermarti)\b", I),
    re.compile(r"\b(?:avanti|vai)\s+tu\b", I),
    # E714 (Mario 18/12: «Devi andare avanti da solo e ti devi fermare solo se c'è una domanda»; «tu vai avanti da solo e ti
    # fermi solo per le domande»): «devi/puoi andare avanti» e «ti fermi solo per/se/quando» vogliono dire «vai avanti»
    re.compile(r"\b(?:devi|puoi|dovete|potete)\s+andare\s+avanti\b", I),
    re.compile(r"\bti\s+fermi\s+solo\s+(?:per|se|quando)\b", I),
    re.compile(r"\bfermati\s+(?:solo|soltanto)\s+(?:per|se|quando|in\s+caso)\b", I),  # 20/12, come E714
]
# «se vai avanti…», «non vai avanti», e le parole riportate: «devo sempre dirti vai avanti, …?»
NON_ORDINE = re.compile(r"\b(?:se|non|quando|perché|dire|dirti|dico|detto|scrivo|scrivere|scriverti)\s+(?:\w+\s+){0,2}$", I)
ORA_FINE = re.compile(r"\b(?:fino\s+(?:alle|al\b[^.?!\n]{0,25}?\bdelle)|ti\s+fermi\s+alle|fermati\s+alle|smetti\s+alle)"
                      r"\s*(\d{1,2})(?:[:.](\d{2}))?", I)
ORA_ENTRO = re.compile(r"\bentro\s+le\s*(\d{1,2})(?:[:.](\d{2}))?", I)  # ora di fine solo se c'è già un ordine
FERMI = [
    re.compile(r"^\s*" + APRI_F + r"(?:fermati|stop|pausa|alt|stai\s+fermo)\b(?!\s+(?:solo|soltanto)\b)", I),
    # «ferma», «fermo», «aspetta» fermano solo in un pezzo corto («aspetta un attimo che guardo»); «aspetta però il giro
    # delle prove prima di unire», dopo un ordine, è una condizione (20/12)
    re.compile(r"^\s*" + APRI_F + r"(?:ferma|fermo|aspetta(?:mi)?)\b(?=(?:\s+[^\s,]+){0,5}\s*[.!]*\s*$)", I),
    # E714: «basta» ferma solo come frase a sé («basta», «ok basta», «basta così»); «…, e basta, e poi continuiamo» = «tutto qui»
    re.compile(r"^\s*(?:(?:ok|okay|sì|si|allora|dai|ora|adesso|no|anzi)[\s,.!:]+)*basta(?:\s+così)?(?:\s+grazie)?\s*[.!]*\s*$", I),
    re.compile(r"(?<!non )\bfermati\b(?!\s+(?:alle|solo|soltanto)\b)", I),
    # «cambio account» (skill `cambio-account`): questa chat si chiude (C19 G2-11)
    re.compile(r"^\s*" + APRI_F + r"(?:cambio|cambia|cambiamo)\s+account\b(?=(?:\s+[^\s,?]+){0,5}\s*[.!]*\s*$)", I),
    re.compile(r"\bnon\s+(?:continuare|andare\s+avanti|proseguire|ripartire)\b", I),
]
# senza «?»: solo parole che chiedono sempre («perché», «come», «quando» possono anche spiegare)
CHIEDE = re.compile(r"^\s*(?:ma\s+)?(?:cosa|che\s+cosa|come\s+mai|dove|quale|quali|quanto|quanti|pensi\s+che|si\s+può|"
                    r"è\s+vero)\b", I)
# Senza «?» è una domanda solo una frase corta («cosa ci manca»). Misura del 14/12 su 98 messaggi veri di Mario: le 17
# domande vere hanno tutte il «?»; l'unica frase presa per domanda senza «?» era un ordine di 26 parole (18:35).
CORTA = 7
RISPOSTA = re.compile(r"^\s*(?:risposta\s+)?(?:[A-Z]{1,2}\d+\s*[:.]?\s*)?\d+\b|^\s*📮", I)
SALUTO = re.compile(r"^\W*(?:ok|okay|grazie|ok grazie|fatto|fatto salvato|sì|si|no|va bene|perfetto|bene)\W*$", I)


# Dal 21/12 ferma solo il blocco ❓ DOMANDE dell'ultimo messaggio, intestazione a inizio riga (aspetta_mario); 👉 DA FARE TU resta in
# sospeso e il modo va avanti.
PROMEMORIA = "mcp__claude-code-remote__send_later"
PROMEMORIA_VIA = "mcp__claude-code-remote__delete_trigger"
# C24-zt, C24-yr: la piattaforma lo rifiuta (chat nata da troppe chat in fila) o lo salva e non lo fa partire: non risveglia nessuno
RIFIUTO = re.compile(r"lineage[ _]depth|wake_warning.{0,60}won.t run", re.I)
CONTINUI = "rispondi a Mario e continui"
SFONDO_NOMI = ("Workflow", "Monitor")
AIUTANTI = ("Agent", "Task")
FINITO = re.compile(r"<status>\s*(?:completed|failed|killed|stopped|cancell?ed|error)", I)


def adesso():
    o = os.environ.get("DA_SOLO_ORA")
    return D.datetime.fromisoformat(o.replace("Z", "+00:00")) if o else D.datetime.now(D.timezone.utc)


# ---------------------------------------------------------------- classifica il messaggio di Mario
def frasi(testo):
    """(frase, è_domanda) in ordine; una frase finisce con . ! ? ; o a capo."""
    out = []
    for m in re.finditer(r"[^.!?;\n]+[.!?;]*", testo):
        f = m.group(0)
        if f.strip(" .!;,"):
            out.append((f, "?" in f or (bool(CHIEDE.search(f)) and len(f.split()) <= CORTA)))
    return out


# 31/12: ordini e fermate valgono solo nelle parole di Mario, non in un testo che incolla (le Preferenze dicono «fermati» tre volte)
INCOLLATO = re.compile(r"<pasted_content\b[^>]*>.*?</pasted_content\b[^>]*>", re.S)


def classifica(testo):
    """('ORDINE', fine|None) · ('FERMA',) · ('DOMANDA',) · ('NEUTRO',) · ('IGNORA',)"""
    t = (testo or "").strip()
    if not mittente.di_mario(t):
        return ("IGNORA", None)
    t = INCOLLATO.sub("\n", t).strip()
    ultimo, pos, base = None, -1, 0
    domanda = False
    for f, chiede in frasi(t):
        domanda |= chiede
        if not chiede or "?" in f:
            for pezzo_m in re.finditer(r"[^,]+", f):  # anche dopo una virgola il comando è «a inizio frase»
                pezzo, p0 = pezzo_m.group(0), base + pezzo_m.start()
                if "?" in pezzo:
                    continue  # la domanda è il pezzo col «?»: un ordine prima della virgola resta un ordine
                for r in ORDINI:
                    for m in r.finditer(pezzo):
                        if not NON_ORDINE.search(pezzo[:m.start()]) and p0 + m.start() >= pos:
                            ultimo, pos = "ORDINE", p0 + m.start()
                m = ORA_FINE.search(pezzo)
                if m and int(m[1]) < 24 and p0 + m.start() >= pos:
                    ultimo, pos = "ORDINE", p0 + m.start()
                for r in FERMI:
                    for m in r.finditer(pezzo):
                        if p0 + m.start() > pos or (ultimo != "ORDINE" and p0 + m.start() >= pos):
                            if not ORA_FINE.match(pezzo[m.start():]):
                                ultimo, pos = "FERMA", p0 + m.start()
        base += len(f)
    if ultimo == "ORDINE":
        m = ORA_FINE.search(t) or ORA_ENTRO.search(t)
        return ("ORDINE", (int(m[1]), int(m[2] or 0)) if m and int(m[1]) < 24 and int(m[2] or 0) < 60 else None)
    if ultimo == "FERMA":
        return ("FERMA", None)
    if RISPOSTA.search(t) or SALUTO.search(t):
        return ("NEUTRO", None)
    if domanda:
        return ("DOMANDA", None)
    return ("NEUTRO", None)  # richiesta nuova o aggiunta: B14 = 2, il modo resta com'è


# ---------------------------------------------------------------- memoria per sessione
def cartella(cwd):
    d = os.path.abspath(cwd or ".")
    while True:
        if os.path.isdir(os.path.join(d, ".git")):
            return os.path.join(d, ".git", "da-solo")
        su = os.path.dirname(d)
        if su == d:
            return None
        d = su


def file_memoria(dati):
    sid = re.sub(r"[^\w-]", "", str(dati.get("session_id") or ""))[:80]
    c = cartella(dati.get("cwd"))
    return os.path.join(c, sid + ".json") if sid and c else None


def leggi(f):
    try:
        with open(f, encoding="utf-8") as h:
            return json.load(h)
    except Exception:
        return {}


def memoria(dati, f, segna=True):
    """La memoria del modo; se il contenitore è nuovo e non c'è più, rifatta dal registro della chat (C21, giro del kit 23/12: di
    notte il contenitore moriva e, riaperto, il modo era spento senza una parola)."""
    if os.path.exists(f) or str(dati.get("session_id")) not in os.path.basename(str(dati.get("transcript_path"))):
        return leggi(f)  # il registro di un'altra sessione non conta: ogni chat ha il suo ordine
    try:
        s = dal_registro(dati["transcript_path"], adesso(), "prompt" in dati)
        if s:
            if not s.get("attivo"):
                dal_piano(s, voce_del_piano(dati), adesso())
            if segna:
                scrivi(f, s)
        return s
    except Exception:
        return {}  # senza registro è una chat che comincia adesso


def dal_registro(percorso, ora, comincia):
    """Le ultime 24 ore della chat rilette in fila: i messaggi di Mario, e se una mia domanda lo aspetta.
    comincia = un turno comincia adesso: l'ultimo del registro è finito, anche se il messaggio nuovo non c'è ancora scritto."""
    s, testi = {}, []
    da = (ora - D.timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M")

    def finito(s):
        return dict(s, in_attesa=True) if s and testi and aspetta_mario(testi) else s
    with open(percorso, encoding="utf-8", errors="replace") as h:
        for r in h:
            q = re.search(r'"timestamp": ?"(\d{4}-\d\d-\d\dT\d\d:\d\d)', r[-400:]) or re.search(r'"timestamp": ?"(\d{4}-\d\d-\d\dT\d\d:\d\d)', r)
            if not q or q[1] < da or not ('"user"' in r or '"assistant"' in r or "queued_command" in r):
                continue
            d = jl(r)
            quando, a = data(d.get("timestamp")) or ora, d.get("attachment") or {}
            if d.get("isSidechain"):
                continue
            if a.get("type") == "queued_command":
                if (a.get("origin") or {}).get("kind") == "human":
                    s, testi = applica(s, testo_di(a.get("prompt")), quando), []
                continue
            tipo = inizio_turno(d)
            if tipo:  # il turno di prima è finito: adesso si sa com'è andato
                s, testi = finito(s), []
                if tipo == "mario":
                    s = applica(s, testo_di(d["message"].get("content")).strip() or "ok", quando)
            elif d.get("type") == "assistant":
                testi += [x["text"] for x in d.get("message", {}).get("content", []) if x.get("type") == "text" and x.get("text", "").strip()]
    return finito(s) if comincia else s


def scrivi(f, s):
    os.makedirs(os.path.dirname(f), exist_ok=True)
    tmp = f + ".tmp"
    with open(tmp, "w", encoding="utf-8") as h:
        json.dump(s, h, ensure_ascii=False)
    os.replace(tmp, f)  # mai un file a metà


def scadenza(fine, ora):
    tetto = ora + D.timedelta(hours=ORE_MAX)
    if not fine:
        return ora + D.timedelta(hours=ORE_BASE)
    from zoneinfo import ZoneInfo
    roma = ora.astimezone(ZoneInfo("Europe/Rome"))
    f = roma.replace(hour=fine[0], minute=fine[1], second=0, microsecond=0)
    if f <= roma:
        f += D.timedelta(days=1)
    return min(f.astimezone(D.timezone.utc), tetto)


def voce_del_piano(dati):
    """La prima voce del piano che questa chat può fare senza Mario («22/12 · «…» · in coda»); '' = nessuna libera, None = non si sa."""
    c = cartella(dati.get("cwd"))
    radice = os.path.dirname(os.path.dirname(c)) if c else ""
    if not os.path.isdir(os.path.join(radice, "docs", "richieste")):
        return None
    programma = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools", "richieste.py")
    try:
        r = subprocess.run([sys.executable, "-I", programma, "--progetto", radice, "prossima"], capture_output=True, text=True, timeout=15)
        return r.stdout.strip() if r.returncode == 0 else None
    except Exception:
        return None


def chi_lo_vuole(s):
    """Perché il modo è acceso: il piano di lavoro, o l'ordine di Mario con le sue parole."""
    return f"dal piano di lavoro: {ORE_BASE} ore dall'ultimo messaggio di Mario" if s.get("dal_piano") else f"Mario: «{s.get('frase', '')[:50]}»"


def dal_piano(s, voce, ora):
    """Accende il modo se c'è una voce libera e Mario non l'ha fermato; vale ORE_BASE ore dal suo ultimo messaggio."""
    mario, ferma = data(s.get("ultimo_mario")), data(s.get("ferma_il"))
    if not voce or s.get("attivo") or not mario or (ferma and mario < ferma + D.timedelta(hours=ORE_BASE)):
        return
    if s.get("spento") == "tetto" and s.get("tetto_detto"):
        return
    s.update(attivo=True, fino=(mario + D.timedelta(hours=ORE_BASE)).isoformat(), frase="piano di lavoro", dal_piano=True)


def applica(s, testo, ora):
    tipo, fine = classifica(testo)
    if tipo == "IGNORA":
        return s
    # Mario ha scritto: niente più attesa. La ricerca di altro lavoro fatta PRIMA vale ancora solo se non ha chiesto niente di nuovo
    s = dict(s, giri=0, ultimo_mario=ora.isoformat(), visto=ora.isoformat(), in_attesa=False, tetto_detto=False)
    grazie = "grazie" in testo.lower() and len(testo.split()) <= 3
    if (data(s.get("cercato")) or MAI) <= ora and not (tipo == "DOMANDA" or tipo == "NEUTRO" and grazie):
        s.pop("cercato", None)
    if s.get("attivo") and data(s.get("fino")) and not acceso(s, ora):
        s.update(attivo=False, spento="tetto")  # scaduto per l'ora: l'avviso a Mario c'è già stato (20/12)
    if tipo == "ORDINE":
        s.update(attivo=True, fino=scadenza(fine, ora).isoformat(), frase=testo.strip()[:80], dal_piano=False, ferma_il=None)
    elif tipo == "FERMA":
        s.update(attivo=False, spento=tipo, frase=testo.strip()[:80], ferma_il=ora.isoformat())
    elif s.get("attivo") and s.get("dal_piano"):  # acceso dal piano: le ore ripartono da ogni suo messaggio
        s["fino"] = scadenza(None, ora).isoformat()
    # DOMANDA (Mario 19/12): il modo resta com'è, come una richiesta nuova; rispondo e continuo
    return s


def data(x):
    try:
        return D.datetime.fromisoformat(str(x).replace("Z", "+00:00"))
    except Exception:
        return None


def fine_modo(s):
    return min(data(s["fino"]), data(s.get("ultimo_mario") or s["fino"]) + D.timedelta(hours=ORE_MAX))


def ora_roma(t):
    from zoneinfo import ZoneInfo
    return t.astimezone(ZoneInfo("Europe/Rome")).strftime("%H:%M")


def acceso(s, ora):
    return bool(s.get("attivo")) and data(s.get("fino")) is not None and ora < fine_modo(s) \
        and s.get("giri", 0) < MAX_GIRI


def acceso_ora(dati):
    """Il modo è acceso adesso in questa chat? Lo chiedono spreco-token.py, domande-chiare.py e tools/fine-turno.py."""
    f = file_memoria(dati)
    return bool(f) and acceso(memoria(dati, f), adesso())


def riassunta(dati, s):
    """→ (la chat si è riassunta dopo l'ultima nota?, fin dove arriva adesso il registro). Legge solo la parte nuova."""
    try:
        with open(dati["transcript_path"], "rb") as h:
            fine = h.seek(0, 2)
            h.seek(min(s.get("registro") or fine, fine))
            return b'"compact_boundary"' in h.read(), fine
    except (KeyError, OSError, TypeError):
        return False, None


def cosa_dire(s, n, ora, riassunto):
    """C25 (B453, 24/12): la nota esce solo quando cambia qualcosa. s = memoria di prima, n = di adesso. → (quale nota, cosa sa la chat):
    «acceso» acceso, ora di fine spostata da Mario, prima volta dopo un riassunto · «spento» · '' niente di nuovo. `detto` = [fine]
    dell'ultima nota."""
    detto = (s.get("detto") or [])[:1]
    if n.get("in_attesa"):
        return "", detto
    if not acceso(n, ora):
        return "spento" if detto else "", []
    stato = ["piano" if n.get("dal_piano") else n["fino"]]
    return "acceso" if riassunto or detto != stato else "", stato


def solo_codice(dati):
    """Mario ha scritto solo il codice di una domanda («B400»): la chat gliela rifà, dal testo già
    scritto (domanda_codice.py). True = messaggio già servito: il modo «da solo» non lo conta."""
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # con -I la cartella dell'hook non c'è
        import domanda_codice
        r = domanda_codice.risposta(dati, os.environ.get("CLAUDE_PROJECT_DIR") or dati.get("cwd") or os.getcwd())
    except Exception:
        return False  # nel dubbio il messaggio arriva alla chat, come sempre
    if r:
        r["hookSpecificOutput"]["additionalContext"] += ancora_acceso(dati)
        print(json.dumps(r, ensure_ascii=False))
    return bool(r)


def ancora_acceso(dati):
    """Una domanda rifatta o la lista «aperte» non fermano chi stava lavorando da solo."""
    f = file_memoria(dati)
    s = memoria(dati, f) if f else None
    if s and acceso(s, adesso()) and not s.get("in_attesa") and voce_del_piano(dati) != "":
        return f"\n\n{SEGNO} acceso: {CONTINUI}."
    return ""


def cose_aperte(dati, quale):
    """La lista delle cose aperte e il controllo di chiusura (aperte.py, B426); '' = niente da dire."""
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import aperte
        return getattr(aperte, quale)(dati, os.environ.get("CLAUDE_PROJECT_DIR") or dati.get("cwd") or os.getcwd())
    except Exception:
        return ""  # nel dubbio il messaggio arriva alla chat, come sempre


def di(*testi):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": "\n\n".join(t for t in testi if t)}},
                     ensure_ascii=False))


def su_prompt(dati):
    if dati.get("agent_id"):  # brief di un aiutante: non sono parole di Mario
        return 0
    if len(str(dati.get("prompt", ""))) < 60 and solo_codice(dati):
        return 0
    if len(str(dati.get("prompt", ""))) < 60:
        lista = cose_aperte(dati, "risposta")
        if lista:
            di(lista + ancora_acceso(dati))
            return 0
    f = file_memoria(dati)
    if not f:
        return 0
    s, ora = memoria(dati, f), adesso()
    p = str(dati.get("prompt", ""))
    giorno = cose_aperte(dati, "del_giorno")
    n = applica(s, p if p.strip() else "ok", ora)  # foto sola: è Mario (difetto H)
    riassunto, registro = riassunta(dati, s)
    quale, detto = cosa_dire(s, n, ora, riassunto)
    if n is not s or quale:
        scrivi(f, dict(n, detto=detto, registro=registro))
    if quale == "spento":
        di(f"{SEGNO} spento ({'tetto o scadenza' if n.get('attivo') else n.get('spento') or 'tetto o scadenza'}).", giorno)
    elif quale:
        di(f"{SEGNO} acceso fino alle {ora_roma(fine_modo(n))} ({chi_lo_vuole(n)}): {CONTINUI}.", giorno)
    elif giorno:
        di(giorno)
    return 0


# ---------------------------------------------------------------- fine turno
def jl(r):
    try:
        return json.loads(r)
    except Exception:
        return {}


def testo_di(c):
    if isinstance(c, str):
        return c
    return " ".join(x.get("text", "") for x in c or [] if isinstance(x, dict) and x.get("type", "text") == "text")


def inizio_turno(d):
    """'mario', 'notifica' (fine di un lavoro in sottofondo, un promemoria, altre chat) o None."""
    if d.get("type") != "user" or d.get("isMeta") or d.get("isSidechain") or d.get("isCompactSummary"):
        return None
    c = d.get("message", {}).get("content")
    if isinstance(c, list) and any(isinstance(x, dict) and x.get("type") == "tool_result" for x in c):
        return None
    t = testo_di(c)
    if not t.strip():  # foto sola di Mario (difetto H)
        immagine = isinstance(c, list) and any(isinstance(x, dict) and x.get("type") == "image" for x in c)
        return "mario" if immagine or (d.get("origin") or {}).get("kind") == "human" else None
    if t.lstrip().startswith("<task-notification>"):
        return "notifica"
    return "mario" if classifica(t)[0] != "IGNORA" else None


def turno(percorso):
    """Le righe del turno in corso, compresa quella d'inizio."""
    righe = []
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # con -I la cartella dell'hook non c'è
    from fondo_registro import righe_dal_fondo
    for r in righe_dal_fondo(percorso):
        righe.append(r)
        if '"user"' in r and inizio_turno(jl(r)):
            break
    return righe[::-1]


def aspetta_mario(testi):
    """Una ❓ DOMANDE nuova nell'ultimo messaggio (Mario 21/12) o una 🛑 nuova: la chat ha bisogno della sua risposta."""
    return any(map(messaggio.decisiva, testi)) or bool(testi) and messaggio.chiede(testi[-1], "domande")


def chiuso(c):
    return bool(FINITO.search(c))


NOME_SFONDO = re.compile(r"(?:running in background with ID|agentId):\s*([\w-]+)")


def id_finito(c):
    m = re.search(r"<tool-use-id>\s*([\w-]+)\s*</tool-use-id>", c)
    return m.group(1) if m and chiuso(c) else None


def suona(testo):
    """L'ora in cui suona un promemoria, dalla risposta di send_later (`other_reminders` sono gli altri)."""
    try:
        return data(json.loads(testo).get("fire_at"))
    except Exception:
        return None


def torna(s, ora, entro=None):
    """Un promemoria messo da questa chat deve ancora suonare (entro = solo se suona entro tante ore)?"""
    t = data(s.get("promemoria"))
    return bool(t) and t > ora and (entro is None or t < ora + D.timedelta(hours=entro))


def conta(dati, s, ora):
    """Legge il turno e aggiorna `s`: lavori in sottofondo aperti e promemoria. → (s, testi, l'ultimo strumento usato nel turno)."""
    righe = turno(dati["transcript_path"])
    aperti = dict(s.get("aperti") or {})  # lavori in sottofondo: id → ora del lancio (anche fra un turno e l'altro)
    nomi = dict(s.get("nomi") or {})  # nome del lavoro in sottofondo (lo usa TaskStop) → id del lancio
    lanci, finiti, promemoria = {}, set(), set()  # id del lancio → ora; id finiti; id dei promemoria chiesti adesso
    agenti = set(s.get("agenti") or [])  # i lanci che sono aiutanti
    testi, passo = [], ""
    for n, r in enumerate(righe):
        d = jl(r)
        if d.get("isSidechain"):
            continue
        quando = data(d.get("timestamp")) or ora
        if d.get("type") == "attachment" and d.get("attachment", {}).get("type") == "queued_command":
            a = d["attachment"]
            p = testo_di(a.get("prompt"))
            q = data(a.get("timestamp") or d.get("timestamp") or "")
            if (a.get("origin") or {}).get("kind") == "human" and q and q > (data(s.get("visto")) or MAI):
                s = applica(s, p, q)
                testi = []  # conta solo ciò che è scritto dopo il suo messaggio (difetto B)
            elif id_finito(p):
                finiti.add(id_finito(p))
        elif d.get("type") == "user":
            c = d.get("message", {}).get("content")
            t = testo_di(c)
            if id_finito(t):
                finiti.add(id_finito(t))
            for x in c if isinstance(c, list) else []:
                if not isinstance(x, dict) or x.get("type") != "tool_result":
                    continue
                tid = x.get("tool_use_id")
                if tid in promemoria and not x.get("is_error") and not RIFIUTO.search(testo_di(x.get("content"))):
                    suonano = [o for o in (data(s.get("promemoria")), suona(testo_di(x.get("content")))) if o and o > quando]
                    s["promemoria"] = min(suonano).isoformat() if suonano else None
                if tid in lanci and x.get("is_error"):  # lancio rifiutato: niente in sottofondo (difetto E)
                    lanci.pop(tid)
                    aperti.pop(tid, None)
                nome_suo = NOME_SFONDO.search(testo_di(x.get("content"))) if tid in lanci else None
                if nome_suo:
                    nomi[nome_suo[1]] = tid
        elif d.get("type") == "assistant":
            for x in d.get("message", {}).get("content", []):
                if x.get("type") == "text" and x.get("text", "").strip():
                    testi.append(x["text"])
                elif x.get("type") == "tool_use":
                    nome, inp, tid = x.get("name", ""), x.get("input") or {}, str(x.get("id") or f"r{n}")
                    passo = tid
                    if nome == PROMEMORIA:
                        promemoria.add(tid)
                    elif nome == PROMEMORIA_VIA:  # quale non importa: nel dubbio la chat non conta su di lui
                        s.pop("promemoria", None)
                    elif nome == "TaskStop":  # fermato da me: la notizia «finito» non arriva mai (22/12, contato aperto 4 ore)
                        finiti.add(nomi.get(str(inp.get("task_id") or inp.get("shell_id") or "")))
                    elif nome in SFONDO_NOMI or (nome in AIUTANTI and inp.get("run_in_background") is not False) \
                            or inp.get("run_in_background") is True:
                        lanci[tid] = quando.isoformat()
                        if nome in AIUTANTI:
                            agenti.add(tid)
    aperti.update(lanci)
    for tid in finiti:
        aperti.pop(tid, None)
    for tid in [k for k, v in aperti.items() if (data(v) or MAI) < ora - D.timedelta(hours=ORE_SFONDO)]:
        aperti.pop(tid)  # mai visto finire: dopo 4 ore non conta più
    s["agenti"] = sorted(t for t in agenti if t in aperti)  # C24-n: un aiutante finisce e sveglia la chat; un server acceso no
    s["aperti"], s["nomi"] = aperti, {k: v for k, v in nomi.items() if v in aperti}
    ultimo = str(dati.get("last_assistant_message") or "").strip()
    if ultimo and (not testi or testi[-1].strip() != ultimo):
        testi.append(ultimo)  # il registro può non avere ancora l'ultimo messaggio
    return s, testi, passo


LAVORA, CONTINUA, CERCA, FERMA = "lavora", "continua", "cerca", "ferma"


def stato(dati, s, ora, voce, testi):
    """Finito questo turno la chat va avanti da sola? L'UNICO criterio (vedi in testa al file); nel dubbio FERMA: una domanda in più,
    mai una persa. Un server acceso non finisce mai e un promemoria lontano non è lavoro: da soli non bastano (C24-n)."""
    motore = dati.get("background_tasks")
    motore = motore if isinstance(motore, list) else None
    if s.get("agenti") and motore != []:  # quando finisce la sveglia lui
        return LAVORA
    if not acceso(s, ora) or s.get("in_attesa") or testi and messaggio.opus(testi[-1]):
        return FERMA
    sfondo = bool(s.get("aperti") if motore is None else motore)
    if voce:  # Mario 22/12 20:01: «prima fa tutto quello che non c'è bisogno che rispondo io»
        return LAVORA if sfondo else CONTINUA
    if torna(s, ora, 1):
        return LAVORA
    basta = aspetta_mario(testi) or bool(s.get("cercato"))
    if voce is None and not basta:  # progetto senza piano: non si sa cosa manca, lo sa la chat
        return LAVORA if sfondo else CONTINUA
    return FERMA if basta or sfondo else CERCA


NIENTE = ("`python3 -I tools/fine-turno.py --cercato \"<dove hai guardato e perché resta solo lavoro di Mario>\"`: lo dici al programma, "
          "nel messaggio per lui non va scritto")
SENNO = "Se quella voce non si può fare adesso, scrivilo nel piano: `richieste.py riga … aspetta` (Mario) o `dopo` (un'altra voce), poi rilancia tools/fine-turno.py."


def decidi(dati, segna=True):
    """→ {stato, riparte, motivo (cosa manca, per la chat; '' = niente), finito (si ferma perché ha finito)}.
    `segna=False` guarda e non scrive: chi chiede prima del messaggio, o insieme allo Stop, riceve la stessa risposta dello Stop."""
    f = None if dati.get("agent_id") else file_memoria(dati)
    s, ora = memoria(dati, f, segna) if f else {}, adesso()
    prima = json.dumps(s, sort_keys=True)
    s, testi, passo = conta(dati, s, ora)
    voce = voce_del_piano(dati)
    dal_piano(s, voce, ora)
    if voce:
        s.pop("cercato", None)  # lavoro nuovo: finito quello, si cerca di nuovo
    finito = bool(s.get("cercato")) and acceso(s, ora) and not s.get("in_attesa")
    if voce == "" and s.get("dal_piano") and s.get("attivo"):  # acceso dal piano, finite le voci libere: si ferma
        finito = acceso(s, ora) and not s.get("in_attesa")
        s.update(attivo=False, spento="piano senza voci libere")
    dove = stato(dati, s, ora, voce, testi)
    secondo = bool(dati.get("stop_hook_active"))
    qui, detto = [passo, len(testi), secondo], s.get("rimandata") or []
    if dove in (CONTINUA, CERCA) and (segna or detto[:3] != qui):  # gli altri controlli dello stesso Stop leggono la risposta già data
        # da quando gliel'ho chiesto non ha fatto niente, o ha già cercato altro: si ferma davvero, mai un giro a vuoto (difetto A)
        if secondo and detto and (detto[0] == passo or dove == CERCA == detto[3]):
            dove = FERMA
        else:
            s["rimandata"], s["giri"] = qui + [dove], s.get("giri", 0) + 1
    chiede = aspetta_mario(testi)
    if dove == FERMA and acceso(s, ora) and (chiede or s.get("cercato")) and not torna(s, ora):
        s["in_attesa"] = True  # si riparte solo dopo un messaggio di Mario
    motivo = ""
    if dove == CONTINUA:
        motivo = (f"{SEGNO} acceso fino alle {ora_roma(fine_modo(s))} ({chi_lo_vuole(s)}), richiamo {s.get('giri', 0)} di {MAX_GIRI}: vai avanti "
                  f"adesso, nello stesso turno. Prima il pezzo già iniziato, poi {voce or 'quello che manca'}. A Mario intanto una riga su "
                  f"cosa è finito, o la risposta alla sua domanda; il resoconto intero quando ti fermi davvero. "
                  + ("La domanda va PER ULTIMA (Mario 22/12): resta scritta in «Aspetta Mario» e gliela fai quando il lavoro libero è finito. "
                     if chiede else "") + (SENNO if voce else f"Se senza di lui non resta niente da fare: {NIENTE}."))
    elif dove == CERCA:
        motivo = (f"{SEGNO}: nel piano non vedo altro lavoro libero. Un pezzo a metà si finisce; poi, prima di fermarti, cerca altro lavoro da fare senza Mario (20/12: «non "
                  f"ragiona da solo in quello che manca»): passi aperti dei lavori, docs/DA-FARE.md, buchi, conflitti, "
                  f"prove mancanti. Trovato: scrivilo nel piano e vai avanti. Funzioni nuove e migliorie: le proponi, non le fai. Niente: {NIENTE}. Se il messaggio è già scritto, chiudi con UNA riga senza ripeterlo.")
    elif (dove == FERMA and s.get("attivo") and (not secondo or s.get("rimandata")) and not s.get("tetto_detto") and data(s.get("fino"))
            and not acceso(s, ora)
            and (s.get("giri", 0) >= MAX_GIRI or fine_modo(s) > ora - D.timedelta(hours=1))):
        s["tetto_detto"] = True  # Mario 20/12: «mi ritrovo sempre la chat ferma … senza un motivo»
        perche = (f"{s.get('giri', 0)} richiami di fila senza un messaggio di Mario" if s.get("giri", 0) >= MAX_GIRI
                  else f"ora di fine {ora_roma(fine_modo(s))}")
        if not (testi and FERMO_DETTO.search(testi[-1])):  # già detto nel messaggio: chiederlo ancora lo faceva scrivere due volte (C24-n)
            motivo = (f"{SEGNO} al tetto ({perche}): il modo si ferma qui. Scrivi a Mario UNA riga (perché ti fermi; per "
                      f"riprendere basta «continua da solo») e mandagli una notifica (PushNotification).")
    if segna and f and json.dumps(s, sort_keys=True) != prima:
        scrivi(f, s)
    return {"stato": dove, "riparte": dove in (LAVORA, CONTINUA), "motivo": motivo, "finito": finito and dove == FERMA}


def lavora_ancora(dati):
    """Finito questo turno la chat riparte da sola? (`decidi`, senza scrivere); nel dubbio no."""
    try:
        return decidi(dati, segna=False)["riparte"]
    except Exception:  # noqa: BLE001
        return False


def segna_cercato(dati, dove):
    """`tools/fine-turno.py --cercato "…"`: altro lavoro senza Mario non ce n'è. → '' preso (o modo spento: non serve), sennò cosa manca."""
    if len(" ".join(str(dove).split())) < 30:
        return "--cercato: scrivi dove hai guardato e perché non resta niente (almeno 30 lettere)"
    f, ora = file_memoria(dati), adesso()
    s = memoria(dati, f) if f else {}
    if acceso(s, ora):
        scrivi(f, dict(s, cercato=ora.isoformat()))
    return ""


FERMO_DETTO = re.compile(r"\b(?:mi fermo|sono ferma|basta\W{0,4}continua da solo|scrivi\W{0,4}continua da solo)", re.I)  # non «il lavoro continua da solo»
MAI = D.datetime(2000, 1, 1, tzinfo=D.timezone.utc)


def main():
    modo = sys.argv[1]
    dati = json.load(sys.stdin)
    if modo == "prompt":
        return su_prompt(dati)
    motivo = "" if dati.get("agent_id") or not file_memoria(dati) else decidi(dati)["motivo"]
    if motivo:
        print(json.dumps({"decision": "block", "reason": motivo}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as guasto:  # noqa: BLE001
        try:  # il guasto resta scritto: lo mostra tools/controlli-rotti.py (B385)
            with open(os.path.join(os.environ['CLAUDE_PROJECT_DIR'], '.git', 'hook-guasti.log'), 'a', encoding='utf-8') as g:
                g.write(f'{os.path.basename(__file__)} · {type(guasto).__name__}: {guasto}\n')
        except Exception:  # noqa: BLE001
            pass
        sys.exit(0)
