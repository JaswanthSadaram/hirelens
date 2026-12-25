from langchain.chat_models import init_chat_model
from dotenv import load_dotenv
from langchain_core.runnables import RunnableParallel, RunnableLambda, RunnablePassthrough
from operator import itemgetter
from templates import prompt_templates
from pydantic import BaseModel, Field
from sample_content import jd_content, resume_content
from typing import Literal

load_dotenv()
model = init_chat_model(
    model="groq:openai/gpt-oss-120b",
    temperature=0,
    max_retries=3,
    max_tokens=1500
)


class ResumeParsedOutput(BaseModel):
    skills: list = Field(
        description="List of skills mentioned in the resume by the candidate")
    yoe: int = Field(description="Years of Expereince of the candidate")
    role: str = Field(description="Targetted role by the candidate")
    seniority: str = Field(description="Seniority of the candidate")


class JdParsedOutput(BaseModel):
    skills: list = Field(
        description="List of skills mentioned in the Job Description (jd)")
    yoe: int = Field(description="Years of Expereince required")
    role: str = Field(description="Role that is being hired for")
    seniority: str = Field(
        description="Seniority required by the candidates applying to")


class FitReport(BaseModel):
    matchScore: int = Field(
        ge=0, le=100, description="How well the candidate is matching with the JD based on the skills")
    verdict: Literal['strong', 'possible', 'weak'] = Field(
        description="how well the candidate gonna fit this role based on the skills")
    matchedSkills: list = Field(
        description="List of matched skills when compared candidate's skills and JD's Required Skills")
    missingMustHaveSkills: list = Field(
        description="List of candidate's missing must-have skills")


class TailoredBullets(BaseModel):
    tailoredBullets: list = Field(
        description='List of bullet points tailored from resume content for the JD')


def fit_inputs(state: dict) -> dict:
    return {
        "candidate_skills": state["rp"].skills,
        "jd_skills": state["jdp"].skills,
    }


resume_parser = prompt_templates["resumeTemplate"] | model.with_structured_output(
    ResumeParsedOutput, method="json_schema", strict=True)

jd_parser = prompt_templates["jdTempalte"] | model.with_structured_output(
    JdParsedOutput, method="json_schema", strict=True)

parallel = RunnablePassthrough.assign(rp=resume_parser, jdp=jd_parser)

fitReport_chain = prompt_templates['fitScore'] | model.with_structured_output(
    FitReport, method="json_schema", strict=True)

bullets_chain = prompt_templates["tailoredBullets"] | model.with_structured_output(
    TailoredBullets, method="json_schema", strict=True
)

parallel2 = RunnableParallel(fr=RunnableLambda(
    fit_inputs) | fitReport_chain, bc=bullets_chain)

print("*************************************************************************")
print("*************************************************************************")
print("*************************************************************************")
print("*************************************************************************")
print("*************************************************************************")
print("*************************************************************************")

singlePipeline = parallel | parallel2
finalResult = singlePipeline.invoke({
    "resume_content": resume_content,
    "jd_content": jd_content
})

print(finalResult['fr'], end='\n')
print(finalResult['bc'])
