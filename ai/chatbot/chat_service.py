
import json
import os
import time

from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types

from chatbot.schemas import (
    ChatResponse,
    GeminiChatResult,
)

from chatbot.question_router import classify_question

from chatbot.contract_context import (
    build_contract_context,
)

from chatbot.contract_selector import (
    infer_categories,
    LEGAL_CATEGORIES,
)

from chatbot.prompts import SYSTEM_PROMPT

from rag.legal_retriever import retrieve_legal_rules

from rag.subscription_retriever import (
    retrieve_subscription_rules,
    infer_policy_types,
)


# ========================================
# 환경변수 및 Gemini 모델 설정
# ========================================

load_dotenv(
    Path(__file__).resolve().parent.parent / ".env"
)

GEMINI_MODEL = os.getenv(
    "GEMINI_CHAT_MODEL",
    "gemini-3.5-flash-lite",
)


# ========================================
# 1. 대화 이력 정규화
# ========================================

def _history_to_dict(history):

    result = []

    for item in (history or [])[-10:]:

        if hasattr(item, "model_dump"):
            data = item.model_dump()
        else:
            data = dict(item)

        role = str(
            data.get("role", "")
        ).lower()

        if role not in ("user", "assistant"):
            continue

        result.append({
            "role": role,
            "content": str(
                data.get("content", "")
            )[:4000],
        })

    return result


# ========================================
# 2. 법률 검색 결과 정규화
# ========================================

def _normalize_legal_rule(rule):

    return {
        **rule,

        "ruleId": (
            rule.get("ruleId")
            or rule.get("rule_id")
        ),

        "lawName": (
            rule.get("lawName")
            or rule.get("law_name")
        ),

        "sourceUrl": (
            rule.get("sourceUrl")
            or rule.get("source_url")
        ),
    }


# ========================================
# 3. 법률 출처 응답 변환
# ========================================

def _rule_to_source(rule):

    return {
        "ruleId": rule.get("ruleId"),
        "lawName": rule.get("lawName"),
        "article": rule.get("article"),
        "title": rule.get("title"),
        "sourceUrl": rule.get("sourceUrl"),
    }


# ========================================
# 4. 구독 정책 출처 응답 변환
# ========================================

def _policy_to_source(rule):

    return {
        "ruleId": rule.get("rule_id"),

        "serviceId": rule.get("service_id"),

        "serviceName": rule.get("service_name"),

        "providerName": rule.get("provider_name"),

        "policyType": rule.get("policy_type"),

        "title": rule.get("title"),

        "sourceUrl": rule.get("source_url"),

        "sourceType": rule.get("source_type"),

        "region": rule.get("region"),

        "verifiedAt": (
            rule.get("verified_at")
            or rule.get("reviewed_at")
        ),
    }


# ========================================
# 5. 후속 질문 검색어 구성
# ========================================

def _build_search_query(
    message,
    history,
    is_followup=False,
):

    if not is_followup or not history:

        return message

    # 현재 질문에 환불, 해지 등
    # 검색 의도가 명확하면 현재 질문 우선

    if infer_policy_types(message):

        return message

    # 검색 의도가 불명확한 후속 질문은
    # 직전 사용자 질문을 함께 활용

    for item in reversed(history):

        if item.get("role", "").lower() != "user":
            continue

        previous = item.get("content", "")

        return previous + "\n" + message

    return message


# ========================================
# 6. 법률 RAG 검색
# ========================================

def _retrieve_legal_context(
    message,
    contracts,
    history,
    search_query=None,
    categories=None,
):

    start = time.perf_counter()

    if categories is None:

        categories = infer_categories(
            message=message,
            contracts=contracts,
            history=history,
        )

    if search_query is None:

        search_query = message

    # 카테고리가 특정되지 않은 일반 법률 질문

    if not categories:

        categories = sorted(LEGAL_CATEGORIES)

    collected_rules = {}

    retrieval_status = {}

    for category in categories:

        if category not in LEGAL_CATEGORIES:

            retrieval_status[category] = (
                "LEGAL_DATA_NOT_AVAILABLE"
            )

            continue

        result = retrieve_legal_rules(
            query=search_query,
            category=category,
            top_k=3,
        )

        retrieval_status[category] = result.get(
            "status"
        )

        for rule in result.get("results", []):

            normalized = _normalize_legal_rule(
                rule
            )

            rule_id = normalized.get("ruleId")

            if not rule_id:
                continue

            collected_rules[rule_id] = normalized

    rules = list(
        collected_rules.values()
    )

    retrieval_time = round(
        time.perf_counter() - start,
        6,
    )

    print(
        "[LEGAL RAG] "
        f"categories={categories}, "
        f"rules={list(collected_rules.keys())}, "
        f"time={retrieval_time:.6f}s",
        flush=True,
    )

    return {
        "categories": categories,

        "rules": rules,

        "status": retrieval_status,

        "retrieval_time": retrieval_time,
    }


