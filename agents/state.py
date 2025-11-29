"""State definitions for the multi-agent debugger workflow."""

from typing import Literal, Annotated
from typing_extensions import TypedDict
from pydantic import BaseModel, Field
from langgraph.graph.message import add_messages
import operator


class Bug(BaseModel):
    """Represents a detected bug in the code."""
    line_number: int = Field(description="Line number where the bug is located")
    bug_type: str = Field(description="Type of bug (syntax, logic, runtime, performance)")
    description: str = Field(description="Description of the bug")
    severity: Literal["low", "medium", "high", "critical"] = Field(description="Severity level")
    suggested_fix: str = Field(description="Suggested fix for the bug")


class AnalysisResult(BaseModel):
    """Result from the Code Analyzer Agent."""
    bugs: list[Bug] = Field(default_factory=list, description="List of detected bugs")
    summary: str = Field(description="Summary of the analysis")
    is_valid_python: bool = Field(description="Whether the code is valid Python")


class FixResult(BaseModel):
    """Result from the Fixer Agent."""
    fixed_code: str = Field(description="The fixed code")
    changes_made: list[str] = Field(default_factory=list, description="List of changes made")
    confidence: float = Field(description="Confidence level of the fix (0-1)")


class ExecutionResult(BaseModel):
    """Result from the Runner Agent."""
    success: bool = Field(description="Whether execution was successful")
    output: str = Field(default="", description="Output from execution")
    error: str = Field(default="", description="Error message if any")
    execution_time_ms: float = Field(default=0, description="Execution time in milliseconds")


class DebuggerState(TypedDict):
    """Main state for the debugger workflow."""
    # Input
    original_code: str
    
    # Analysis
    analysis: AnalysisResult | None
    
    # Fixing
    current_code: str
    fix_result: FixResult | None
    
    # Execution
    execution_result: ExecutionResult | None
    
    # Workflow control
    iteration: int
    max_iterations: int
    status: Literal["analyzing", "fixing", "running", "completed", "failed"]
    
    # History for visualization - uses reducer to append messages
    messages: Annotated[list[str], operator.add]
