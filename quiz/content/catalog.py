"""What can be practised: subjects, their sections and topics, with the labels shown in the app (Italian).

TOLC-PSI (CISIA): five sections of 10 questions, 100 minutes in all, each section with its own time; +1 right,
-0.25 wrong, 0 blank (cisiaonline.it, "Struttura della prova e sillabo", checked 19/12/2026; a section can be closed
early, its time is lost and there is no way back). The English section (30
questions, 15 minutes) does not count towards the score and is not here yet.
Informatica: the exercises of the first-year course (representation of information, programming on squared paper)
plus propositional logic. The exam simulation is a practice format, not the official one.
"""

SUBJECTS = {
    "informatica": {
        "label": "Informatica",
        "description": "Rappresentazione dell'informazione, programmazione su carta e logica",
        "choices": 4,
        "exam": {
            "label": "Simulazione d'esame",
            "note": "Formato di allenamento: 20 domande in 40 minuti, +1 per ogni risposta giusta, nessuna penalita'.",
            # one timed block with questions from every section
            "blocks": [{"key": "all", "label": "Esame", "minutes": 40, "count": 20}],
            "scoring": {"right": 1.0, "wrong": 0.0, "blank": 0.0},
        },
        "sections": {
            "numeri": {"label": "Sistemi di numerazione", "topics": {
                "conversioni": "Conversioni decimale, binario, esadecimale",
                "bit": "Bit, byte e quantita' rappresentabili",
            }},
            "operazioni": {"label": "Operazioni sui bit", "topics": {
                "and-or-xor": "AND, OR, XOR e NOT su 8 bit",
            }},
            "testo": {"label": "Codifica del testo", "topics": {
                "ascii": "Codici ASCII",
            }},
            "immagini": {"label": "Codifica delle immagini", "topics": {
                "rgb": "Colori RGB in esadecimale",
                "dimensioni": "Dimensione di un'immagine",
            }},
            "robot": {"label": "Programmazione su carta", "topics": {
                "esegui": "Eseguire un programma",
                "scrivi": "Scrivere un programma",
            }},
            "logica": {"label": "Logica", "topics": {
                "tabelle": "Tabelle di verita'",
                "equivalenze": "Equivalenze e regole (De Morgan, implicazione)",
                "traduzione": "Dall'italiano al linguaggio logico",
            }},
        },
    },
    "tolc-psi": {
        "label": "TOLC-PSI",
        "description": "Test di accesso a Psicologia: 50 domande in 100 minuti",
        "choices": 5,
        "exam": {
            "label": "Simulazione TOLC-PSI",
            "note": "Come il test vero: 5 sezioni da 10 domande, ognuna con il suo tempo; +1 giusta, -0,25 sbagliata, "
                    "0 non data. Finita una sezione non si torna indietro.",
            "blocks": [
                {"key": "ct", "label": "Comprensione del testo", "minutes": 20, "count": 10},
                {"key": "mat", "label": "Matematica di base", "minutes": 20, "count": 10},
                {"key": "rv", "label": "Ragionamento verbale", "minutes": 25, "count": 10},
                {"key": "rn", "label": "Ragionamento numerico", "minutes": 20, "count": 10},
                {"key": "bio", "label": "Biologia", "minutes": 15, "count": 10},
            ],
            "scoring": {"right": 1.0, "wrong": -0.25, "blank": 0.0},
        },
        "links": [
            {"label": "Esercitazioni ufficiali gratuite CISIA", "url": "https://www.cisiaonline.it/prepararsi/tolc-esercitazioni"},
            {"label": "Struttura della prova e sillabo (CISIA)",
             "url": "https://www.cisiaonline.it/tolc/tolc-psi/struttura-della-prova-e-sillabo"},
        ],
        "sections": {
            "ct": {"label": "Comprensione del testo", "topics": {
                "comprensione": "Comprensione del testo",
            }},
            "mat": {"label": "Matematica di base", "topics": {
                "numeri": "Numeri",
                "algebra": "Espressioni, equazioni e disequazioni",
                "esponenziali": "Esponenziali e logaritmi",
                "funzioni": "Relazioni e funzioni",
                "geometria": "Geometria",
                "insiemi": "Insiemi",
            }},
            "rv": {"label": "Ragionamento verbale", "topics": {
                "quantificatori": "Quantificatori logici",
                "deduzioni": "Deduzioni e ragionamento logico",
                "condizioni": "Condizioni necessarie e sufficienti",
            }},
            "rn": {"label": "Ragionamento numerico", "topics": {
                "successioni": "Successioni numeriche",
                "percentuali": "Percentuali e probabilita'",
                "problemi": "Problemi",
            }},
            "bio": {"label": "Biologia", "topics": {
                "molecole": "Macromolecole",
                "cellula": "Biologia della cellula e costituenti cellulari",
                "ciclo": "Ciclo cellulare",
                "genetica": "Genetica",
                "anatomia": "Anatomia e fisiologia generale",
                "neuro": "Neuroanatomia e neurofisiologia",
            }},
        },
    },
}


def topic_exists(subject, section, topic):
    s = SUBJECTS.get(subject)
    return bool(s and section in s["sections"] and topic in s["sections"][section]["topics"])


def public():
    """The catalog as the app sees it."""
    out = []
    for key, s in SUBJECTS.items():
        out.append({
            "key": key, "label": s["label"], "description": s["description"], "links": s.get("links", []),
            "exam": {k: s["exam"][k] for k in ("label", "note", "blocks", "scoring")},
            "sections": [{"key": sk, "label": sv["label"],
                          "topics": [{"key": tk, "label": tv} for tk, tv in sv["topics"].items()]}
                         for sk, sv in s["sections"].items()],
        })
    return out