# ========================================
# 7. 구독 RAG 미호출 기본값
# ========================================

def _empty_subscription_context():

    return {
        "status": "NOT_REQUESTED",

        "service_ids": [],

        "results": [],

        "missing_files": [],

        "load_time": 0.0,

        "routing_time": 0.0,

        "search_time": 0.0,

        "retrieval_time": 0.0,
    }


# ========================================
# 8. Gemini 구조화 응답 생성
# ========================================

def _generate_structured_answer(payload):

    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:

        raise ValueError(
            "GEMINI_API_KEY가 설정되지 않았습니다."
        )

    client = genai.Client(
        api_key=api_key
    )

    try:

        response = client.models.generate_content(

            model=GEMINI_MODEL,

            contents=json.dumps(
                payload,
                ensure_ascii=False,
            ),

            config=types.GenerateContentConfig(

                system_instruction=SYSTEM_PROMPT,

                temperature=0.2,

                response_mime_type=(
                    "application/json"
                ),

                response_schema=GeminiChatResult,
            ),
        )

        parsed = response.parsed

        if isinstance(parsed, GeminiChatResult):

            return parsed

        if isinstance(parsed, dict):

            return GeminiChatResult.model_validate(
                parsed
            )

        if not response.text:

            raise ValueError(
                "Gemini 응답이 비어 있습니다."
            )

        return GeminiChatResult.model_validate_json(
            response.text
        )

    finally:

        client.close()


# ========================================
# 9. 챗봇 전체 처리 파이프라인
# ========================================

