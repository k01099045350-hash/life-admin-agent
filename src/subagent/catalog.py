"""서비스명 사전과 고정 환율표. LLM이 아니라 코드가 정규화를 맡는다."""

# 기준일을 명시한 고정 환율 (실시간 API는 시연 안정성 때문에 쓰지 않음)
FX_BASE_DATE = "2026-12-01"
FX_TO_KRW = {
    "KRW": 1.0,
    "USD": 1400.0,
    "JPY": 9.5,
    "EUR": 1500.0,
}

CATEGORIES = ["OTT", "음악", "AI도구", "클라우드", "소프트웨어", "쇼핑멤버십", "기타"]

# canonical name -> (category, aliases)
SERVICES = {
    "Netflix": ("OTT", ["넷플릭스", "netflix", "넷플"]),
    "TVING": ("OTT", ["티빙", "tving"]),
    "Disney+": ("OTT", ["디즈니플러스", "디즈니+", "disney+", "disney plus"]),
    "Wavve": ("OTT", ["웨이브", "wavve"]),
    "Coupang Play": ("OTT", ["쿠팡플레이"]),
    "YouTube Premium": ("OTT", ["유튜브 프리미엄", "유튜브프리미엄", "youtube premium", "유튜브"]),
    "Spotify": ("음악", ["스포티파이", "spotify"]),
    "Melon": ("음악", ["멜론", "melon"]),
    "Genie": ("음악", ["지니", "지니뮤직", "genie"]),
    "Apple Music": ("음악", ["애플뮤직", "apple music"]),
    "ChatGPT Plus": ("AI도구", ["챗지피티", "chatgpt", "chatgpt plus", "gpt 플러스"]),
    "Claude Pro": ("AI도구", ["클로드", "claude", "claude pro"]),
    "Gemini Advanced": ("AI도구", ["제미나이", "gemini", "google one ai premium"]),
    "iCloud+": ("클라우드", ["아이클라우드", "icloud", "icloud+"]),
    "Google One": ("클라우드", ["구글원", "google one", "구글 드라이브"]),
    "Naver MYBOX": ("클라우드", ["마이박스", "네이버 마이박스", "mybox"]),
    "Adobe Creative Cloud": ("소프트웨어", ["어도비", "adobe", "포토샵", "adobe creative cloud"]),
    "Microsoft 365": ("소프트웨어", ["마이크로소프트 365", "오피스 365", "microsoft 365", "ms365"]),
    "Notion Plus": ("소프트웨어", ["노션", "notion"]),
    "Coupang Wow": ("쇼핑멤버십", ["쿠팡 와우", "쿠팡와우", "로켓와우"]),
    "Naver Plus Membership": ("쇼핑멤버십", ["네이버플러스", "네이버 플러스 멤버십", "네플멤"]),
}


def _norm(text: str) -> str:
    return "".join(text.lower().split())


_ALIAS_INDEX = {}
for _name, (_cat, _aliases) in SERVICES.items():
    _ALIAS_INDEX[_norm(_name)] = _name
    for _a in _aliases:
        _ALIAS_INDEX[_norm(_a)] = _name


def normalize_service(raw_name: str) -> tuple[str, str | None]:
    """사전에 있으면 (정식 이름, 카테고리), 없으면 (입력 그대로, None)."""
    key = _norm(raw_name)
    if key in _ALIAS_INDEX:
        name = _ALIAS_INDEX[key]
        return name, SERVICES[name][0]
    # 부분 일치 (예: "넷플릭스 프리미엄" -> Netflix)
    for alias, name in sorted(_ALIAS_INDEX.items(), key=lambda kv: -len(kv[0])):
        if len(alias) >= 2 and alias in key:
            return name, SERVICES[name][0]
    return raw_name.strip(), None


def to_krw(amount: float, currency: str) -> int:
    rate = FX_TO_KRW.get(currency.upper())
    if rate is None:
        raise ValueError(f"지원하지 않는 통화: {currency}")
    return round(amount * rate)
