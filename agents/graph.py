"""LangGraph workflow for the multi-agent debugger."""

import os
import json
import time
import re
from typing import Literal
from dotenv import load_dotenv

from langchain_groq import ChatGroq
from langchain_core.prompts import ChatPromptTemplate
from langgraph.graph import StateGraph, START, END

from agents.state import (
    DebuggerState, 
    AnalysisResult, 
    FixResult, 
    ExecutionResult,
    Bug
)
from agents.logger import (
    logger,
    log_state_transition,
    log_llm_request,
    log_llm_response,
    log_parsing_error,
    log_agent_result
)

load_dotenv()


def get_llm(temperature: float = 0.1) -> ChatGroq:
    """Get the Groq LLM instance."""
    return ChatGroq(
        model="llama-3.3-70b-versatile",
        temperature=temperature,
        groq_api_key=os.getenv("GROQ_API_KEY"),
    )


# ============================================================================
# AGENT 1: CODE ANALYZER
# ============================================================================

ANALYZER_PROMPT = ChatPromptTemplate.from_messages([
    ("system", """You are an expert Python code analyzer. Your job is to:
1. Detect ALL bugs in the code (syntax errors, logic errors, runtime errors, performance issues)
2. Identify potential improvements
3. Check for Python best practices violations

NOTE: The code will be executed in a sandbox with:
- Available modules: json, math, re, random, datetime, collections, itertools, functools, operator, string, time, os, logging
- File operations (open) will use mock data for testing
- os.path.exists() returns True for common file names
- logging module prints to stdout
- No network access or subprocess calls

Analyze the code thoroughly and return a JSON response with this EXACT structure:
{{
    "bugs": [
        {{
            "line_number": <int>,
            "bug_type": "<syntax|logic|runtime|performance>",
            "description": "<detailed description>",
            "severity": "<low|medium|high|critical>",
            "suggested_fix": "<how to fix it>"
        }}
    ],
    "summary": "<overall summary of issues found>",
    "is_valid_python": <true|false>
}}

Be thorough but precise. Only report actual bugs, not style preferences."""),
    ("human", """Analyze this Python code:

```python
{code}
```

Return ONLY valid JSON, no markdown formatting.""")
])


def analyze_code(state: DebuggerState) -> dict:
    """Code Analyzer Agent - Detects bugs and issues in the code."""
    logger.info("=" * 60)
    logger.info("🔍 ANALYZER AGENT - Starting analysis")
    logger.info("=" * 60)
    
    iteration = state.get("iteration", 0)
    logger.info(f"Iteration: {iteration}")
    
    llm = get_llm(temperature=0.1)
    
    code = state.get("current_code") or state["original_code"]
    logger.debug(f"Code to analyze ({len(code)} chars, {len(code.splitlines())} lines):")
    logger.debug(f"```python\n{code}\n```")
    
    # Log LLM request
    log_llm_request("Analyzer", "code_analysis", {"code": code})
    
    try:
        chain = ANALYZER_PROMPT | llm
        logger.debug("Calling LLM for analysis...")
        response = chain.invoke({"code": code})
        
        # Log raw response
        log_llm_response("Analyzer", response.content, success=True)
        logger.debug(f"Full LLM response: {response.content}")
        
    except Exception as e:
        logger.error(f"❌ LLM call failed: {type(e).__name__}: {str(e)}")
        log_llm_response("Analyzer", str(e), success=False)
        return {
            "analysis": AnalysisResult(
                bugs=[],
                summary=f"LLM call failed: {str(e)}",
                is_valid_python=False
            ),
            "status": "failed",
            "messages": [f"❌ **Analyzer**: LLM call failed - {str(e)}"]
        }
    
    try:
        # Parse the JSON response
        content = response.content
        logger.debug(f"Parsing response (original length: {len(content)} chars)")
        
        # Clean up potential markdown formatting
        if "```json" in content:
            logger.debug("Found ```json markdown, extracting...")
            content = content.split("```json")[1].split("```")[0]
        elif "```" in content:
            logger.debug("Found ``` markdown, extracting...")
            content = content.split("```")[1].split("```")[0]
        
        logger.debug(f"Cleaned content length: {len(content)} chars")
        logger.debug(f"Cleaned content: {content[:500]}...")
        
        result_dict = json.loads(content.strip())
        logger.info(f"✅ Successfully parsed JSON response")
        logger.debug(f"Parsed result keys: {list(result_dict.keys())}")
        
        # Convert to our structured format
        bugs = []
        for bug_data in result_dict.get("bugs", []):
            try:
                bug = Bug(**bug_data)
                bugs.append(bug)
                logger.debug(f"  Bug: Line {bug.line_number} - {bug.bug_type} ({bug.severity})")
            except Exception as e:
                logger.warning(f"⚠️ Failed to parse bug: {bug_data}, error: {e}")
        
        analysis = AnalysisResult(
            bugs=bugs,
            summary=result_dict.get("summary", "Analysis complete"),
            is_valid_python=result_dict.get("is_valid_python", True)
        )
        
        logger.info(f"✅ Analysis complete: {len(bugs)} bugs found")
        for i, bug in enumerate(bugs, 1):
            logger.info(f"  Bug #{i}: Line {bug.line_number} - {bug.bug_type} - {bug.description[:100]}")
        
    except json.JSONDecodeError as e:
        logger.error(f"❌ JSON parsing failed")
        log_parsing_error("Analyzer", e, response.content)
        analysis = AnalysisResult(
            bugs=[],
            summary=f"Analysis parsing failed: {str(e)}. Raw: {response.content[:200]}",
            is_valid_python=False
        )
    except Exception as e:
        logger.error(f"❌ Unexpected parsing error: {type(e).__name__}: {str(e)}")
        log_parsing_error("Analyzer", e, response.content)
        analysis = AnalysisResult(
            bugs=[],
            summary=f"Analysis parsing failed: {str(e)}. Raw: {response.content[:200]}",
            is_valid_python=False
        )
    
    bug_count = len(analysis.bugs)
    severity_counts = {}
    for bug in analysis.bugs:
        severity_counts[bug.severity] = severity_counts.get(bug.severity, 0) + 1
    
    message = f"🔍 **Analyzer**: Found {bug_count} bug(s)"
    if severity_counts:
        message += f" - {severity_counts}"
    
    result = {
        "analysis": analysis,
        "status": "fixing" if analysis.bugs else "running",
        "messages": [message]
    }
    
    log_agent_result("Analyzer", result)
    return result


