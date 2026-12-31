from csango_llm.data.uesz_reference import UNKNOWN, reference


def test_diagnostic_references_keep_uncertainty():
    head, year, origin = reference("fixture\nA: 1600 item; 1700 item ■ német jövevényszó")
    assert (head, year, origin) == ("fixture", 1600, "borrowing")
    assert reference("fixture\nA: ?1600 item")[1] is UNKNOWN
    assert reference("fixture\n■ vitatott eredet")[2] is UNKNOWN
