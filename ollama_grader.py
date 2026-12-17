from ollama import Client
from pydantic import BaseModel


class QuestionGrade(BaseModel):
    suggested_marks: float
    reasoning: str
    evidence: list[str]


def score_question_with_ollama(
    question_text: str,
    student_answer: str,
    max_marks: float,
    instructions: str | None = None,
    model: str = "llama3.2:3b",
) -> QuestionGrade:
    client = Client(host="http://localhost:11434")
    prompt = (
        f"Max Marks: {max_marks}\n"
        f"Instructions: {instructions or 'Grade fairly and accurately.'}\n"
        f"Question: {question_text}\n"
        f"Student Answer: {student_answer}"
    )
    resp = client.chat(
        model=model,
        stream=False,
        messages=[
            {
                "role": "system",
                "content": "You are a teaching assistant. Return JSON matching the schema with suggested_marks (0 to max_marks), reasoning, and evidence.",
            },
            {"role": "user", "content": prompt},
        ],
        format=QuestionGrade.model_json_schema(),
        options={"temperature": 0, "num_ctx": 2048},
    )
    return QuestionGrade.model_validate_json(resp.message.content)