# ============================================================================
# AGENT 2: CODE FIXER
# ============================================================================

FIXER_PROMPT = ChatPromptTemplate.from_messages([
    ("system", """You are an expert Python code fixer. Your job is to:
1. Fix ALL bugs identified in the analysis
2. Maintain the original code's intent and structure
3. Make minimal changes necessary to fix the issues

SANDBOX ENVIRONMENT:
- Available modules: json, math, re, random, datetime, collections, itertools, functools, operator, string, time, os, logging
- File operations use mock data (open() works with simulated files)
- os.path.exists() returns True for common file names
- logging prints to stdout
- Do NOT use modules that are not listed above

RESPOND IN THIS EXACT FORMAT:

```python
<PUT THE COMPLETE FIXED PYTHON CODE HERE>
```

CHANGES:
- <description of change 1>
- <description of change 2>

CONFIDENCE: <number between 0 and 1>

IMPORTANT:
- Return the COMPLETE fixed code inside the python code block
- Preserve the original functionality
- Fix ALL identified bugs
- Only use modules from the available list"""),
    ("human", """Fix the following Python code:

```python
{code}
```

Bugs to fix:
{bugs}

Respond with the fixed code in a ```python code block, then list the changes made.""")
])


def extract_fixed_code_from_response(response_text: str, original_code: str) -> tuple[str, list[str], float]:
    """
    Extract fixed code from LLM response using multiple strategies.
    Returns (fixed_code, changes_made, confidence)
    """
    fixed_code = original_code
    changes_made = []
    confidence = 0.0
    
    logger.debug("Attempting to extract fixed code from response...")
    
    # Strategy 1: Try to find ```python code block
    python_block_pattern = r'```python\s*(.*?)```'
    python_matches = re.findall(python_block_pattern, response_text, re.DOTALL)
    
    if python_matches:
        logger.info("✅ Found ```python code block in response")
        fixed_code = python_matches[0].strip()
        confidence = 0.85
    else:
        # Strategy 2: Try generic code block
        code_block_pattern = r'```\s*(.*?)```'
        code_matches = re.findall(code_block_pattern, response_text, re.DOTALL)
        
        if code_matches:
            # Find the longest code block (likely the full code)
            longest_block = max(code_matches, key=len).strip()
            # Check if it looks like Python code
            if any(kw in longest_block for kw in ['def ', 'import ', 'class ', 'print(', 'if ', 'for ', 'while ']):
                logger.info("✅ Found generic code block with Python code")
                fixed_code = longest_block
                confidence = 0.75
    
    # Strategy 3: Try to parse as JSON (might work if properly formatted)
    if confidence == 0.0:
        try:
            # Try to fix common JSON issues - escape newlines in strings
            json_text = response_text
            
            # Find fixed_code value and try to extract it
            fixed_code_match = re.search(r'"fixed_code"\s*:\s*"(.*?)"(?=\s*,\s*"changes_made"|$)', json_text, re.DOTALL)
            if fixed_code_match:
                extracted = fixed_code_match.group(1)
                # Unescape the content
                extracted = extracted.replace('\\n', '\n').replace('\\"', '"').replace('\\\\', '\\')
                logger.info("✅ Extracted fixed_code from JSON-like response")
                fixed_code = extracted.strip()
                confidence = 0.7
        except Exception as e:
            logger.debug(f"JSON extraction failed: {e}")
    
    # Extract changes made
    changes_pattern = r'(?:CHANGES:|changes_made.*?:.*?\[)(.*?)(?:\]|CONFIDENCE:)'
    changes_match = re.search(changes_pattern, response_text, re.DOTALL | re.IGNORECASE)
    if changes_match:
        changes_text = changes_match.group(1)
        # Extract bullet points or list items
        change_items = re.findall(r'[-•*]\s*(.+?)(?=\n[-•*]|\n\n|$)', changes_text, re.DOTALL)
        if change_items:
            changes_made = [c.strip().strip('"').strip(',') for c in change_items]
            logger.debug(f"Extracted {len(changes_made)} changes")
    
    # Extract confidence
    confidence_pattern = r'(?:CONFIDENCE:|"confidence"\s*:)\s*([\d.]+)'
    confidence_match = re.search(confidence_pattern, response_text, re.IGNORECASE)
    if confidence_match:
        try:
            extracted_conf = float(confidence_match.group(1))
            if 0 <= extracted_conf <= 1:
                confidence = extracted_conf
                logger.debug(f"Extracted confidence: {confidence}")
        except ValueError:
            pass
    
    return fixed_code, changes_made, confidence


