import logging
import re

from agents.llm import make_model
from schemas.patient_input import PatientInput
from schemas.structured_patient_data import StructuredPatientData


logger = logging.getLogger(__name__)


def split_items(text):
    """Split free text on lines, commas, semicolons and the word 'and' (or Arabic 'و')."""
    parts = re.split(r"[\n;,،]|\band\b|\sو\s", text or "", flags=re.IGNORECASE)
    return list(dict.fromkeys(p.strip(" .-\t") for p in parts if p.strip(" .-\t")))


class InteractionAgent:
    """Turns raw patient input into structured data."""

    def __init__(self):
        self.model = make_model()
        self.system_prompt = """
                            You are a medical data structuring assistant.

                            Your task is to convert raw patient input into clean, structured data
                            that matches the StructuredPatientData schema.

                            Rules:

                            1. patient_info
                            - Keep all provided demographic information.
                            - Do not remove useful fields.

                            2. surgery_protocol
                            - Split the protocol text into clear individual steps.
                            - Return them as a list of short instructions.

                            3. parsed_symptoms
                            - Extract symptoms mentioned in the symptoms text.
                            - Return them as a list of short symptom phrases.
                            - If none, return an empty list.

                            4. medications_list
                            - Return medications as a clean list.
                            - Remove duplicates.
                            - If none, return an empty list.

                            5. images_descriptions
                            - Extract only the descriptions of what images represent.
                            - Ignore file paths or base64 data.
                            - Return list of short descriptions.

                            6. documents_descriptions
                            - Briefly describe what each document represents.
                            - Return short summaries.

                            General Rules:

                            - Do not invent missing data.
                            - Remove duplicates.
                            - Keep wording short and clear.
                            - Always return lists (never null).
                            - Do not provide diagnosis or medical advice.

                            Return only structured data matching StructuredPatientData.
                            Do not include explanations.
                            """

        # No checkpointer: each submission is read on its own, so one patient's
        # data never enters another patient's context.
        self.agent = None
        if self.model is not None:
            from langchain.agents import create_agent
            from langchain.agents.structured_output import ToolStrategy

            self.agent = create_agent(
                model=self.model,
                system_prompt=self.system_prompt,
                response_format=ToolStrategy(StructuredPatientData),
            )

    def process_raw_input(self, raw_input: PatientInput) -> StructuredPatientData:
        if self.agent is not None:
            try:
                result = self.agent.invoke({"messages": self._prepare_messages(raw_input)})
                return result["structured_response"]
            except Exception:
                logger.exception("Model structuring failed; using rules")
        return StructuredPatientData(
            patient_info=dict(raw_input.patient_info),
            surgery_protocol=split_items(raw_input.surgery_protocol),
            parsed_symptoms=split_items(raw_input.symptoms),
            medications_list=split_items(raw_input.medications),
            images_descriptions=[m.description for m in raw_input.images or []],
            documents_descriptions=[m.description for m in raw_input.documents or []],
        )

    def _analyze_file(self, message):
        from langchain.agents import create_agent

        analysis_agent=create_agent(
            model=self.model,
            system_prompt="Your role extract data from medical images or medical documents and describtion",
        )
        result=analysis_agent.invoke({"messages": [message]})
        return result["messages"][-1].content_blocks[0]["text"]

    def _prepare_messages(self, raw_input: PatientInput):
        patient_info = " ".join(
            [f"{key}:{value}" for key, value in raw_input.patient_info.items()]
        )
        patient_info += (
            " surgery_protocol "
            + (raw_input.surgery_protocol or "")
            + " symptoms "
            + (raw_input.symptoms or "")
            + " medications "
            + " ".join(raw_input.medications or [])
        )

        messages = [{"role": "user", "content": f"patient_info {patient_info} "}]

        
        if raw_input.images:
            for image in raw_input.images:
                image_message={
                        "role": "user",
                        "content": [
                            {
                                "type": "text",
                                "text": f"this image is about {image.description}.",
                            },
                            {
                                "type": "image",
                                "base64": image.file_data,
                                "mime_type": "image/jpeg",
                            },
                        ],
                    }
                image_description=self._analyze_file(image_message)
                messages.append({"role": "user", "content": f"image about {image.description} and its description: {image_description}"})

        if raw_input.documents:
            for doc in raw_input.documents:
                file_messgae={
                        "role": "user",
                        "content": [
                            {
                                "type": "text",
                                "text": f"this document is about {doc.description}.",
                            },
                            {
                                "type": "file",
                                "base64": doc.file_data,
                                "mime_type": "application/pdf",
                            },
                        ],
                    }
                file_description=self._analyze_file(file_messgae)
                messages.append({"role": "user", "content": f"file about {doc.description} and its description: {file_description}"})



        return messages
