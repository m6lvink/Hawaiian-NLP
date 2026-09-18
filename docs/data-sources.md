# Data sources and rights log

| Source | Obtained | License | Location | Allowed use in this project |
|---|---|---|---|---|
| Wiktionary Hawaiian (kaikki.org extract) | 2026-09-17 | CC BY-SA 3.0 (Wiktionary) | data/raw/kaikki-hawaiian.jsonl | Ingest; attribute Wiktionary in any redistribution |
| HawCorpus (dohliam/hawaiian-corpus) | 2026-09-17 | CC0 | data/raw/hawaiian-corpus-master | Frequency and n-gram attestation; traditional spelling heavy, OCR noise |
| Ka Baibala Hemolele 1868 (ebible.org haw1868) | not yet | Public domain | | Attestation for archaic words |
| Andrews 1865, Parker 1922 | not yet | Public domain | | Ingest once a structured export is available |
| Pukui-Elbert 1986, Mamaka Kaiao 2003+ (via Wehewehe Wikiwiki) | pending mentor | Copyright UH Press / Hale Kuamoo | | Only with written permission; never scrape wehewehe.org |
| Kaniaina transcripts | pending mentor | Ulukau / UH Hilo | | n-gram counts, attestation |
| POLLEX | not yet | Unstated; ask maintainers | | Polynesian cognate derivation (Guideline 9) |
| worcomal compound data (github.com/wswu/worcomal, worcomal-old) | 2026-09-16 | MIT (code); compound tables derived from Wiktionary, CC BY-SA | data/raw/worcomal-master, data/raw/worcomal-old | Compound candidate generation (Guideline 6); cite Wu and Yarowsky 2018 |
| CMU Pronouncing Dictionary (cmusphinx/cmudict) | 2026-09-17 | BSD 2-clause | data/raw/cmudict.dict, data/raw/cmudict.LICENSE | English pronunciations for loanword Hawaiianization (Guideline 10) |

Rules: raw data stays in data/raw (gitignored). Nothing under a restrictive license is
committed or redistributed. Generated candidates are committee aids, not published words.
