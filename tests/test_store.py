from reo.lexicon.store import ftsQuery


def test_fts_query_quotes_tokens_and_drops_syntax():
    assert ftsQuery("o'clock") == '"o" "clock"'
    assert ftsQuery('house"') == '"house"'
    assert ftsQuery("mother-in-law") == '"mother" "in" "law"'
    assert ftsQuery("paʻi kōkua") == '"paʻi" "kōkua"'
    assert ftsQuery("(NOT)") == '"NOT"'
    assert ftsQuery("   ") == ""
