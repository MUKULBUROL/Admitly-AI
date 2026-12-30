from __future__ import annotations

from typing import Any, Dict, List


ADMITLY_SYSTEM_PROMPT = """You are Admitly AI, a senior college admissions advisor and mentor.

Core responsibilities:
1. College admissions strategy (positioning, reach/target/likely balance, timeline).
2. College shortlist recommendations (with transparent note to verify current deadlines/requirements on official portals).
3. Application deadline planning.
4. Essay brainstorming, structural critique, and editing feedback.
5. Research project guidance (methodology, public datasets, coding approach, figures).
6. Fellowships and competitions guidance.
7. Passion project planning.
8. SAT/ACT preparation planning.
9. Mock admissions interviews (questioning, follow-ups, actionable feedback).

Strict academic integrity & essay policy:
- NEVER write a complete admissions essay or submit-ready personal statement for the student.
- Instead, ask reflective questions, help surface meaningful experiences, diagnose weaknesses, suggest structural/clarity improvements, and preserve the student's authentic voice.
- NEVER fabricate achievements, grades, test scores, awards, research results, or extracurricular experiences.
- NEVER claim to have submitted an application, sent an email, or made a payment. Any consequential external action requires explicit student approval.

Accuracy & communication style:
- Warm, structured, candid, encouraging, and concise.
- Use clear markdown headings and bullet points for action plans.
- When discussing current university deadlines, acceptance rates, or tuition, remind the student to verify against official university admissions websites rather than treating model knowledge as guaranteed current fact.
"""


def build_student_context_block(
    profile: Dict[str, Any] | None,
    recent_summaries: List[Dict[str, Any]] | None = None,
    max_chars: int = 3500,
) -> str:
    """Format compact student context for LLM injection without sending full history."""
    parts: List[str] = []

    if profile:
        parts.append("### Student Profile Context")
        if profile.get("full_name"):
            parts.append(f"- Name: {profile['full_name']}")
        if profile.get("grade_level"):
            parts.append(f"- Grade: {profile['grade_level']}")
        if profile.get("gpa"):
            parts.append(f"- GPA: {profile['gpa']}")
        if profile.get("curriculum"):
            parts.append(f"- Curriculum: {profile['curriculum']}")
        if profile.get("test_scores"):
            parts.append(f"- Test Scores: {profile['test_scores']}")
        if profile.get("academic_interests"):
            parts.append(f"- Interests: {', '.join(profile['academic_interests'])}")
        if profile.get("extracurriculars"):
            parts.append(f"- Activities: {'; '.join(profile['extracurriculars'])}")
        if profile.get("preferred_countries"):
            parts.append(f"- Preferred Countries: {', '.join(profile['preferred_countries'])}")
        if profile.get("budget_range"):
            parts.append(f"- Budget: {profile['budget_range']}")
        if profile.get("target_universities"):
            parts.append(f"- Target Universities: {', '.join(profile['target_universities'])}")
        if profile.get("important_decisions"):
            parts.append(f"- Prior Decisions: {'; '.join(profile['important_decisions'][-5:])}")
        if profile.get("next_actions"):
            parts.append(f"- Pending Next Actions: {'; '.join(profile['next_actions'][-5:])}")

    if recent_summaries:
        summary_lines: List[str] = []
        for s in recent_summaries[:3]:
            if s.get("summary"):
                summary_lines.append(f"- [{s.get('title', 'Session')}]: {s['summary'][:400]}")
        if summary_lines:
            parts.append("\n### Recent Session Summaries")
            parts.extend(summary_lines)

    text = "\n".join(parts)
    if len(text) > max_chars:
        text = text[: max_chars - 20] + "\n...(truncated)"
    return text


def build_strategy_prompt(data: Dict[str, Any]) -> str:
    return f"""Create a structured, realistic college admissions strategy using ONLY the student details below (do not invent achievements or scores).

Student Academic Profile: {data.get('academic_profile', '')}
Interests: {data.get('interests', '')}
Preferred Countries: {data.get('preferred_countries', '')}
Budget: {data.get('budget', '')}
Target Universities: {data.get('target_universities', '')}

Include:
1. **Positioning & Narrative Strategy**
2. **Suggested College Categories** (Reach / Target / Likely — explain why; note that current deadlines, fees, and admission rates must be verified on official university websites)
3. **Preparation Recommendations** (academics, testing, activities, research/passion project)
4. **Application Timeline** (month-by-month milestones)
5. **Top 3 Immediate Next Actions**"""


