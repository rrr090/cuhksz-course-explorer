import json

from cuhksz_courses.libguides import match_codes, parse_guide, parse_guide_list

LIST = json.dumps({"errCode": 200, "data": {"guides": """
<a href="https://x/c.php?g=969971">DDA4230 Reinforcement Learning</a>
<a href="https://x/c.php?g=1">STA2001 Statistics I &amp; STA2002 Statistics II</a>
<a href="https://x/c.php?g=2">STA2001H Honours Probability and Statistics I</a>
<a href="https://x/c.php?g=3">AMS Journals</a>
"""}})

GUIDE = """
<h1 id="s-lib-public-header-title">DDA4230 Reinforcement Learning</h1>
<div class="s-lib-box"><h2 class="s-lib-box-title">Course Description</h2>
  <div class="s-lib-box-content"><p>Markov decision processes and RL algorithms.</p></div></div>
<div class="s-lib-box"><h2 class="s-lib-box-title">Recommended Books</h2>
  <div class="s-lib-box-content"><div><img src="//syndetics.com/index.aspx?isbn=9780262039246/LC.GIF"/>
    <div class="s-lib-cpane-caption"><h3><a href="https://primo/rl">  Reinforcement Learning, Second Edition </a></h3><p>Sutton and Barto.</p></div></div></div></div>
"""


def test_parse_guide_list_keeps_only_course_guides():
    assert parse_guide_list(LIST) == {
        "969971": "DDA4230 Reinforcement Learning",
        "1": "STA2001 Statistics I & STA2002 Statistics II",
        "2": "STA2001H Honours Probability and Statistics I",
    }


def test_match_codes_is_whole_code():
    m = match_codes(parse_guide_list(LIST), ["DDA4230", "STA2001H", "STA2002H", "STA2001"])
    assert m == {"DDA4230": ["969971"], "STA2001": ["1"], "STA2001H": ["2"]}


def test_parse_guide():
    g = parse_guide(GUIDE)
    assert g["guide_title"] == "DDA4230 Reinforcement Learning"
    assert g["description"] == "Markov decision processes and RL algorithms."
    assert g["books"] == [{"title": "Reinforcement Learning, Second Edition", "library_url": "https://primo/rl",
                           "isbn": "9780262039246", "blurb": "Sutton and Barto."}]
