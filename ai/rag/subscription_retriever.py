
import json
import time
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent
SUBSCRIPTION_DATA_DIR = BASE_DIR / "data" / "subscription"


SERVICE_FILES = {
    "NETFLIX": "netflix.json",
    "MELON": "melon.json",
    "COUPANG_WOW": "coupang_wow.json",
    "CHATGPT_PLUS": "chatgpt_plus.json",
    "MILLIE": "millie.json",
}


POLICY_INTENT_KEYWORDS = {
    "REFUND": (
        "환불",
        "환급",
        "반환",
        "돈 돌려",
        "결제 취소",
        "부분 환불",
        "전액 환불",
    ),

    "CANCELLATION": (
        "해지",
        "구독 취소",
        "구독 중단",
        "구독 끊",
        "이용 중단",
        "탈퇴",
    ),

    "AUTO_RENEWAL": (
        "자동결제",
        "자동갱신",
        "정기결제",
        "갱신",
        "다음 결제",
        "결제일",
    ),

    "BILLING": (
        "요금",
        "가격",
        "월회비",
        "이용료",
        "결제 금액",
        "구독료",
    ),

    "FREE_TRIAL": (
        "무료체험",
        "무료 이용",
        "유료 전환",
        "체험기간",
    ),

    "PAYMENT_CHANNEL": (
        "결제수단",
        "결제 경로",
        "앱스토어",
        "구글플레이",
        "애플",
        "제휴",
        "쿠팡플레이",
    ),
}


UNSUPPORTED_ALIASES = (
    "유튜브",
    "youtube",
    "디즈니",
    "disney",
    "스포티파이",
    "spotify",
    "티빙",
    "tving",
    "웨이브",
    "wavve",
    "왓챠",
    "watcha",
    "애플뮤직",
    "applemusic",
)


FOLLOWUP_WORDS = (
    "그럼",
    "그러면",
    "그거",
    "그건",
    "그 경우",
    "아까",
    "해당 구독",
    "해당 서비스",
)


PERSONAL_REFERENCE_WORDS = (
    "내 구독",
    "내가 등록한 구독",
    "등록된 구독",
    "내 멤버십",
    "이 구독",
    "이 계약",
    "해당 계약",
    "해당 구독",
)


# ========================================
# 1. 텍스트 정규화
# ========================================

def normalize(text):

    return "".join(
        str(text or "").lower().split()
    )


# ========================================
# 2. 질문의 정책 유형 식별
# ========================================

def infer_policy_types(query):

    query = normalize(query)

    policy_types = set()

    for policy_type, keywords in POLICY_INTENT_KEYWORDS.items():

        if any(
            normalize(keyword) in query
            for keyword in keywords
        ):
            policy_types.add(policy_type)

    # 즉시 해지 및 중도 해지는
    # 해지 방법과 환불 정책을 함께 검색
    if any(
        normalize(keyword) in query
        for keyword in (
            "즉시 해지",
            "중도 해지",
            "당일 해지",
            "지금 해지",
        )
    ):

        policy_types.update({
            "CANCELLATION",
            "REFUND",
        })

    return policy_types


# ========================================
# 3. 구독 정책 검색 점수 계산
# ========================================

def score_subscription_rule(query, rule):

    normalized_query = normalize(query)

    policy_types = infer_policy_types(query)

    score = 0

    matched_keywords = []

    # 3-1. 정책 유형 일치
    policy_type = rule.get("policy_type")

    if policy_type == "PARTIAL_REFUND":
        policy_type = "REFUND"

    if policy_type in policy_types:
        score += 10

    # 3-2. 일반 키워드 일치
    for keyword in set(rule.get("keywords") or []):

        normalized_keyword = normalize(keyword)

        if (
            normalized_keyword
            and normalized_keyword in normalized_query
        ):

            score += 3

            matched_keywords.append(keyword)

    # 3-3. 핵심 키워드 일치
    for keyword in set(rule.get("core_keywords") or []):

        normalized_keyword = normalize(keyword)

        if (
            normalized_keyword
            and normalized_keyword in normalized_query
        ):

            score += 5

            if keyword not in matched_keywords:
                matched_keywords.append(keyword)

    # 3-4. 정책 제목 전체 일치
    title = normalize(rule.get("title"))

    if title and title in normalized_query:
        score += 2

    return score, sorted(matched_keywords)