def process_chat(request):

    total_start = time.perf_counter()

    # ----------------------------------------
    # 9-1. 질문 및 대화 이력 준비
    # ----------------------------------------

    preparation_start = time.perf_counter()

    message = request.message.strip()

    contracts = request.contracts

    history = _history_to_dict(
        request.history
    )

    preparation_time = round(
        time.perf_counter() - preparation_start,
        6,
    )

    # ----------------------------------------
    # 9-2. 사용자 계약 Context 구성
    # ----------------------------------------

    context = build_contract_context(

        contracts=contracts,

        contract_id=request.contractId,
    )

    context_time = context.pop(
        "context_time"
    )

    selected_contracts = context["contracts"]

    # ----------------------------------------
    # 9-3. 질문 라우팅
    # ----------------------------------------

    route = classify_question(

        message=message,

        has_contract=bool(
            selected_contracts
        ),

        history=history,

        contracts=selected_contracts,
    )

    routing_time = route["routing_time"]

    search_query = _build_search_query(

        message=message,

        history=history,

        is_followup=route["is_followup"],
    )

    print(
        "[CHAT ROUTER] "

        f"type={route['type']}, "

        f"categories={route['categories']}, "

        f"services={route['service_ids']}, "

        f"policy_types={route['policy_types']}, "

        f"legal={route['needs_legal_rag']}, "

        f"subscription={route['needs_subscription_rag']}, "

        f"followup={route['is_followup']}, "

        f"time={routing_time:.6f}s",

        flush=True,
    )

    # ----------------------------------------
    # 9-4. 필요한 경우에만 법률 RAG 검색
    # ----------------------------------------

    legal_context = {
        "categories": [],

        "rules": [],

        "status": {},

        "retrieval_time": 0.0,
    }

    if route["needs_legal_rag"]:

        legal_context = _retrieve_legal_context(

            message=message,

            contracts=selected_contracts,

            history=history,

            search_query=search_query,

            categories=route["categories"],
        )

    legal_rules = legal_context["rules"]

    # ----------------------------------------
    # 9-5. 필요한 경우에만 구독 RAG 검색
    # ----------------------------------------

    subscription_context = (
        _empty_subscription_context()
    )

    if route["needs_subscription_rag"]:

        subscription_context = (
            retrieve_subscription_rules(

                query=search_query,

                contracts=selected_contracts,

                history=history,

                top_k=4,
            )
        )

    subscription_rules = subscription_context[
        "results"
    ]

    # 라우터가 식별한 업체와 검색 결과가
    # 일치하는지 추가 확인

    allowed_service_ids = set(
        route["service_ids"]
    )

    subscription_rules = [

        rule

        for rule in subscription_rules

        if rule.get("service_id")
        in allowed_service_ids
    ]

    # ----------------------------------------
    # 9-6. Gemini 입력 Payload 구성
    # ----------------------------------------

    payload_start = time.perf_counter()

    payload = {

        "user_question": message,

        "history": history,

        "contract_context": context,

        # 법률 RAG 검색 결과

        "legal_rules": legal_rules,

        "legal_retrieval_status": (
            legal_context["status"]
        ),

        "legal_retrieval_categories": (
            legal_context["categories"]
        ),

        # 구독 정책 RAG 검색 결과

        "subscription_rules": (
            subscription_rules
        ),

        "subscription_retrieval_status": (
            subscription_context["status"]
        ),

        "subscription_service_ids": sorted(
            allowed_service_ids
        ),

        "subscription_policy_available": bool(
            subscription_rules
        ),

        # 질문 라우팅 결과

        "question_route": {

            "type": route["type"],

            "needs_legal_rag": (
                route["needs_legal_rag"]
            ),

            "needs_subscription_rag": (
                route["needs_subscription_rag"]
            ),

            "explicit_legal": (
                route["explicit_legal"]
            ),

            "unsupported_service": (
                route["unsupported_service"]
            ),

            "is_followup": (
                route["is_followup"]
            ),
        },

        # 백엔드에서 전체 계약 목록을
        # 전달했는지 확정할 수 없으므로 False

        "contract_context_complete": False,
    }

    payload_time = round(
        time.perf_counter() - payload_start,
        6,
    )

    # ----------------------------------------
    # 9-7. Gemini 답변 생성
    # ----------------------------------------

    generation_start = time.perf_counter()

    generated = _generate_structured_answer(
        payload
    )

    generation_time = round(
        time.perf_counter() - generation_start,
        6,
    )

    # ----------------------------------------
    # 9-8. 생성된 답변 및 출처 검증
    # ----------------------------------------

    validation_start = time.perf_counter()

    answer = generated.answer.strip()

    if not answer:

        raise ValueError(
            "생성된 답변이 비어 있습니다."
        )

    # ========================================
    # 계약 ID 검증
    # ========================================

    valid_contract_ids = {

        str(
            contract.get("id")
            or contract.get("contractId")
        )

        for contract in selected_contracts

        if (
            contract.get("id")
            or contract.get("contractId")
        )
    }

    referenced_contract_ids = list(

        dict.fromkeys(

            str(contract_id)

            for contract_id
            in generated.referencedContractIds

            if str(contract_id)
            in valid_contract_ids
        )
    )

    # ========================================
    # 법률 출처 검증
    # ========================================

    used_rule_ids = set(
        generated.usedRuleIds
    )

    legal_sources = [

        _rule_to_source(rule)

        for rule in legal_rules

        if rule.get("ruleId")
        in used_rule_ids
    ]

    # ========================================
    # 구독 정책 출처 검증
    # ========================================

    used_policy_ids = set(
        generated.usedPolicyIds
    )

    subscription_sources = [

        _policy_to_source(rule)

        for rule in subscription_rules

        if rule.get("rule_id")
        in used_policy_ids
    ]

    # ========================================
    # 9-9. 응답 유형 최종 결정
    # ========================================

    # Gemini가 반환한 answerType에만
    # 의존하지 않고 실제 검색 근거로 결정

    if not route["needs_legal_rag"]:

        legal_sources = []

        answer_type = "CONTRACT"

    elif legal_sources:

        if referenced_contract_ids:

            answer_type = "HYBRID"

        else:

            answer_type = "LEGAL"

    else:

        answer_type = "CONTRACT"

    if not route["needs_subscription_rag"]:

        subscription_sources = []

    # ========================================
    # 9-10. 근거 부족 및 추가 정보 안내
    # ========================================

    needs_more_info = bool(
        generated.needsMoreInfo
    )

    # 명시적인 법률 질문이지만
    # 실제 적용된 법률 근거가 없는 경우

    if (

        route["needs_legal_rag"]

        and not legal_sources

        and route["explicit_legal"]
    ):

        answer += (

            "\n\n※ 답변에 적용할 수 있는 "

            "법률 근거가 충분히 확인되지 않았습니다. "

            "정확한 법률 판단은 추가 확인이 필요합니다."
        )

    # 구독 RAG가 필요한 질문에 대해서만
    # 업체 정책 미확인 안내 출력

    if route["needs_subscription_rag"]:

        if not subscription_rules:

            answer += (

                "\n\n※ 해당 질문에 적용할 수 있는 "

                "업체별 구독 정책을 확인하지 못했습니다. "

                "공식 고객센터 또는 이용약관에서 "

                "추가 확인이 필요합니다."
            )

        elif not subscription_sources:

            answer += (

                "\n\n※ 검색된 업체 정책 중 "

                "답변에 적용된 근거가 확인되지 않아 "

                "구체적인 정책 안내는 추가 확인이 필요합니다."
            )

    validation_time = round(
        time.perf_counter() - validation_start,
        6,
    )

    # ----------------------------------------
    # 9-11. 단계별 실행시간 측정
    # ----------------------------------------

    legal_retrieval_time = legal_context[
        "retrieval_time"
    ]

    subscription_retrieval_time = (
        subscription_context["retrieval_time"]
    )

    total_retrieval_time = round(

        legal_retrieval_time

        + subscription_retrieval_time,

        6,
    )

    total_time = round(
        time.perf_counter() - total_start,
        6,
    )

    timings = {

        "preparation_time": preparation_time,

        "context_time": context_time,

        "routing_time": routing_time,

        # 기존 응답 규격 호환

        "retrieval_time": (
            legal_retrieval_time
        ),

        # 법률 RAG

        "legal_retrieval_time": (
            legal_retrieval_time
        ),

        # 구독 RAG

        "subscription_retrieval_time": (
            subscription_retrieval_time
        ),

        "subscription_load_time": (
            subscription_context["load_time"]
        ),

        "subscription_routing_time": (
            subscription_context["routing_time"]
        ),

        "subscription_search_time": (
            subscription_context["search_time"]
        ),

        # 전체 RAG

        "total_retrieval_time": (
            total_retrieval_time
        ),

        # Gemini 및 응답 처리

        "payload_time": payload_time,

        "generation_time": generation_time,

        "validation_time": validation_time,

        "total_time": total_time,
    }

    # ----------------------------------------
    # 9-12. 실행 로그 출력
    # ----------------------------------------

    # 개인정보 보호를 위해
    # 질문 및 계약 원문은 출력하지 않음

    print(

        "[CHAT] "

        f"answerType={answer_type}, "

        f"contracts={len(selected_contracts)}, "

        f"referenced={len(referenced_contract_ids)}, "

        f"legalRules={len(legal_rules)}, "

        f"legalSources={len(legal_sources)}, "

        f"subscriptionRules={len(subscription_rules)}, "

        f"subscriptionSources={len(subscription_sources)}, "

        f"total={total_time:.6f}s",

        flush=True,
    )

    print(

        "[CHAT TIMINGS] "

        + json.dumps(
            timings,
            ensure_ascii=False,
        ),

        flush=True,
    )

    # ----------------------------------------
    # 9-13. 최종 API 응답 반환
    # ----------------------------------------

    return ChatResponse(

        answer=answer,

        answerType=answer_type,

        referencedContractIds=(
            referenced_contract_ids
        ),

        legalSources=legal_sources,

        subscriptionSources=subscription_sources,

        needsMoreInfo=needs_more_info,

        timings=timings,
    )
