"""进度库查询层测试: 会话组队 / 判分记账 / 话题进度 / 设置。"""
from app.toeic import store
from app.toeic import vocab


def test_summary_zero_state(usersdb, toedb):  # pylint: disable=unused-argument
    """零状态: 全词未学, 到期 0, 余量 = 配额。"""
    s = store.queries.summary(toedb, "u1")
    assert s.total == vocab.TOTAL_WORDS
    assert s.studied == 0 == s.learned == s.mastered == s.due
    assert s.new_remaining == 10
    assert s.streak == 0
    assert sum(s.boxes) == 0


def test_build_session_new_words_quota(usersdb, toedb):  # pylint: disable=unused-argument
    """冷启动: 队 = 10 张新词 (话题序), 没有复习卡。"""
    out = store.queries.build_session(toedb, "u1")
    assert len(out.queue) == 10
    assert all(c.box == 0 and c.reps == 0 for c in out.queue)
    # 话题序 = 词表序: 前 10 张全在第一个话题里
    first_topic = vocab.WORDS[0]["topics"][0]
    assert all(c.topics[0] == first_topic for c in out.queue)


def test_grade_new_word_advances(usersdb, toedb):  # pylint: disable=unused-argument
    """判认识: 新词盒 1、烧一口配额、streak 立起。"""
    word = vocab.WORDS[0]["id"]
    resp = store.queries.grade(toedb, "u1", word, True)
    assert resp.box == 1
    assert resp.new_remaining == 9
    assert resp.streak == 1
    s = store.queries.summary(toedb, "u1")
    assert s.studied == 1 and s.learned == 1
    assert s.due == 0   # 明天才到期


def test_grade_unknown_requeues(usersdb, toedb):  # pylint: disable=unused-argument
    """判不认识: 归 0 立即到期, 下次组队回前排。"""
    word = vocab.WORDS[0]["id"]
    store.queries.grade(toedb, "u1", word, True)
    store.queries.grade(toedb, "u1", word, False)
    s = store.queries.summary(toedb, "u1")
    assert s.studied == 1 and s.learned == 0
    assert s.due == 1   # due=now
    out = store.queries.build_session(toedb, "u1")
    assert out.queue[0].id == word


def test_new_word_quota_not_burned_by_build(usersdb, toedb):  # pylint: disable=unused-argument
    """组队不烧配额: 反复 build 仍发 10 张新词 (弃卡不算见过)。"""
    for _ in range(3):
        out = store.queries.build_session(toedb, "u1")
        assert len(out.queue) == 10
    s = store.queries.summary(toedb, "u1")
    assert s.new_remaining == 10


def test_mastered_word_still_scheduled(usersdb, toedb):  # pylint: disable=unused-argument
    """连判 6 次到已掌握: 仍 30 天周期到期。"""
    word = vocab.WORDS[0]["id"]
    for _ in range(6):
        store.queries.grade(toedb, "u1", word, True)
    s = store.queries.summary(toedb, "u1")
    assert s.mastered == 1 and s.learned == 1
    assert s.due == 0   # 30 天后才到期
    resp = store.queries.grade(toedb, "u1", word, True)
    assert resp.box == 6


def test_topic_progress(usersdb, toedb):  # pylint: disable=unused-argument
    """话题进度: 判一个词, 首话题 studied+1。"""
    topics = store.queries.topic_progress(toedb, "u1")
    assert len(topics) == len(vocab.TOPICS)
    first = topics[0]
    assert first.total >= 10 and first.studied == 0
    store.queries.grade(toedb, "u1", vocab.WORDS[0]["id"], True)
    topics = store.queries.topic_progress(toedb, "u1")
    assert topics[0].studied == 1 and topics[0].learned == 1


def test_topic_words(usersdb, toedb):  # pylint: disable=unused-argument
    """话题词表: 首话题的词全在, 盒子状态跟着判分走。"""
    topic_id = vocab.WORDS[0]["topics"][0]
    words = store.queries.topic_words(toedb, "u1", topic_id)
    ids = [w.id for w in words]
    assert vocab.WORDS[0]["id"] in ids
    assert all(w.box == 0 for w in words)
    store.queries.grade(toedb, "u1", vocab.WORDS[0]["id"], True)
    words = store.queries.topic_words(toedb, "u1", topic_id)
    hit = [w for w in words if w.id == vocab.WORDS[0]["id"]]
    assert hit[0].box == 1


def test_settings_roundtrip(usersdb, toedb):  # pylint: disable=unused-argument
    """每日新词量: 默认 10, 改夹 [1, 50]。"""
    assert store.queries.get_settings(toedb, "u1") == 10
    assert store.queries.set_settings(toedb, "u1", 25) == 25
    assert store.queries.get_settings(toedb, "u1") == 25
    assert store.queries.set_settings(toedb, "u1", 500) == 50


def test_users_isolated(usersdb, toedb):  # pylint: disable=unused-argument
    """两个用户的进度互不可见。"""
    store.queries.grade(toedb, "u1", vocab.WORDS[0]["id"], True)
    s2 = store.queries.summary(toedb, "u2")
    assert s2.studied == 0
    out2 = store.queries.build_session(toedb, "u2")
    assert out2.queue[0].id == vocab.WORDS[0]["id"]


def test_grade_unknown_word_raises(usersdb, toedb):  # pylint: disable=unused-argument
    """不存在的词: KeyError (路由层转 404)。"""
    try:
        store.queries.grade(toedb, "u1", "no-such-word", True)
    except KeyError:
        return
    raise AssertionError("应当 KeyError")
