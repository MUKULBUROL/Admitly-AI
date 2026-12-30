from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional


@dataclass
class ToolDefinition:
    name: str
    description: str
    execution_target: str  # "groq_local" | "claude_agent_future" | "external_api"
    implementation_status: str  # "real" | "mocked" | "planned"
    requires_approval: bool = False
    parameters_schema: Dict[str, Any] = field(default_factory=dict)
    handler: Optional[Callable[..., Dict[str, Any]]] = None

    def to_public_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "execution_target": self.execution_target,
            "implementation_status": self.implementation_status,
            "requires_approval": self.requires_approval,
            "parameters_schema": self.parameters_schema,
        }

    def to_llm_tool_spec(self) -> Dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters_schema,
            },
        }


class ToolRegistry:
    """Keeps the conversational brain separate from future Claude-powered agent tools."""

    def __init__(self) -> None:
        self._tools: Dict[str, ToolDefinition] = {}
        self._register_default_tools()

    def _register_default_tools(self) -> None:
        # Mocked/planned future agent interfaces — clearly labeled
        self.register(
            ToolDefinition(
                name="browser_research",
                description="Research live university pages via browser automation (future Claude agent).",
                execution_target="claude_agent_future",
                implementation_status="planned",
                requires_approval=False,
                parameters_schema={
                    "type": "object",
                    "properties": {"query": {"type": "string"}, "url": {"type": "string"}},
                    "required": ["query"],
                },
            )
        )
        self.register(
            ToolDefinition(
                name="college_lookup",
                description="Look up structured college profile metadata (mocked local catalog for demo).",
                execution_target="groq_local",
                implementation_status="mocked",
                requires_approval=False,
                parameters_schema={
                    "type": "object",
                    "properties": {"university_name": {"type": "string"}},
                    "required": ["university_name"],
                },
                handler=self._mock_college_lookup,
            )
        )
        self.register(
            ToolDefinition(
                name="deadline_verification",
                description="Verify official admissions deadlines from authoritative portals (requires live source).",
                execution_target="claude_agent_future",
                implementation_status="planned",
                requires_approval=False,
                parameters_schema={
                    "type": "object",
                    "properties": {
                        "university_name": {"type": "string"},
                        "admission_cycle": {"type": "string"},
                    },
                    "required": ["university_name"],
                },
            )
        )
        self.register(
            ToolDefinition(
                name="document_reading",
                description="Read and extract key items from transcripts, resumes, or PDFs.",
                execution_target="claude_agent_future",
                implementation_status="planned",
                requires_approval=True,
                parameters_schema={
                    "type": "object",
                    "properties": {"document_id": {"type": "string"}},
                    "required": ["document_id"],
                },
            )
        )
        self.register(
            ToolDefinition(
                name="essay_review",
                description="Run structured essay coaching without writing submit-ready prose.",
                execution_target="groq_local",
                implementation_status="real",
                requires_approval=False,
                parameters_schema={
                    "type": "object",
                    "properties": {
                        "essay_prompt": {"type": "string"},
                        "essay_draft": {"type": "string"},
                    },
                    "required": ["essay_draft"],
                },
            )
        )
        self.register(
            ToolDefinition(
                name="research_coding",
                description="Draft starter analysis scripts and figure templates in a sandbox.",
                execution_target="claude_agent_future",
                implementation_status="planned",
                requires_approval=True,
                parameters_schema={
                    "type": "object",
                    "properties": {"task": {"type": "string"}, "language": {"type": "string"}},
                    "required": ["task"],
                },
            )
        )
        self.register(
            ToolDefinition(
                name="figure_generation",
                description="Generate publication-ready plots from student-verified datasets.",
                execution_target="claude_agent_future",
                implementation_status="planned",
                requires_approval=True,
                parameters_schema={
                    "type": "object",
                    "properties": {"chart_type": {"type": "string"}, "dataset_ref": {"type": "string"}},
                    "required": ["chart_type"],
                },
            )
        )
        self.register(
            ToolDefinition(
                name="application_form_preparation",
                description="Prepare draft form fields for review. NEVER submits applications automatically.",
                execution_target="claude_agent_future",
                implementation_status="planned",
                requires_approval=True,
                parameters_schema={
                    "type": "object",
                    "properties": {"portal": {"type": "string"}, "university_name": {"type": "string"}},
                    "required": ["portal", "university_name"],
                },
            )
        )

    @staticmethod
    def _mock_college_lookup(university_name: str) -> Dict[str, Any]:
        return {
            "source": "mock_demo_catalog",
            "verified_live": False,
            "university_name": university_name,
            "note": (
                "MOCKED DATA: Connect a verified admissions data source or live browser agent "
                "before relying on deadlines, tuition, or acceptance rates."
            ),
        }

    def register(self, tool: ToolDefinition) -> None:
        self._tools[tool.name] = tool

    def get(self, name: str) -> Optional[ToolDefinition]:
        return self._tools.get(name)

    def list_public(self) -> List[Dict[str, Any]]:
        return [t.to_public_dict() for t in self._tools.values()]

    def get_llm_tool_specs(self) -> List[Dict[str, Any]]:
        return [
            t.to_llm_tool_spec()
            for t in self._tools.values()
            if t.execution_target == "groq_local" and t.implementation_status in {"real", "mocked"}
        ]
