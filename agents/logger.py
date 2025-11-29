"""Logging configuration for the multi-agent debugger."""

import logging
import sys
from datetime import datetime
from pathlib import Path

# Create logs directory if it doesn't exist
LOG_DIR = Path("logs")
LOG_DIR.mkdir(exist_ok=True)

# Create logger
logger = logging.getLogger("debugger")
logger.setLevel(logging.DEBUG)

# Prevent duplicate handlers
if logger.handlers:
    logger.handlers.clear()

# Create formatters
detailed_formatter = logging.Formatter(
    '%(asctime)s | %(levelname)-8s | %(name)s | %(funcName)s:%(lineno)d | %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)

simple_formatter = logging.Formatter(
    '%(asctime)s | %(levelname)-8s | %(message)s',
    datefmt='%H:%M:%S'
)

# Console handler (INFO level)
console_handler = logging.StreamHandler(sys.stdout)
console_handler.setLevel(logging.INFO)
console_handler.setFormatter(simple_formatter)

# File handler (DEBUG level - everything)
log_file = LOG_DIR / f"debugger_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
file_handler = logging.FileHandler(log_file, encoding='utf-8')
file_handler.setLevel(logging.DEBUG)
file_handler.setFormatter(detailed_formatter)

# Add handlers
logger.addHandler(console_handler)
logger.addHandler(file_handler)

# Log startup
logger.info(f"Logger initialized. Log file: {log_file}")


def log_state_transition(from_node: str, to_node: str, state: dict):
    """Log state transitions between nodes."""
    logger.info(f"🔄 Transition: {from_node} → {to_node}")
    logger.debug(f"State snapshot: iteration={state.get('iteration', 0)}, "
                f"status={state.get('status', 'unknown')}, "
                f"bugs_found={len(state.get('analysis', {}).bugs) if state.get('analysis') else 0}")


def log_llm_request(agent_name: str, prompt_type: str, input_data: dict):
    """Log LLM request details."""
    logger.debug(f"🤖 [{agent_name}] LLM Request ({prompt_type})")
    logger.debug(f"Input keys: {list(input_data.keys())}")
    if "code" in input_data:
        code_lines = len(input_data["code"].split("\n"))
        logger.debug(f"Code length: {code_lines} lines, {len(input_data['code'])} chars")


def log_llm_response(agent_name: str, response: str, success: bool = True):
    """Log LLM response details."""
    if success:
        logger.debug(f"✅ [{agent_name}] LLM Response received ({len(response)} chars)")
        logger.debug(f"Response preview: {response[:200]}...")
    else:
        logger.error(f"❌ [{agent_name}] LLM Response failed")
        logger.error(f"Response: {response[:500]}")


def log_parsing_error(agent_name: str, error: Exception, raw_response: str):
    """Log parsing errors."""
    logger.error(f"⚠️ [{agent_name}] Parsing Error: {type(error).__name__}: {str(error)}")
    logger.error(f"Raw response (first 500 chars): {raw_response[:500]}")
    logger.debug(f"Full raw response: {raw_response}")


def log_agent_result(agent_name: str, result: dict):
    """Log agent execution results."""
    logger.info(f"📊 [{agent_name}] Result summary:")
    for key, value in result.items():
        if key == "messages":
            logger.info(f"  Messages: {value}")
        elif key == "analysis" and value:
            logger.info(f"  Bugs found: {len(value.bugs)}")
        elif key == "fix_result" and value:
            logger.info(f"  Fixes applied: {len(value.changes_made)}, Confidence: {value.confidence:.0%}")
        elif key == "execution_result" and value:
            status = "✅ Success" if value.success else "❌ Failed"
            logger.info(f"  Execution: {status}")
            if not value.success:
                logger.error(f"  Error: {value.error}")
        else:
            logger.debug(f"  {key}: {value}")

