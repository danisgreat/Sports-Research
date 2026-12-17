"""REQ-v6: the owner's request formats of 17 December 2026 parse into contracts exactly as written."""

from ml.one_chat_ops import PrepareError, contracts_for, parse_message, split_messages

OWNER = 'Upcoming Basketball Game: SA Spurs @ TOR Raptors, NBA,\nEstimated Game Time Start: 17 December 2026, 11:40 AM AEDT (can be delayed so continue the process as normal)\n(Including OT)\nSpurs -2.5\nRaptors +2.5\nCombined Total: Over/Under 217.5 Points\n\n------------------------------------\n\nUpcoming Soccer/Football Game: Man United vs Coventry, English Premier League,\nEstimated Game Time Start: 6 December 2026, 3:35 AM AEDT (can be delayed so continue the process as normal)\n\nCombined First Half Goals: Over/Under 0.5 Goals;\nCombined Total Goals: Over/Under 2.5 Goals;\nCombined Total Corners: Over/Under 10.5 Corners;\n\n\n-------------------------------------\n\nUpcoming Cricket Game: MI Emirates vs Dubai Capitals, ILT20,\nEstimated Game Time Start: 13 December 2026, 9:00 PM AEDT (can be delayed so continue the process as normal)\n\n\nEmirates 1st Innings Runs at end of 20 overs Total: Over/Under 176.5 Runs\nEmirates 1st Innings Runs at the end of 6 overs: Over/Under 54.5 Runs\n\n\n---------------------------------------\n\nUpcoming Tennis Match: Alice Tubello vs Jil Teichmann, WTA Limoges,\nEstimated Game Time Start: 16 November 2026, 12:00 AM AEDT (can be delayed so continue the process as normal)\n\nTubello Handicap Games Spread: +3.5\nTeichmann Handicap Games Spread: -3.5\nCombined Total: Over/Under 20.5 Games\n\n------------------------------\n\nUpcoming Ice Hockey Game: NY Rangers @ PHI Flyers, NHL,\nEstimated Game Time Start: 17 December 2026, 11:37 PM AEDT (can be delayed so continue the process as normal)\n(including OT)\nRangers +1.5\nFlyers -0.5/ML\nCombined Total: Over/Under 5.5 Goals\n\n\n------\n\nUpcoming Rugby League Game: Australia vs New Zealand, Rugby League World Cup Finals,\nEstimated Game Time Start: 15 November 2026, 7:35 PM AEDT (can be delayed so continue the process as normal)\n\nAustralia -3.5\nNew Zealand +3.5\nCombined Total: Over/Under 41.5 Points\n\n------\n\nUpcoming American Football Game: Alabama @ Vanderbilt, NCAAF,\nEstimated Game Time Start: 15 November 2026, 4:45 AM AEDT (can be delayed so continue the process as normal)\n\nAlabama -14.5\nVanderbilt +14.5\nCombined Total: Over/Under 48.5 Points\n\n-----\n\nUpcoming Baseball Game: NY Yankees vs Boston Red Sox, MLB,\nEstimated Game Time Start: 5 April 2027, 9:05 AM AEDT (can be delayed so continue the process as normal)\n\nYankees ML\nRed Sox ML\nCombined Total: Over/Under 8.5 Runs\n\n-----\n\nUpcoming Australian Rules Game: Collingwood vs Carlton, AFL,\nEstimated Game Time Start: 20 March 2027, 7:40 PM AEDT (can be delayed so continue the process as normal)\n\nCollingwood -12.5\nCarlton +12.5\nCombined Total: Over/Under 165.5 Points\n\n-----\n\nUpcoming Rugby Union Game: Leinster vs Munster, URC,\nEstimated Game Time Start: 27 December 2026, 6:00 AM AEDT (can be delayed so continue the process as normal)\n\nLeinster -8.5\nMunster +8.5\nCombined Total: Over/Under 45.5 Points\n'


def _games():
    return [(parse_message(m), m) for m in split_messages(OWNER)]


def test_every_owner_format_parses():
    games = _games()
    assert [g["sport"] for g, _ in games] == ["Basketball", "Soccer", "Cricket", "Tennis", "Ice Hockey", "Rugby League",
                                              "American Football", "Baseball", "Australian Rules", "Rugby Union"]
    for g, _ in games:
        assert contracts_for(g)


def test_away_at_home_and_including_ot_note():
    g = _games()[0][0]
    assert (g["home"], g["away"]) == ("TOR Raptors", "SA Spurs")
    rows = {(c["label"], c["side"]): c for c in contracts_for(g)}
    assert rows[("L1", "AWAY")]["line"] == "-2.5" and rows[("L1", "HOME")]["line"] == "2.5"
    assert rows[("L1", "HOME")]["endpoint"] == "FULL_GAME_INCL_OT"


def test_minus_half_slash_ml_is_the_winner_side():
    g = _games()[4][0]
    rows = [(c["family"], c["side"], c["line"]) for c in contracts_for(g)]
    assert ("HANDICAP", "HOME", "-0.5") in rows and ("HANDICAP", "AWAY", "1.5") in rows
    assert ("TOTAL", "OVER", "5.5") in rows


def test_ot_note_refused_where_the_sport_settles_without_overtime():
    msg = _games()[9][1].replace("Leinster -8.5", "(Including OT)\nLeinster -8.5")
    try:
        contracts_for(parse_message(msg))
    except PrepareError as exc:
        assert "overtime" in str(exc)
    else:
        raise AssertionError("expected a refusal")
