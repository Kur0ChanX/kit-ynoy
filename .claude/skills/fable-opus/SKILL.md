---
name: fable-opus
description: "Usala quando la chat lavora con Fable e quando passa da Fable a Opus: Fable fa tutto il difficile e imposta i passi facili, si ferma e dice «ora vai con Opus»; Opus li esegue."
---

# Fable fa il difficile, Opus il facile

Mario, 02/01: «tutte le cose difficili le fa lui e le cose più facili le lascia a Opus», «solo se ha fatto tutto». Motore, pensiero e aiutanti li sceglie solo lui: un suo ordine scritto («vai con Fable fino in fondo», «4 aiutanti Fable extra») vince su questa pagina.

## Con Fable
1. Domanda, lettura o lavoro piccolo: rispondo e basta, niente piano.
2. Faccio io tutto il difficile, dal più rischioso: studio, scelte, struttura, guasti senza causa provata, soldi, accessi, dati veri, testi delicati e il codice dove una prova verde non basta a dire che è giusto. Nel dubbio è difficile.
3. Il resto lo imposto per Opus a prova di errore: file, cambio esatto, prova, «fatto quando». Se in un passo resta qualcosa da decidere, non è pronto. Uno o due passi soli: li finisco io.
4. Il piano sta nel file del lavoro; le sezioni le stampa `python3 -I .claude/hooks/piano.py modello`. Commit e push a ogni sezione finita.
5. Lo rileggo come chi non ha visto la chat: ogni dubbio diventa testo. Poi `python3 -I .claude/hooks/piano.py pronto <file>`: dice cosa resta indietro, oppure «Sigillato».
6. Solo col «Sigillato» mi fermo del tutto, anche in «da solo»: in fondo al messaggio «🛑 **Ora vai con Opus**», i passi che ha stampato il programma e una riga su cosa resta.

## Con Opus dopo Fable
1. `python3 -I .claude/hooks/piano.py stato <file>`, poi leggo «Già deciso», «Dritte» e il primo passo aperto.
2. Passi 💎 ancora aperti: non li comincio, lo dico a Mario in una riga (torna a Fable, o scrive a me di farli) e vado avanti coi 🔧. Un passo per volta: cambio, prova, commit e push; nello stesso commit la spunta, «Primo passo aperto» avanti e una riga nel Diario.
3. La realtà non torna: piccola differenza → adatto e lo scrivo nel Diario; c'è da decidere qualcosa di difficile → «❓» nel Diario, vado avanti col resto e lo dico a Mario. Le sue scelte le cambia solo lui.

Titoli: «… · piano con Fable», «… · piano pronto» (giallo), «… · esegue il piano».