# ========================================
# 4. 업체별 구독 정책 JSON 로드
# ========================================

def load_subscription_rules():

    start = time.perf_counter()

    rules = []

    missing_files = []

    for service_id, filename in SERVICE_FILES.items():

        path = SUBSCRIPTION_DATA_DIR / filename

        if not path.is_file():

            missing_files.append(filename)

            continue

        with open(
            path,
            "r",
            encoding="utf-8-sig",
        ) as f:

            data = json.load(f)

        if not isinstance(data, list):

            raise ValueError(
                f"구독 정책은 JSON 배열이어야 합니다: {path}"
            )

        for rule in data:

            if not isinstance(rule, dict):
                continue

            if rule.get("category") != "SUBSCRIPTION":
                continue

            if rule.get("service_id") != service_id:
                continue

            # 검증된 정책만 검색 대상으로 사용
            if rule.get("verification_status") != "VERIFIED":
                continue

            rules.append(rule)

    return {

        "rules": rules,

        "missing_files": missing_files,

        "load_time": round(
            time.perf_counter() - start,
            6,
        ),
    }


# ========================================
# 5. 질문에 해당하는 구독 업체 식별
# ========================================

def infer_subscription_services(
    message,
    rules,
    contracts=None,
    history=None,
):

    contracts = contracts or []

    history = history or []

    aliases_by_service = {}

    # 업체별 서비스명 및 별칭 구성
    for rule in rules:

        service_id = rule["service_id"]

        aliases = aliases_by_service.setdefault(
            service_id,
            set(),
        )

        names = [
            rule.get("service_name"),
            *(rule.get("aliases") or []),
        ]

        for name in names:

            normalized = normalize(name)

            if len(normalized) >= 2:

                aliases.add(normalized)

    def match_services(text):

        query = normalize(text)

        return {

            service_id

            for service_id, aliases
            in aliases_by_service.items()

            if any(
                alias in query
                for alias in aliases
            )
        }

    normalized_message = normalize(message)

    # ----------------------------------------
    # 5-1. 현재 질문에서 지원 업체 식별
    # ----------------------------------------

    services = match_services(message)

    if services:

        return sorted(services)

    # ----------------------------------------
    # 5-2. 명시적인 미지원 업체 확인
    # ----------------------------------------

    # 미지원 업체를 질문했을 때
    # 이전 대화나 등록된 다른 계약의 정책을
    # 잘못 검색하지 않도록 방지

    if any(
        normalize(alias) in normalized_message
        for alias in UNSUPPORTED_ALIASES
    ):

        return []

    # ----------------------------------------
    # 5-3. 후속 질문의 대화 맥락 확인
    # ----------------------------------------

    is_followup = any(

        normalize(word) in normalized_message

        for word in FOLLOWUP_WORDS
    )

    if is_followup and history:

        # 가장 최근 사용자 질문만 확인
        for item in reversed(history):

            if hasattr(item, "model_dump"):

                item = item.model_dump()

            if item.get("role", "").lower() != "user":
                continue

            previous_message = item.get(
                "content",
                "",
            )

            previous_normalized = normalize(
                previous_message
            )

            # 이전 질문도 미지원 업체라면
            # 다른 계약으로 대체하지 않음
            if any(
                normalize(alias) in previous_normalized
                for alias in UNSUPPORTED_ALIASES
            ):

                return []

            services = match_services(
                previous_message
            )

            if services:

                return sorted(services)

            break

    # ----------------------------------------
    # 5-4. 개인 계약을 명시적으로 지칭한 경우
    # ----------------------------------------

    refers_to_contract = any(

        normalize(word) in normalized_message

        for word in PERSONAL_REFERENCE_WORDS
    )

    # 개인 계약을 지칭하고
    # 전달된 계약이 하나인 경우에만 추론

    if refers_to_contract and len(contracts) == 1:

        contract = contracts[0]

        category = str(
            contract.get("category") or ""
        ).upper()

        if category == "SUBSCRIPTION":

            names = " ".join(

                str(contract.get(field) or "")

                for field in (
                    "title",
                    "contractName",
                    "providerName",
                )
            )

            services = match_services(names)

            if len(services) == 1:

                return sorted(services)

    # 업체를 특정할 근거가 없다면
    # 임의로 다른 업체를 선택하지 않음

    return []