def fix_code(state: DebuggerState) -> dict:
    """Fixer Agent - Applies patches to fix detected bugs."""
    logger.info("=" * 60)
    logger.info("🔧 FIXER AGENT - Starting code fixing")
    logger.info("=" * 60)
    
    iteration = state.get("iteration", 0)
    logger.info(f"Iteration: {iteration}")
    
    llm = get_llm(temperature=0.2)
    
    code = state.get("current_code") or state["original_code"]
    analysis = state["analysis"]
    
    logger.debug(f"Current code ({len(code)} chars, {len(code.splitlines())} lines):")
    logger.debug(f"```python\n{code}\n```")
    
    if not analysis or not analysis.bugs:
        logger.info("⚠️ No bugs to fix - skipping fixer")
        return {
            "fix_result": FixResult(
                fixed_code=code,
                changes_made=["No bugs to fix"],
                confidence=1.0
            ),
            "current_code": code,
            "status": "running",
            "messages": ["🔧 **Fixer**: No bugs to fix, code looks good!"]
        }
    
    logger.info(f"Bugs to fix: {len(analysis.bugs)}")
    for i, bug in enumerate(analysis.bugs, 1):
        logger.info(f"  Bug #{i}: Line {bug.line_number} - {bug.bug_type} - {bug.description}")
    
    # Format bugs for the prompt
    bugs_text = "\n".join([
        f"- Line {bug.line_number}: [{bug.severity.upper()}] {bug.bug_type} - {bug.description}\n  Suggested fix: {bug.suggested_fix}"
        for bug in analysis.bugs
    ])
    
    logger.debug(f"Bugs text for prompt ({len(bugs_text)} chars):\n{bugs_text}")
    
    # Log LLM request
    log_llm_request("Fixer", "code_fixing", {"code": code, "bugs": bugs_text})
    
    try:
        chain = FIXER_PROMPT | llm
        logger.debug("Calling LLM for code fixing...")
        response = chain.invoke({"code": code, "bugs": bugs_text})
        
        # Log raw response
        log_llm_response("Fixer", response.content, success=True)
        logger.debug(f"Full LLM response: {response.content}")
        
    except Exception as e:
        logger.error(f"❌ LLM call failed: {type(e).__name__}: {str(e)}")
        log_llm_response("Fixer", str(e), success=False)
        return {
            "fix_result": FixResult(
                fixed_code=code,
                changes_made=[f"LLM call failed: {str(e)}"],
                confidence=0.0
            ),
            "current_code": code,
            "status": "failed",
            "messages": [f"❌ **Fixer**: LLM call failed - {str(e)}"]
        }
    
    # Use robust extraction method
    fixed_code, changes_made, confidence = extract_fixed_code_from_response(response.content, code)
    
    logger.debug(f"Extraction result: {len(fixed_code)} chars, {len(changes_made)} changes, {confidence:.0%} confidence")
    
    if fixed_code and fixed_code != code:
        logger.info(f"✅ Extracted fixed code ({len(fixed_code)} chars, {len(fixed_code.splitlines())} lines)")
        logger.debug(f"Fixed code:\n```python\n{fixed_code}\n```")
        
        # Compare original vs fixed
        logger.info("📝 Code changed - comparing differences...")
        original_lines = code.splitlines()
        fixed_lines = fixed_code.splitlines()
        logger.debug(f"Original: {len(original_lines)} lines, Fixed: {len(fixed_lines)} lines")
        
        # Find differences
        diff_count = 0
        max_lines = max(len(original_lines), len(fixed_lines))
        for i in range(max_lines):
            orig = original_lines[i] if i < len(original_lines) else "<line removed>"
            fixed = fixed_lines[i] if i < len(fixed_lines) else "<line added>"
            if orig != fixed:
                diff_count += 1
                logger.info(f"  Line {i+1} changed:")
                logger.info(f"    Original: {orig}")
                logger.info(f"    Fixed:    {fixed}")
        
        logger.info(f"Total lines changed: {diff_count}")
        
        fix_result = FixResult(
            fixed_code=fixed_code,
            changes_made=changes_made if changes_made else ["Code was fixed"],
            confidence=confidence
        )
        
        logger.info(f"✅ Fix complete: {len(fix_result.changes_made)} changes, confidence: {fix_result.confidence:.0%}")
        for i, change in enumerate(fix_result.changes_made, 1):
            logger.info(f"  Change #{i}: {change}")
    else:
        logger.error("❌ Failed to extract fixed code or code unchanged")
        logger.error(f"Response preview: {response.content[:500]}...")
        
        # Last resort: Try one more aggressive extraction
        # Look for any Python-like code in the response
        all_code_blocks = re.findall(r'(?:def |import |class |print\().*', response.content, re.MULTILINE)
        if all_code_blocks:
            logger.warning("⚠️ Attempting aggressive code extraction...")
            # Find lines that look like Python code
            lines = response.content.split('\n')
            code_lines = []
            in_code = False
            for line in lines:
                stripped = line.strip()
                # Skip obvious non-code lines
                if stripped.startswith('"') and stripped.endswith('",'):
                    continue
                if stripped in ['{', '}', '[', ']', '```', '```python', '```json']:
                    continue
                if any(kw in line for kw in ['def ', 'import ', 'class ', 'if ', 'for ', 'while ', 'return ', 'print(', '    ']):
                    code_lines.append(line)
                    in_code = True
                elif in_code and (line.startswith(' ') or line.startswith('\t') or stripped == ''):
                    code_lines.append(line)
            
            if code_lines:
                extracted_code = '\n'.join(code_lines).strip()
                if len(extracted_code) > len(code) * 0.5:  # Sanity check: at least 50% of original length
                    logger.info(f"✅ Aggressively extracted {len(extracted_code)} chars of code")
                    fix_result = FixResult(
                        fixed_code=extracted_code,
                        changes_made=["Code extracted from malformed response"],
                        confidence=0.5
                    )
                else:
                    fix_result = FixResult(
                        fixed_code=code,
                        changes_made=["Failed to extract fixed code"],
                        confidence=0.0
                    )
            else:
                fix_result = FixResult(
                    fixed_code=code,
                    changes_made=["Failed to extract fixed code"],
                    confidence=0.0
                )
        else:
            fix_result = FixResult(
                fixed_code=code,
                changes_made=["Failed to extract fixed code"],
                confidence=0.0
            )
    
    changes_count = len(fix_result.changes_made)
    message = f"🔧 **Fixer**: Applied {changes_count} fix(es) with {fix_result.confidence:.0%} confidence"
    
    result = {
        "fix_result": fix_result,
        "current_code": fix_result.fixed_code,
        "status": "running",
        "messages": [message]
    }
    
    log_agent_result("Fixer", result)
    return result


