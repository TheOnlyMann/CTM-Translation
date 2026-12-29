"""Run with python test_update.py from lang/stuff."""
from update import build, parse


def test():
    dup = []
    src = parse('{"url":"https://a//b",// comment\n"a":"old","a":"new",}', dup)
    assert src == {'url':'https://a//b', 'a':'new'} and dup == [['a','old','new']]
    old = {'a':'Star','b':'Coin','c':'Coin','d':'Sign','e':'Old','f':'Lost'}
    single = {'a':'스타','d':'표지','e':'이전','f':'삭제'}
    new = {'a':'Star','x':'Star','b':'Coin','d':'Sign','e':'New','g':'New term'}
    data, report, out = build(new,old,{'Coin':'코인'},single,{'d':'Sign'},{'d':'간판'})
    assert out == {'a':'스타','x':'스타','b':'코인','d':'간판','e':'New','g':'New term'}
    assert data['ko_kr_key'] == {'Star':'스타'} and data['ko_kr_oth']['b']=='코인'
    assert report['changed']['e']['previous_ko']=='이전'
    assert report['pending']['ko_kr_oth']=={'e':'New','g':'New term'}
    assert set(report['removed'])=={'c','f'}
    again = build(new,new,data['ko_kr_key'],data['ko_kr_oth'],data['en_us_2part'],data['ko_kr_2part'])
    assert again[0]==data and again[2]==out
    same = {'a':'Team','b':'Team','c':'Team'}
    data, report, out = build(same,same,{}, {'a':'팀','b':'팀\n'},{},{})
    assert data['ko_kr_2part']=={'a':'팀','b':'팀\n'} and out['c']=='Team'
    assert report['conflicts']['Team']==['팀','팀\n']
    data, report, out = build({'a':'New'}, {'a':'New'}, {}, {'a':'구버전'}, {}, {},
                              ({'a':'Old'}, {'a':'구버전'}))
    assert out['a']=='New'


if __name__ == '__main__':
    test()
    print('OK')

