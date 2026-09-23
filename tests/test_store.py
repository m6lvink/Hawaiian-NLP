from reo.lexicon.store import ftsQuery


def test_fts_query_quotes_tokens_and_drops_syntax():
    assert ftsQuery("o'clock") == '"o" "clock"'
    assert ftsQuery('house"') == '"house"'
    assert ftsQuery("mother-in-law") == '"mother" "in" "law"'
    assert ftsQuery("paʻi kōkua") == '"paʻi" "kōkua"'
    assert ftsQuery("(NOT)") == '"NOT"'
    assert ftsQuery("   ") == ""


def test_must_exist_rejects_empty_file(tmp_path):
    import pytest

    from reo.lexicon import store

    empty = tmp_path / "empty.db"
    empty.write_bytes(b"")
    with pytest.raises(FileNotFoundError):
        store.connect(empty, mustExist=True)


def test_gloss_limit_counts_entries(tmp_path):
    from reo.lexicon import store
    from reo.lexicon.schema import Entry, Sense

    conn = store.connect(":memory:")
    many = Entry(
        headword="hale",
        headwordTs="hale",
        pos="noun",
        source="t",
        senses=[Sense(gloss=f"house {i}") for i in range(30)],
    )
    one = Entry(
        headword="kauhale",
        headwordTs="kauhale",
        pos="noun",
        source="t",
        senses=[Sense(gloss="house cluster")],
    )
    store.insertEntries(conn, [many, one])
    assert {e.headword for e in store.searchGloss(conn, "house", limit=2)} == {"hale", "kauhale"}


def test_ingest_strata():
    from reo.lexicon.ingest_kaikki import toEntry

    def rec(w):
        return {"pos": "noun", "word": w, "lang_code": "haw", "senses": [{"glosses": ["x"]}]}

    assert toEntry(rec("hale")).stratum == "native"
    assert toEntry(rec("tūtū")).stratum == "extended"
    assert toEntry(rec("te")).stratum == "extended"
    assert toEntry(rec("brick")).stratum == "other"