# ============================================================================
# AGENT 3: CODE RUNNER
# ============================================================================

# Mock file system for sandbox execution
MOCK_FILES = {
    "data.json": json.dumps([
        {"name": "Alice", "score": 85, "active": True, "value": "95.5"},
        {"name": "Bob", "score": 92, "active": True, "value": "88.0"},
        {"name": "Charlie", "score": 78, "active": False, "value": "72.5"},
        {"name": "Diana", "score": 95, "active": True, "value": "99.0"},
    ]),
    "input.txt": "Hello World\nThis is a test file\nWith multiple lines\n",
    "numbers.txt": "10\n20\n30\n40\n50\n",
    "config.json": json.dumps({"debug": True, "max_retries": 3, "timeout": 30}),
    "users.json": json.dumps([
        {"id": 1, "name": "John", "email": "john@example.com"},
        {"id": 2, "name": "Jane", "email": "jane@example.com"},
    ]),
    "sample.csv": "name,age,city\nAlice,30,NYC\nBob,25,LA\nCharlie,35,Chicago\n",
    "output.txt": "",  # For writing
    "results.json": "",  # For writing
}


class MockFile:
    """Mock file object for sandbox execution."""
    
    def __init__(self, filename: str, mode: str = 'r'):
        self.filename = filename
        self.mode = mode
        self.content = MOCK_FILES.get(filename, "")
        self.position = 0
        self.closed = False
        self._written = []
        
        # For any unknown file in read mode, provide sample data
        if 'r' in mode and filename not in MOCK_FILES:
            # Generate sample JSON data for any .json file
            if filename.endswith('.json'):
                self.content = json.dumps([
                    {"id": 1, "name": "Sample", "value": 100, "active": True},
                    {"id": 2, "name": "Test", "value": 200, "active": True},
                ])
            else:
                self.content = "Sample file content\nLine 2\nLine 3\n"
        
        logger.debug(f"MockFile: Opening '{filename}' in mode '{mode}'")
    
    def read(self, size: int = -1) -> str:
        if size == -1:
            result = self.content[self.position:]
            self.position = len(self.content)
        else:
            result = self.content[self.position:self.position + size]
            self.position += size
        return result
    
    def readline(self) -> str:
        if self.position >= len(self.content):
            return ""
        end = self.content.find('\n', self.position)
        if end == -1:
            end = len(self.content)
        else:
            end += 1
        line = self.content[self.position:end]
        self.position = end
        return line
    
    def readlines(self) -> list:
        return self.content.splitlines(keepends=True)
    
    def write(self, data: str) -> int:
        self._written.append(data)
        logger.debug(f"MockFile: Write to '{self.filename}': {data[:50]}...")
        return len(data)
    
    def writelines(self, lines: list) -> None:
        for line in lines:
            self.write(line)
    
    def close(self) -> None:
        self.closed = True
        if self._written:
            MOCK_FILES[self.filename] = ''.join(self._written)
            logger.debug(f"MockFile: Saved {len(self._written)} writes to '{self.filename}'")
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()
        return False
    
    def __iter__(self):
        return iter(self.content.splitlines(keepends=True))


