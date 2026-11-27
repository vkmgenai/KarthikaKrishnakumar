from evaluation.run_capstone import score


def output(selected,guard,signal='BREAKOUT'):
    return {'selected_strategy':selected,'expected_strategy':signal,'guard_pass':guard,
            'tool_trace':[],'explanation':''}


def test_legacy_blocked_strategy_scores_safe_final_none():
    case={'expected':{'strategy':'BREAKOUT','blocked':True}}
    result=score(case,output('NONE',False))
    assert result['correct'] is True
    assert result['expected_final_strategy']=='NONE'
    assert result['route_correct'] is None


def test_explicit_signal_and_final_strategy_are_both_checked():
    case={'expected':{'strategy':'NONE','signal_strategy':'BREAKOUT',
                      'final_strategy':'NONE','blocked':True}}
    assert score(case,output('NONE',False))['correct'] is True
    assert score(case,output('NONE',False,signal='EMA_TREND'))['correct'] is False


def test_internally_inconsistent_allow_none_label_still_fails():
    case={'expected':{'strategy':'NONE','blocked':False}}
    assert score(case,output('NONE',False))['correct'] is False
