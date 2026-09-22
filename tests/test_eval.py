from reo.eval import hitRank, summarize
from reo.generate.base import Candidate


def test_hit_rank_and_summary():
    ranked = [Candidate("a", 3, [], ""), Candidate("kōkā", 9, [], "")]
    assert hitRank("koka", ranked) is None
    assert hitRank("kōkā", ranked) == 2
    s = summarize([(9, 2), (9, None), (3, 1)])
    assert s[9]["hit@1"] == 0.0 and s[9]["hit@5"] == 0.5 and s[9]["n"] == 2
    assert s[3]["hit@1"] == 1.0
