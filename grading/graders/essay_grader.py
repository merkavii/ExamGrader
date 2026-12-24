# * ==============================================================================
# *                              EssayGrader
# * ==============================================================================
# ? تنها مسئولیت این کلاس: گرفتن پاسخ تشریحی متنی، ساخت Prompt بر اساس Rubric،
# ? فراخوانی LLMClient، و تبدیل پاسخ به GradeResult استاندارد.
#
# ! این کلاس نباید بداند پاسخ از عکس آمده یا دستی (source) و نباید مستقیماً
# ! از OllamaProvider استفاده کند - فقط از طریق Interface یعنی LLMClient.

import requests

from ai.json_response_parser import parse_json_response
from ai.llm_client import LLMClient
from ai.prompts.essay_grading_prompt import build_essay_grading_prompt
from domain.models.exam import Question
from domain.models.student import StudentAnswer
from grading.base_grader import BaseGrader
from grading.empty_answer import is_blank_text
from grading.llm_based_result import build_llm_based_result
from grading.rule_based_result import build_deterministic_result
from normalization.text_normalizer import normalize_for_comparison


class EssayGrader(BaseGrader):
    def __init__(self, llm_client: LLMClient) -> None:
        self._llm_client = llm_client

    def grade(self, question: Question, student_answer: StudentAnswer):
        student_text = student_answer.answer_content.text

        # ! این حالت در جریان عادی هرگز رخ نمی‌دهد چون GradingOrchestrator
        # ! پاسخ خالی را قبل از رسیدن به اینجا (و قبل از هر تماس با LLM) مدیریت
        # ! می‌کند - این فقط یک لایه دفاعی دوم است.
        if is_blank_text(student_text):
            # ? پاسخ خالی نیازی به LLM ندارد - یک تصمیم قطعی و بدون‌ابهام است.
            return build_deterministic_result(
                question_id=question.id,
                student_id=student_answer.student_id,
                exam_id=question.exam_id,
                score=0,
                max_score=question.max_score,
                reasoning="دانش‌آموز پاسخی برای این سؤال ثبت نکرده است.",
                graded_by=self.__class__.__name__,
            )

        prompt = build_essay_grading_prompt(
            question_text=question.question_text,
            reference_answer=question.correct_answer.essay_reference,
            rubric=question.rubric,
            student_answer=student_text,
        )

        try:
            raw_response = self._llm_client.complete(prompt)
            parsed = parse_json_response(raw_response)
            score = self._sum_criteria_scores(parsed, question.max_score, question.rubric)
            confidence = max(0.0, min(100.0, float(parsed["confidence"])))
            reasoning = str(parsed.get("reasoning") or "").strip()
            if not reasoning:
                reasoning = "ارزیابی بر اساس معیارهای Rubric انجام شد."
                confidence = min(confidence, 50.0)
            # ! جلوگیری از نمره‌دهی قطعی بدون شواهد کافی در توضیح مدل
            if score > 0 and len(reasoning) < 10:
                confidence = min(confidence, 60.0)
        except (
            ValueError,
            KeyError,
            TypeError,
            ConnectionError,
            TimeoutError,
            OSError,
            requests.exceptions.RequestException,
        ) as error:
            # ! هر خطای غیرمنتظره در ارتباط با مدل یا parse کردن پاسخ، نباید
            # ! کل سیستم را crash کند - باید صراحتاً به بازبینی معلم فرستاده شود.
            return build_llm_based_result(
                question_id=question.id,
                student_id=student_answer.student_id,
                exam_id=question.exam_id,
                score=0,
                max_score=question.max_score,
                reasoning=f"خطا در دریافت یا تفسیر پاسخ مدل: {error}",
                grading_confidence=0,
                graded_by=self.__class__.__name__,
            )

        return build_llm_based_result(
            question_id=question.id,
            student_id=student_answer.student_id,
            exam_id=question.exam_id,
            score=score,
            max_score=question.max_score,
            reasoning=reasoning,
            grading_confidence=confidence,
            graded_by=self.__class__.__name__,
        )

    @staticmethod
    def _sum_criteria_scores(
        parsed_response: dict, max_score: float, rubric=None
    ) -> float:
        criteria_scores = parsed_response["criteria_scores"]
        if not isinstance(criteria_scores, list):
            raise ValueError("criteria_scores must be a list")

        max_by_id: dict[str, float] = {}
        max_by_description: dict[str, float] = {}
        max_by_normalized_desc: dict[str, tuple[str, float]] = {}
        if rubric:
            for idx, c in enumerate(rubric.criteria, start=1):
                cid = f"C{idx}"
                max_by_id[cid] = c.points
                stripped = c.description.strip()
                max_by_description[stripped] = c.points
                norm_desc = normalize_for_comparison(stripped)
                if norm_desc:
                    max_by_normalized_desc[norm_desc] = (cid, c.points)

        seen_criteria: set[str] = set()
        total = 0.0
        for item in criteria_scores:
            if not isinstance(item, dict):
                continue
            awarded = max(0.0, float(item["points_awarded"]))
            raw_cid = str(item.get("criterion_id") or "").strip().upper()
            desc = str(item.get("description") or "").strip()
            norm_desc = normalize_for_comparison(desc)

            matched_key: str | None = None
            cap: float | None = None

            if raw_cid and raw_cid in max_by_id:
                matched_key = raw_cid
                cap = max_by_id[raw_cid]
            elif desc in max_by_description:
                matched_key = f"desc:{desc}"
                cap = max_by_description[desc]
            elif norm_desc and norm_desc in max_by_normalized_desc:
                matched_key, cap = max_by_normalized_desc[norm_desc]

            if matched_key is not None:
                if matched_key in seen_criteria:
                    continue
                seen_criteria.add(matched_key)
            if cap is not None:
                awarded = min(awarded, cap)

            total += awarded
        # ! دفاعی: حتی اگر مدل اشتباهاً بیشتر از max_score امتیاز داد، اینجا
        # ! محدود می‌شود تا GradeResult validator بعدی خطا ندهد.
        return max(0.0, min(round(total, 4), max_score))