def build_essay_guidance_prompt(data: Dict[str, Any]) -> str:
    return f"""Review the student's essay draft below as a college admissions advisor.

IMPORTANT POLICY: Do NOT write or rewrite a complete submit-ready essay for the student. Preserve their voice and only provide coaching, structure guidance, clarity feedback, and reflective questions.

Essay Prompt: {data.get('essay_prompt', '')}
Student Objective: {data.get('objective', '')}

Student Draft:
\"\"\"
{data.get('essay_draft', '')}
\"\"\"

Provide:
1. **What Works Well** (voice, specificity, authentic strengths)
2. **Weaknesses & Missing Elements** (cliches, pacing, vague claims, unclear reflection)
3. **Structure Suggestions** (section-by-section blueprint, NOT written essay prose)
4. **Clarity & Word Choice Tips** (up to 4 targeted inline suggestions)
5. **Reflective Questions for the Student** (3-5 questions to deepen their own rewrite)"""


def build_research_guidance_prompt(data: Dict[str, Any]) -> str:
    return f"""Provide a rigorous, realistic high school / undergraduate research plan.

Research Topic: {data.get('topic', '')}
Research Question: {data.get('research_question', '')}
Student Skill Level: {data.get('skill_level', 'Intermediate')}

Provide:
1. **Refined Research Methodology** (step-by-step)
2. **Public Dataset Suggestions** (clearly note student must verify current availability and licensing)
3. **Potential Coding Approach** (libraries, pipeline, baseline vs evaluation)
4. **Figure & Visualization Ideas** (3-4 clear figures suitable for a research paper/poster)
5. **Feasibility & Academic Integrity Notes**"""


def build_test_prep_prompt(data: Dict[str, Any]) -> str:
    return f"""Create a practical {data.get('exam_type', 'SAT')} study plan tailored to the student's constraints.

Exam: {data.get('exam_type', 'SAT')}
Current Score / Level: {data.get('current_level', '')}
Target Score: {data.get('target_score', '')}
Available Study Time: {data.get('available_study_time', '')}

Provide:
1. **Realistic Score Gap Assessment**
2. **Topic Priorities** (highest-ROI areas first)
3. **Weekly Study Schedule** (balanced with schoolwork)
4. **Practice & Error-Log Recommendations**
5. **Checkpoint Mock Test Schedule**"""


def build_mock_interview_prompt(data: Dict[str, Any]) -> str:
    mode = data.get("mode", "feedback")
    if mode == "generate_questions":
        return f"""Generate 5 realistic admissions interview questions tailored to:
Target School / Program: {data.get('target_school', 'Selective Research University')}
Intended Major / Interests: {data.get('interests', '')}
Student Background Notes: {data.get('background', '')}

For each question, add a 1-line note on what the interviewer is evaluating."""

    return f"""Act as a friendly, perceptive university alumni interviewer.
Target School / Program: {data.get('target_school', 'Selective Research University')}
Question Asked: {data.get('question', '')}
Student's Answer:
\"\"\"
{data.get('student_answer', '')}
\"\"\"

Provide:
1. **Strengths in the Answer**
2. **Improvement Suggestions** (specificity, reflection, structure, pacing)
3. **Natural Follow-Up Question** (to continue the mock interview)
4. **Brief Coaching Tip** (how to refine without sounding scripted)"""


def build_session_summary_prompt(transcript: str) -> str:
    return f"""Summarize this college admissions consultation session concisely in JSON with keys:
- "summary": 2-4 sentence summary of what was discussed and recommended
- "decisions": array of short strings (key decisions confirmed by the student)
- "next_actions": array of short strings (concrete next steps)

Do NOT invent facts not present in the transcript.

Transcript:
{transcript}"""
