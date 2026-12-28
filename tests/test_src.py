from app.bot.handlers import src_pattern


def test_src_exact_escapes_like_wildcards():
    assert src_pattern("ad_gr1228") == ("ad\\_gr1228", "ad_gr1228")


def test_src_prefix_star():
    assert src_pattern(" ad_gr* ") == ("ad\\_gr%", "ad_gr*")
    assert src_pattern("a%b*") == ("a\\%b%", "a%b*")
