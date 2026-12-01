
import time

from chatbot.contract_selector import infer_categories

from rag.subscription_retriever import (
    normalize,
    infer_policy_types,
    infer_subscription_services,
    load_subscription_rules,
    UNSUPPORTED_ALIASES,
    PERSONAL_REFERENCE_WORDS,
)


# 명시적인 법률 질문
EXPLICIT_LEGAL_KEYWORDS = (
    "법률",
    "법적",
    "법적으로",
    "법령",
    "법에",
    "법상",
    "법률상",
    "소비자보호법",
    "전자상거래법",
    "방문판매법",
    "위법",
    "불법",
    "합법",
    "불공정",
    "권리",
    "분쟁",
    "손해배상",
    "보상",
    "위반",
    "청약철회",
    "환불거부",
    "환불을거부",
    "사전동의",
    "소비자동의",
    "동의를받",
    "동의없이",
    "요금인상",
    "가격인상",
    "위약금",
)


# 일반 계약 관련 법률 검색 키워드
LEGAL_KEYWORDS = EXPLICIT_LEGAL_KEYWORDS + (
    "규정",
    "환불",
    "환급",
    "해지",
    "중도해지",
    "돈돌려",
    "반환",
    "유료전환",
)


FOLLOWUP_KEYWORDS = (
    "그럼",
    "그러면",
    "그거",
    "그건",
    "그경우",
    "아까",
    "해당구독",
    "해당서비스",
)


PERSONAL_QUERY_KEYWORDS = (
    "내구독료",
    "내결제일",
    "내계약목록",
    "내구독목록",
    "등록된구독",
    "등록된계약",
    "총구독료",
    "월구독료합계",
    "매달총얼마",
    "한달에총얼마",
    "매달구독에얼마",
    "구독에얼마를쓰",
    "구독료합계",
    "구독지출",
)


def contains_keyword(text, keywords):

    return any(
        normalize(keyword) in text
        for keyword in keywords
    )


def get_previous_user_message(history):

    for item in reversed(history or []):

        if hasattr(item, "model_dump"):
            item = item.model_dump()

        if item.get("role", "").lower() == "user":

            return item.get("content", "")

    return ""


def classify_question(
    message,
    has_contract=False,
    history=None,
    contracts=None,
):

    start = time.perf_counter()

    history = history or []
    contracts = contracts or []

    query = normalize(message)

    # ========================================
    # 1. 후속 질문 판단
    # ========================================

    is_followup = (
        bool(history)
        and len(query) <= 35
        and contains_keyword(
            query,
            FOLLOWUP_KEYWORDS,
        )
    )

    previous_message = ""

    if is_followup:

        previous_message = get_previous_user_message(
            history
        )

    previous_query = normalize(previous_message)

    # ========================================
    # 2. 계약 카테고리 판단
    # ========================================

    categories = infer_categories(
        message=message,
        contracts=contracts,
        history=[],
    )

    if is_followup:

        categories = infer_categories(
            message=message,
            contracts=contracts,
            history=history,
        )

    categories = set(categories)

    # ========================================
    # 3. 정책 검색 의도 판단
    # ========================================

    policy_types = infer_policy_types(message)

    if is_followup and not policy_types:

        policy_types = infer_policy_types(
            previous_message
        )

    # ========================================
    # 4. 법률 질문 판단
    # ========================================

    explicit_legal = contains_keyword(
        query,
        EXPLICIT_LEGAL_KEYWORDS,
    )

    general_legal = contains_keyword(
        query,
        LEGAL_KEYWORDS,
    )

    if is_followup and not policy_types:

        general_legal = (
            general_legal
            or contains_keyword(
                previous_query,
                LEGAL_KEYWORDS,
            )
        )

    if is_followup and not explicit_legal:

        # 직전 질문의 법률적 맥락 유지
        explicit_legal = contains_keyword(
            previous_query,
            EXPLICIT_LEGAL_KEYWORDS,
        )

    # ========================================
    # 5. 구독 업체 식별
    # ========================================

    service_ids = []

    unsupported_service = contains_keyword(
        query,
        UNSUPPORTED_ALIASES,
    )

    personal_reference = contains_keyword(
        query,
        PERSONAL_REFERENCE_WORDS,
    )

    if policy_types:

        loaded = load_subscription_rules()

        service_ids = infer_subscription_services(
            message=message,
            rules=loaded["rules"],
            contracts=contracts,
            history=history if is_followup else [],
        )

    # 지원 업체 또는 미지원 구독 업체 확인
    if service_ids or unsupported_service:

        categories.add("SUBSCRIPTION")

    # ========================================
    # 6. 개인 계약 정보 조회 판단
    # ========================================

    personal_query = contains_keyword(
        query,
        PERSONAL_QUERY_KEYWORDS,
    )

    # ========================================
    # 7. RAG 호출 조건 결정
    # ========================================

    needs_legal_rag = general_legal or explicit_legal

    needs_subscription_rag = False

    if "SUBSCRIPTION" in categories:

        if service_ids and policy_types:

            # 지원 업체의 일반 정책 질문
            needs_subscription_rag = True

            # 법률적 질문인 경우에만 법률 RAG 호출
            needs_legal_rag = explicit_legal

        elif unsupported_service and policy_types:

            # 미지원 업체: 정책 확인 시도 및
            # 일반적인 법률 정보 제공
            needs_subscription_rag = True

            needs_legal_rag = (
                general_legal or explicit_legal
            )

        elif personal_reference and policy_types:

            # 개인 구독이지만 업체를 특정하지 못함
            needs_subscription_rag = True

        else:

            # 특정 업체가 없는 일반 구독 법률 질문
            needs_subscription_rag = False

    # 다른 계약 카테고리의 법률 질문은 유지
    non_subscription_categories = (
        categories - {"SUBSCRIPTION"}
    )

    if non_subscription_categories and general_legal:

        needs_legal_rag = True

    # 단순 개인 계약 정보 조회
    if personal_query and not general_legal:

        needs_legal_rag = False
        needs_subscription_rag = False

    # ========================================
    # 8. 질문 유형 결정
    # ========================================

    if needs_legal_rag and has_contract:

        question_type = "HYBRID"

    elif needs_legal_rag:

        question_type = "LEGAL"

    else:

        question_type = "CONTRACT"

    # ========================================
    # 9. 라우팅 결과 반환
    # ========================================

    routing_time = round(
        time.perf_counter() - start,
        6,
    )

    return {
        "type": question_type,

        "categories": sorted(categories),

        "policy_types": sorted(policy_types),

        "service_ids": service_ids,

        "unsupported_service": unsupported_service,

        "explicit_legal": explicit_legal,

        "needs_legal_rag": needs_legal_rag,

        "needs_subscription_rag": (
            needs_subscription_rag
        ),

        "is_followup": is_followup,

        "routing_time": routing_time,
    }