def create_mock_open():
    """Create a mock open function for the sandbox."""
    def mock_open(filename, mode='r', *args, **kwargs):
        logger.info(f"📁 Mock file access: open('{filename}', '{mode}')")
        return MockFile(filename, mode)
    return mock_open


def run_code(state: DebuggerState) -> dict:
    """Runner Agent - Executes the fixed code in a sandbox."""
    logger.info("=" * 60)
    logger.info("▶️ RUNNER AGENT - Starting code execution")
    logger.info("=" * 60)
    
    iteration = state.get("iteration", 0)
    logger.info(f"Iteration: {iteration}")
    
    code = state.get("current_code") or state["original_code"]
    logger.debug(f"Code to execute ({len(code)} chars, {len(code.splitlines())} lines):")
    logger.debug(f"```python\n{code}\n```")
    
    # Pre-import common modules for the sandbox
    import io
    import sys
    import math
    import random
    import datetime
    import collections
    import itertools
    import functools
    import operator
    import string
    
    # Try to import json (should always work)
    try:
        import json as json_module
    except ImportError:
        json_module = None
    
    start_time = time.time()
    
    try:
        # Create a semi-restricted execution environment
        # Include common safe builtins and modules
        allowed_builtins = {
            # Core builtins
            'print': print,
            'range': range,
            'len': len,
            'str': str,
            'int': int,
            'float': float,
            'bool': bool,
            'list': list,
            'dict': dict,
            'tuple': tuple,
            'set': set,
            'frozenset': frozenset,
            'bytes': bytes,
            'bytearray': bytearray,
            
            # Iteration & sequences
            'enumerate': enumerate,
            'zip': zip,
            'map': map,
            'filter': filter,
            'sorted': sorted,
            'reversed': reversed,
            'iter': iter,
            'next': next,
            'slice': slice,
            
            # Math & numeric
            'sum': sum,
            'min': min,
            'max': max,
            'abs': abs,
            'round': round,
            'pow': pow,
            'divmod': divmod,
            'hex': hex,
            'oct': oct,
            'bin': bin,
            
            # Type checking
            'isinstance': isinstance,
            'issubclass': issubclass,
            'type': type,
            'callable': callable,
            'hasattr': hasattr,
            'getattr': getattr,
            'setattr': setattr,
            'delattr': delattr,
            
            # String & formatting
            'chr': chr,
            'ord': ord,
            'repr': repr,
            'format': format,
            'ascii': ascii,
            
            # Object & attribute access
            'id': id,
            'hash': hash,
            'dir': dir,
            'vars': vars,
            'property': property,
            'staticmethod': staticmethod,
            'classmethod': classmethod,
            
            # Containers
            'all': all,
            'any': any,
            
            # I/O (with mock file system for demos)
            'input': lambda prompt='': '',  # Disabled for safety
            'open': create_mock_open(),  # Mock file system for demos
            
            # Constants
            'True': True,
            'False': False,
            'None': None,
            
            # Exceptions (for try/except)
            'Exception': Exception,
            'ValueError': ValueError,
            'TypeError': TypeError,
            'KeyError': KeyError,
            'IndexError': IndexError,
            'AttributeError': AttributeError,
            'RuntimeError': RuntimeError,
            'StopIteration': StopIteration,
            'ZeroDivisionError': ZeroDivisionError,
            'FileNotFoundError': FileNotFoundError,
            'IOError': IOError,
            'NameError': NameError,
        }
        
        # Create mock os module for path operations
        class MockPath:
            @staticmethod
            def exists(path):
                return path in MOCK_FILES or path.endswith('.json') or path.endswith('.txt')
            @staticmethod
            def join(*args):
                return '/'.join(args)
            @staticmethod
            def dirname(path):
                return '/'.join(path.split('/')[:-1]) or '.'
            @staticmethod
            def basename(path):
                return path.split('/')[-1]
            @staticmethod
            def splitext(path):
                if '.' in path:
                    parts = path.rsplit('.', 1)
                    return parts[0], '.' + parts[1]
                return path, ''
        
        class MockOs:
            path = MockPath
            sep = '/'
            linesep = '\n'
            @staticmethod
            def getcwd():
                return '/sandbox'
            @staticmethod
            def listdir(path='.'):
                return list(MOCK_FILES.keys())
            @staticmethod
            def makedirs(path, exist_ok=False):
                pass
            @staticmethod
            def remove(path):
                if path in MOCK_FILES:
                    del MOCK_FILES[path]
        
        # Create mock logging module
        class MockLogger:
            def __init__(self, name='root'):
                self.name = name
            def debug(self, msg, *args):
                print(f"[DEBUG] {msg}")
            def info(self, msg, *args):
                print(f"[INFO] {msg}")
            def warning(self, msg, *args):
                print(f"[WARNING] {msg}")
            def error(self, msg, *args):
                print(f"[ERROR] {msg}")
            def critical(self, msg, *args):
                print(f"[CRITICAL] {msg}")
        
        class MockLogging:
            DEBUG = 10
            INFO = 20
            WARNING = 30
            ERROR = 40
            CRITICAL = 50
            
            _logger = MockLogger()
            
            @staticmethod
            def getLogger(name=None):
                return MockLogger(name or 'root')
            @staticmethod
            def basicConfig(**kwargs):
                pass
            @staticmethod
            def debug(msg, *args):
                print(f"[DEBUG] {msg}")
            @staticmethod
            def info(msg, *args):
                print(f"[INFO] {msg}")
            @staticmethod
            def warning(msg, *args):
                print(f"[WARNING] {msg}")
            @staticmethod
            def error(msg, *args):
                print(f"[ERROR] {msg}")
            @staticmethod
            def critical(msg, *args):
                print(f"[CRITICAL] {msg}")
        
        # Pre-imported modules available in the sandbox
        available_modules = {
            'json': json_module,
            'math': math,
            're': re,
            'random': random,
            'datetime': datetime,
            'collections': collections,
            'itertools': itertools,
            'functools': functools,
            'operator': operator,
            'string': string,
            'time': time,
            'os': MockOs,
            'logging': MockLogging,
        }
        
        # Remove import statements from code and replace with pass
        # Since modules are pre-injected into globals, imports are not needed
        modified_code = code
        imports_found = []
        
        import_pattern = r'^(\s*)import\s+(\w+)(?:\s+as\s+(\w+))?(.*)$'
        from_import_pattern = r'^(\s*)from\s+(\w+)\s+import\s+(.+)$'
        
        lines = code.split('\n')
        new_lines = []
        
        for line in lines:
            stripped = line.strip()
            
            # Check for "import module" or "import module as alias"
            import_match = re.match(import_pattern, line)
            from_match = re.match(from_import_pattern, line)
            
            if import_match:
                indent = import_match.group(1)
                module_name = import_match.group(2)
                alias = import_match.group(3) or module_name
                
                if module_name in available_modules:
                    imports_found.append(f"{module_name} as {alias}")
                    # Replace import with assignment from pre-injected module
                    if alias != module_name:
                        new_lines.append(f"{indent}{alias} = {module_name}  # sandbox: import handled")
                    else:
                        new_lines.append(f"{indent}# sandbox: {stripped}")
                else:
                    logger.warning(f"⚠️ Module '{module_name}' not available in sandbox")
                    new_lines.append(f"{indent}# UNAVAILABLE: {stripped}")
            elif from_match:
                indent = from_match.group(1)
                module_name = from_match.group(2)
                imports = from_match.group(3)
                
                if module_name in available_modules:
                    imports_found.append(f"from {module_name} import {imports}")
                    # Create local bindings for imported names
                    import_names = [n.strip().split(' as ') for n in imports.split(',')]
                    assignments = []
                    for name_parts in import_names:
                        orig_name = name_parts[0].strip()
                        local_name = name_parts[1].strip() if len(name_parts) > 1 else orig_name
                        assignments.append(f"{local_name} = {module_name}.{orig_name}")
                    new_lines.append(f"{indent}{'; '.join(assignments)}  # sandbox: from import handled")
                else:
                    logger.warning(f"⚠️ Module '{module_name}' not available in sandbox")
                    new_lines.append(f"{indent}# UNAVAILABLE: {stripped}")
            else:
                new_lines.append(line)
        
        modified_code = '\n'.join(new_lines)
        
        if imports_found:
            logger.info(f"📦 Imports handled: {', '.join(imports_found)}")
        
        # Capture output
        output_buffer = io.StringIO()
        old_stdout = sys.stdout
        sys.stdout = output_buffer
        
        try:
            # Compile and execute
            logger.debug("Compiling code...")
            compiled = compile(modified_code, '<debugger>', 'exec')
            logger.debug("✅ Code compiled successfully")
            
            # Build execution globals with builtins and pre-imported modules
            exec_globals = {
                '__builtins__': allowed_builtins,
                '__name__': '__main__',
            }
            # Add available modules to globals so import statements work
            exec_globals.update(available_modules)
            
            logger.debug("Executing code...")
            exec(compiled, exec_globals)
            
            output = output_buffer.getvalue()
            execution_time = (time.time() - start_time) * 1000
            
            logger.info(f"✅ Code executed successfully in {execution_time:.2f}ms")
            logger.debug(f"Output captured: {repr(output)}")
            
            result = ExecutionResult(
                success=True,
                output=output if output else "(No output)",
                error="",
                execution_time_ms=execution_time
            )
            message = f"✅ **Runner**: Code executed successfully in {execution_time:.2f}ms"
            new_status = "completed"
            
        except SyntaxError as e:
            execution_time = (time.time() - start_time) * 1000
            logger.error(f"❌ SyntaxError at line {e.lineno}: {e.msg}")
            logger.debug(f"Syntax error details: {e}")
            
            result = ExecutionResult(
                success=False,
                output="",
                error=f"SyntaxError: {e.msg} at line {e.lineno}",
                execution_time_ms=execution_time
            )
            message = f"❌ **Runner**: Syntax error - {e.msg} at line {e.lineno}"
            new_status = "analyzing"
            
        except Exception as e:
            execution_time = (time.time() - start_time) * 1000
            logger.error(f"❌ Runtime error: {type(e).__name__}: {str(e)}")
            logger.debug(f"Exception details: {e}", exc_info=True)
            
            result = ExecutionResult(
                success=False,
                output="",
                error=f"{type(e).__name__}: {str(e)}",
                execution_time_ms=execution_time
            )
            message = f"❌ **Runner**: Runtime error - {type(e).__name__}: {str(e)}"
            new_status = "analyzing"
            
        finally:
            sys.stdout = old_stdout
            
    except Exception as e:
        logger.error(f"❌ Execution setup failed: {type(e).__name__}: {str(e)}")
        logger.debug(f"Setup error details: {e}", exc_info=True)
        
        result = ExecutionResult(
            success=False,
            output="",
            error=f"Execution setup failed: {str(e)}",
            execution_time_ms=0
        )
        message = f"❌ **Runner**: Setup failed - {str(e)}"
        new_status = "failed"
    
    iteration = state.get("iteration", 0) + 1
    max_iterations = state.get("max_iterations", 3)
    
    logger.info(f"Execution result: {'✅ Success' if result.success else '❌ Failed'}")
    if not result.success:
        logger.error(f"Error: {result.error}")
    
    # If failed and we have retries left, go back to analyzing
    if not result.success and iteration < max_iterations:
        logger.info(f"🔄 Retrying... ({iteration}/{max_iterations})")
        new_status = "analyzing"
        message += f" (Retry {iteration}/{max_iterations})"
    elif not result.success:
        logger.warning(f"⚠️ Max retries reached ({max_iterations})")
        new_status = "failed"
        message += " (Max retries reached)"
    
    result_dict = {
        "execution_result": result,
        "status": new_status,
        "iteration": iteration,
        "messages": [message]
    }
    
    log_agent_result("Runner", result_dict)
    return result_dict


