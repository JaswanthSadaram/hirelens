from langchain_core.prompts import ChatPromptTemplate

prompt_templates = {

    "resumeTemplate": ChatPromptTemplate.from_template(
        'Parse the resume content <content>{resume_content}</content>'
    ),
    "jdTempalte": ChatPromptTemplate.from_template(
        'Parse the JD content <content>{jd_content}</content>'
    ),
    "fitScore": ChatPromptTemplate.from_template(
        'Candidate Skills: <candidateSkills>{candidate_skills}</candidateSkills>. JD Skills: <jdSkills>{jd_skills}</jdSkills>'
    ),
    "tailoredBullets": ChatPromptTemplate.from_template(
        'Tailor the Resume Content to the JD. Resume: <resumeContent>{resume_content}</resumeContent> \n JD: <JD>{jd_content}</JD> . Hard Rule: Never Invent the Expereince.'
    )

}