# ========================================
# 6. 구독 정책 검색
# ========================================

def retrieve_subscription_rules(
    query,
    contracts=None,
    history=None,
    top_k=4,
):

    total_start = time.perf_counter()

    # 검색 개수 검증
    if (

        not isinstance(top_k, int)

        or isinstance(top_k, bool)

        or top_k < 1
    ):

        raise ValueError(
            "top_k는 1 이상의 정수여야 합니다."
        )

    # ----------------------------------------
    # 6-1. 정책 데이터 로드
    # ----------------------------------------

    loaded = load_subscription_rules()

    rules = loaded["rules"]

    # ----------------------------------------
    # 6-2. 구독 업체 식별
    # ----------------------------------------

    routing_start = time.perf_counter()

    service_ids = infer_subscription_services(

        message=query,

        rules=rules,

        contracts=contracts,

        history=history,
    )

    routing_time = round(
        time.perf_counter() - routing_start,
        6,
    )

    # ----------------------------------------
    # 6-3. 업체별 정책 검색 및 점수 계산
    # ----------------------------------------

    search_start = time.perf_counter()

    results = []

    for service_id in service_ids:

        service_results = []

        for rule in rules:

            if rule["service_id"] != service_id:
                continue

            score, matched = score_subscription_rule(
                query,
                rule,
            )

            if score <= 0:
                continue

            service_results.append({

                **rule,

                "score": score,

                "matched_keywords": matched,
            })

        # 점수 내림차순 정렬
        # 동점이면 정책 ID 기준 정렬
        service_results.sort(

            key=lambda item: (
                -item["score"],
                item["rule_id"],
            )
        )

        # 업체별 최대 top_k개 정책 반환
        results.extend(
            service_results[:top_k]
        )

    search_time = round(
        time.perf_counter() - search_start,
        6,
    )

    # ----------------------------------------
    # 6-4. 검색 상태 결정
    # ----------------------------------------

    if not rules:

        status = "SUBSCRIPTION_DATA_NOT_READY"

    elif not service_ids:

        status = "SERVICE_NOT_IDENTIFIED"

    elif not results:

        status = "NO_MATCHING_POLICIES"

    else:

        status = "SUCCESS"

    # ----------------------------------------
    # 6-5. 전체 실행시간 측정
    # ----------------------------------------

    retrieval_time = round(
        time.perf_counter() - total_start,
        6,
    )

    print(

        "[SUBSCRIPTION RAG] "

        f"status={status}, "

        f"services={service_ids}, "

        f"rules={[r['rule_id'] for r in results]}, "

        f"total={retrieval_time:.6f}s",

        flush=True,
    )

    # ----------------------------------------
    # 6-6. 최종 검색 결과 반환
    # ----------------------------------------

    return {

        "status": status,

        "service_ids": service_ids,

        "results": results,

        "missing_files": loaded["missing_files"],

        "load_time": loaded["load_time"],

        "routing_time": routing_time,

        "search_time": search_time,

        "retrieval_time": retrieval_time,
    }