# ============================================================================
# SUPERVISOR: ROUTING LOGIC
# ============================================================================

def supervisor_route(state: DebuggerState) -> Literal["analyze", "fix", "run", "__end__"]:
    """Supervisor decides the next step based on current state."""
    status = state.get("status", "analyzing")
    iteration = state.get("iteration", 0)
    max_iterations = state.get("max_iterations", 3)
    
    logger.debug(f"Supervisor routing: status={status}, iteration={iteration}/{max_iterations}")
    
    if status == "completed":
        logger.info("✅ Workflow completed successfully")
        return "__end__"
    
    if status == "failed":
        logger.warning("❌ Workflow failed")
        return "__end__"
    
    if iteration >= max_iterations:
        logger.warning(f"⚠️ Max iterations reached ({max_iterations})")
        return "__end__"
    
    if status == "analyzing":
        logger.debug("→ Routing to: analyze")
        return "analyze"
    
    if status == "fixing":
        logger.debug("→ Routing to: fix")
        return "fix"
    
    if status == "running":
        logger.debug("→ Routing to: run")
        return "run"
    
    logger.warning(f"⚠️ Unknown status '{status}', ending workflow")
    return "__end__"


# ============================================================================
# GRAPH CONSTRUCTION
# ============================================================================

def create_debugger_graph():
    """Create and compile the debugger workflow graph."""
    
    # Create the graph with state schema
    workflow = StateGraph(DebuggerState)
    
    # Add nodes (agents)
    workflow.add_node("analyze", analyze_code)
    workflow.add_node("fix", fix_code)
    workflow.add_node("run", run_code)
    
    # Set entry point - connect START to analyze
    workflow.add_edge(START, "analyze")
    
    # Add conditional edges from each node based on supervisor routing
    workflow.add_conditional_edges(
        "analyze",
        supervisor_route,
        {
            "analyze": "analyze",
            "fix": "fix",
            "run": "run",
            "__end__": END
        }
    )
    
    workflow.add_conditional_edges(
        "fix",
        supervisor_route,
        {
            "analyze": "analyze",
            "fix": "fix", 
            "run": "run",
            "__end__": END
        }
    )
    
    workflow.add_conditional_edges(
        "run",
        supervisor_route,
        {
            "analyze": "analyze",
            "fix": "fix",
            "run": "run",
            "__end__": END
        }
    )
    
    # Compile the graph
    return workflow.compile()


