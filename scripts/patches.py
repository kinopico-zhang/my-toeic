"""build_vocab.py 的人工补丁数据 (离线数据源 → vocab.json 的清洗补丁)。

四件:
- TOPIC_ZH      50 个 Barron's 话题的中文名
- MANUAL_ZH     ECDICT 未命中的 4 个短语的中文释义
- MANUAL_IPA    ECDICT 缺音标词条的手工 IPA (短语型词条不给音标, 音频兜底)
- AUDIO_ALIAS   tflat 音频文件名与词 slug 不一致的 17 条映射 (含越南语后缀/连字符差异)
"""

TOPIC_ZH = {
    "Accounting": "会计",
    "Airlines": "航空公司",
    "Apply and Interviewing": "求职与面试",
    "Banking": "银行业务",
    "Board Meeting & Committees": "董事会与委员会",
    "Business Planning": "商业规划",
    "Car Rentals": "租车",
    "Computers and the Internet": "电脑与互联网",
    "Conference": "会议",
    "Contracts": "合同",
    "Cooking As A Career": "厨师职业",
    "Correspondence": "信函往来",
    "Dentist's Office": "牙科诊所",
    "Doctor's Office": "诊所就医",
    "Eating Out": "外出就餐",
    "Electronics": "电子产品",
    "Events": "活动策划",
    "Financial Statements": "财务报表",
    "General Travel": "一般旅行",
    "Health": "健康",
    "Hiring and Training": "招聘与培训",
    "Hospitals": "医院",
    "Hotels": "酒店",
    "Inventory": "库存",
    "Investment": "投资",
    "Invoice": "发票",
    "Job Ads & Recruitment": "招聘启事与招募",
    "Marketing": "市场营销",
    "Media": "媒体",
    "Movies": "电影",
    "Museums": "博物馆",
    "Music": "音乐",
    "Office Procedures": "办公流程",
    "Office Technology": "办公设备",
    "Ordering Lunch": "订午餐",
    "Ordering Supplies": "订购办公用品",
    "Pharmacy": "药房",
    "Product Development": "产品研发",
    "Promotions, Pensions & Award": "晋升、退休金与表彰",
    "Property & Departments": "房产与部门",
    "Quality Control": "质量管理",
    "Renting and Leasing": "租赁",
    "Salaries & Benefits": "薪资与福利",
    "Selecting A Restaurant": "挑选餐厅",
    "Shipping": "货运",
    "Shopping": "购物",
    "Taxes": "税务",
    "Theater": "剧院",
    "Trains": "火车",
    "Warranties": "保修",
}

# ECDICT 未命中或清洗后为空的词条 —— 中文释义手工补
MANUAL_ZH = {
    "lock into": "把…固定于; 使锁定在 (合同/利率/价位上)",
    "be in charge of": "负责; 主管",
    "stay on top of": "随时掌握…的动态; 对…了如指掌",
    "accustom to": "使习惯于",
    "affordable": "adj. 买得起的; 负担得起的",
}

# ECDICT 缺音标词条 —— 单词型手工补 IPA; 短语型不补 (音频兜底)
MANUAL_IPA = {
    "affordable": "əˈfɔːdəbl",
    "aggressively": "əˈɡresɪvli",
    "check-in": "ˈtʃek ɪn",
    "daringly": "ˈdeərɪŋli",
    "delicately": "ˈdelɪkətli",
    "lead time": "ˈliːd taɪm",
    "long-term": "ˌlɒŋ ˈtɜːm",
    "mix-up": "ˈmɪs ʌp",
    "nervously": "ˈnɜːvəsli",
    "punctually": "ˈpʌŋktʃuəli",
    "randomly": "ˈrændəmli",
    "terms": "tɜːmz",
}

# 音频文件名与 slug 不一致 (tflat 去重后缀 / 越南语后缀 / 连字符)
AUDIO_ALIAS = {
    "penalty": "Taxes/penalty-n.mp3",
    "refund": "Taxes/refund-2.mp3",
    "lobby": "Property & Departments/lobby_=_foyer.mp3",
    "influence": "Movies/influence-v.mp3",
    "draw": "Cooking As A Career/draw-v.mp3",
    "assignment": "Media/assignment-n1.mp3",
    "choose": "Media/choose-l6.mp3",
    "petition": "Correspondence/petition-n.mp3",
    "general": "Events/general-clone1.mp3",
    "match": "Job Ads & Recruitment/match-n.mp3",
    "board": "General Travel/board-clone1.mp3",
    "shopping": "Shopping/shopping1.mp3",
    "checkout": "Shopping/checkout_n.mp3",
    "discount": "Invoice/discount-n.mp3",
    "favor": "Music/favor-v.mp3",
    "store": "Electronics/store-lưu_giữ.mp3",
    "pull-out": "Investment/pull_out.mp3",
}