def run_debugger(code: str, max_iterations: int = 3) -> DebuggerState:
    """Run the debugger on a piece of code."""
    logger.info("=" * 60)
    logger.info("🚀 MULTI-AGENT DEBUGGER - Starting workflow")
    logger.info("=" * 60)
    logger.info(f"Input code: {len(code)} chars, {len(code.splitlines())} lines")
    logger.info(f"Max iterations: {max_iterations}")
    logger.debug(f"Original code:\n```python\n{code}\n```")
    
    graph = create_debugger_graph()
    
    initial_state: DebuggerState = {
        "original_code": code,
        "analysis": None,
        "current_code": code,
        "fix_result": None,
        "execution_result": None,
        "iteration": 0,
        "max_iterations": max_iterations,
        "status": "analyzing",
        "messages": ["🚀 **Debugger**: Starting analysis..."]
    }
    
    logger.info("Invoking graph...")
    
    try:
        # Run the graph
        final_state = graph.invoke(initial_state)
        
        logger.info("=" * 60)
        logger.info("🏁 WORKFLOW COMPLETE")
        logger.info("=" * 60)
        logger.info(f"Final status: {final_state.get('status', 'unknown')}")
        logger.info(f"Total iterations: {final_state.get('iteration', 0)}")
        
        if final_state.get("execution_result"):
            exec_result = final_state["execution_result"]
            if exec_result.success:
                logger.info(f"✅ Execution successful: {exec_result.output}")
            else:
                logger.error(f"❌ Execution failed: {exec_result.error}")
        
        return final_state
        
    except Exception as e:
        logger.error(f"❌ Workflow execution failed: {type(e).__name__}: {str(e)}")
        logger.debug(f"Error details: {e}", exc_info=True)
        raise
