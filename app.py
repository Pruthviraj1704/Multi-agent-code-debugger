"""
🐛 Multi-Agent Debugger - LangGraph Powered Code Debugging
A hackathon-winning demonstration of multi-agent AI workflows.
"""

import streamlit as st
import streamlit.components.v1 as components
import time
from agents.graph import create_debugger_graph, run_debugger
from agents.state import DebuggerState

# ============================================================================
# PAGE CONFIG & STYLING
# ============================================================================

st.set_page_config(
    page_title="Multi-Agent Debugger",
    page_icon="🐛",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for a striking dark theme with neon accents
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;600;700&family=Outfit:wght@300;400;600;700&display=swap');
    
    :root {
        --bg-primary: #0a0a0f;
        --bg-secondary: #12121a;
        --bg-card: #1a1a24;
        --neon-green: #00ff88;
        --neon-blue: #00d4ff;
        --neon-pink: #ff006e;
        --neon-yellow: #ffbe0b;
        --text-primary: #ffffff;
        --text-secondary: #a0a0b0;
    }
    
    .stApp {
        background: linear-gradient(135deg, var(--bg-primary) 0%, #0d0d15 50%, var(--bg-primary) 100%);
    }
    
    .main-header {
        text-align: center;
        padding: 2rem 0;
        background: linear-gradient(180deg, rgba(0,255,136,0.1) 0%, transparent 100%);
        border-radius: 20px;
        margin-bottom: 2rem;
    }
    
    .main-header h1 {
        font-family: 'Outfit', sans-serif;
        font-size: 3.5rem;
        font-weight: 700;
        background: linear-gradient(135deg, var(--neon-green), var(--neon-blue));
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin: 0;
        text-shadow: 0 0 40px rgba(0,255,136,0.3);
    }
    
    .main-header p {
        font-family: 'Outfit', sans-serif;
        color: var(--text-secondary);
        font-size: 1.2rem;
        margin-top: 0.5rem;
    }
    
    .agent-card {
        background: var(--bg-card);
        border: 1px solid rgba(255,255,255,0.1);
        border-radius: 16px;
        padding: 1.5rem;
        margin: 1rem 0;
        transition: all 0.3s ease;
    }
    
    .agent-card:hover {
        border-color: var(--neon-green);
        box-shadow: 0 0 30px rgba(0,255,136,0.1);
    }
    
    .agent-card.analyzer { border-left: 4px solid var(--neon-blue); }
    .agent-card.fixer { border-left: 4px solid var(--neon-green); }
    .agent-card.runner { border-left: 4px solid var(--neon-yellow); }
    .agent-card.error { border-left: 4px solid var(--neon-pink); }
    
    .status-badge {
        display: inline-block;
        padding: 0.3rem 0.8rem;
        border-radius: 20px;
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.75rem;
        font-weight: 600;
        text-transform: uppercase;
    }
    
    .status-success { background: rgba(0,255,136,0.2); color: var(--neon-green); }
    .status-error { background: rgba(255,0,110,0.2); color: var(--neon-pink); }
    .status-pending { background: rgba(0,212,255,0.2); color: var(--neon-blue); }
    .status-warning { background: rgba(255,190,11,0.2); color: var(--neon-yellow); }
    
    .code-block {
        font-family: 'JetBrains Mono', monospace !important;
        background: var(--bg-secondary) !important;
        border: 1px solid rgba(255,255,255,0.1) !important;
        border-radius: 12px !important;
    }
    
    .metric-card {
        background: linear-gradient(135deg, var(--bg-card), var(--bg-secondary));
        border: 1px solid rgba(255,255,255,0.1);
        border-radius: 12px;
        padding: 1rem 1.5rem;
        text-align: center;
    }
    
    .metric-value {
        font-family: 'Outfit', sans-serif;
        font-size: 2rem;
        font-weight: 700;
        color: var(--neon-green);
    }
    
    .metric-label {
        font-family: 'Outfit', sans-serif;
        color: var(--text-secondary);
        font-size: 0.9rem;
    }
    
    .workflow-step {
        display: flex;
        align-items: center;
        gap: 1rem;
        padding: 0.8rem 1rem;
        background: var(--bg-card);
        border-radius: 10px;
        margin: 0.5rem 0;
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.9rem;
    }
    
    .stTextArea textarea {
        font-family: 'JetBrains Mono', monospace !important;
        background: var(--bg-secondary) !important;
        border: 1px solid rgba(255,255,255,0.1) !important;
        border-radius: 12px !important;
        color: var(--text-primary) !important;
    }
    
    .stButton > button {
        font-family: 'Outfit', sans-serif !important;
        font-weight: 600 !important;
        background: linear-gradient(135deg, var(--neon-green), #00cc6a) !important;
        color: var(--bg-primary) !important;
        border: none !important;
        border-radius: 12px !important;
        padding: 0.75rem 2rem !important;
        font-size: 1.1rem !important;
        transition: all 0.3s ease !important;
    }
    
    .stButton > button:hover {
        transform: translateY(-2px) !important;
        box-shadow: 0 10px 30px rgba(0,255,136,0.3) !important;
    }
    
    .sidebar .stSelectbox label {
        font-family: 'Outfit', sans-serif;
        color: var(--text-secondary);
    }
    
    /* Hide Streamlit branding (keep header so sidebar toggle remains visible) */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
</style>
""", unsafe_allow_html=True)


# ============================================================================
# SAMPLE BUGGY SCRIPTS
# ============================================================================

SAMPLE_SCRIPTS = {
    "🔢 Calculator with Bugs": '''def calculate_average(numbers):
    total = 0
    for num in numbers
        total += num
    average = total / len(numbers)
    return average

result = calculate_average([10, 20, 30])
print("Average:", result)
''',
    
    "📝 String Processor": '''def reverse_words(sentence):
    words = sentence.split(" ")
    reversed_words = []
    for i in range(len(words)):
        reversed_words.append(words[i][::-1)
    return " ".join(reversed_words)

text = "Hello World Python"
print(reverse_words(text))
''',
    
    "🔄 Fibonacci Generator": '''def fibonacci(n):
    if n <= 0:
        return []
    elif n == 1:
        return [0]
    
    fib_seq = [0, 1]
    for i in range(2, n)
        next_num = fib_seq[i-1] + fib_seq[i-2]
        fib_seq.append(next_num)
    
    return fib_seq

print(fibonacci(10)
''',

    "📊 Data Processor": '''def process_data(data):
    results = {}
    for item in data:
        key = item["name"]
        value = item["score"] * 1.1
        results[key] = value
    
    # Find max score
    max_key = ""
    max_val = 0
    for k, v in results:
        if v > max_val:
            max_val = v
            max_key = k
    
    return max_key, max_val

data = [
    {"name": "Alice", "score": 85},
    {"name": "Bob", "score": 92},
    {"name": "Charlie", "score": 78}
]
winner, score = process_data(data)
print(f"Winner: {winner} with score {score}")
''',

    "✅ Clean Code (No Bugs)": '''def greet(name):
    """Return a greeting message."""
    return f"Hello, {name}!"

def add_numbers(a, b):
    """Add two numbers and return the result."""
    return a + b

# Test the functions
message = greet("World")
print(message)

result = add_numbers(5, 3)
print(f"5 + 3 = {result}")
'''
}


# ============================================================================
# MAIN APP
# ============================================================================

def main():
    # Header
    st.markdown("""
    <div class="main-header">
        <h1>🐛 Multi-Agent Debugger</h1>
        <p>Powered by LangGraph + Groq • AI Agents Working Together to Debug Your Code</p>
    </div>
    """, unsafe_allow_html=True)
    
    # Sidebar
    with st.sidebar:
        st.markdown("### ⚙️ Configuration")
        
        max_iterations = st.slider(
            "Max Retry Iterations",
            min_value=1,
            max_value=5,
            value=3,
            help="Maximum number of analyze → fix → run cycles"
        )
        
        st.markdown("---")
        st.markdown("### 🧪 Sample Scripts")
        
        selected_sample = st.selectbox(
            "Load a sample script:",
            options=list(SAMPLE_SCRIPTS.keys()),
            index=0
        )
        
        if st.button("📥 Load Sample", use_container_width=True):
            st.session_state["code_input"] = SAMPLE_SCRIPTS[selected_sample]
            st.rerun()
        
        st.markdown("---")
        st.markdown("### 🏗️ Architecture")
        with st.expander("📈 Show architecture diagram"):
            mermaid_html = """
<script src="https://cdn.jsdelivr.net/npm/mermaid@10.9.5/dist/mermaid.min.js"></script>
<div class="mermaid">
graph TD
    Start([Start])
    Analyze([🔍 Analyzer Agent])
    Fix([🔧 Fixer Agent])
    Run([▶️ Runner Agent])
    End([✅ Complete])
    Failed([❌ Failed])

    Start --> Analyze
    Analyze -->|Bugs Found| Fix
    Analyze -->|No Bugs| Run
    Fix --> Run
    Run -->|Success| End
    Run -->|Runtime Error| Analyze
    Run -->|Syntax Error| Analyze
    Analyze -->|Max Retries| Failed
</div>
<script>
mermaid.initialize({ startOnLoad: true, theme: "dark" });
</script>
"""
            components.html(mermaid_html, height=420)
        
        st.markdown("---")
        st.markdown("### 📊 Tech Stack")
        st.markdown("""
        - 🦜 **LangGraph** - Agent Orchestration
        - ⚡ **Groq** - Ultra-fast LLM Inference
        - 🔗 **LangChain** - LLM Framework
        - 🎨 **Streamlit** - Beautiful UI
        """)
    
    # Main content
    col1, col2 = st.columns([1, 1], gap="large")
    
    with col1:
        st.markdown("### 📝 Input Code")
        
        # Initialize session state for code input
        if "code_input" not in st.session_state:
            st.session_state["code_input"] = SAMPLE_SCRIPTS["🔢 Calculator with Bugs"]
        
        code_input = st.text_area(
            "Paste your Python code here:",
            value=st.session_state.get("code_input", ""),
            height=400,
            key="code_editor",
            label_visibility="collapsed"
        )
        
        # Update session state
        st.session_state["code_input"] = code_input
        
        debug_button = st.button("🚀 Debug Code", use_container_width=True, type="primary")
    
    with col2:
        st.markdown("### 🔄 Workflow Progress")
        
        if debug_button and code_input.strip():
            # Run the debugger
            with st.status("🐛 Debugging in progress...", expanded=True) as status:
                try:
                    # Create graph and run
                    graph = create_debugger_graph()
                    
                    initial_state: DebuggerState = {
                        "original_code": code_input,
                        "analysis": None,
                        "current_code": code_input,
                        "fix_result": None,
                        "execution_result": None,
                        "iteration": 0,
                        "max_iterations": max_iterations,
                        "status": "analyzing",
                        "messages": []
                    }
                    
                    # Stream the execution for visual feedback
                    workflow_steps = []
                    step_container = st.container()
                    seen_messages = set()
                    
                    # Stream updates for visual feedback
                    for step in graph.stream(initial_state):
                        node_name = list(step.keys())[0]
                        node_output = step[node_name]
                        
                        # Display progress from messages
                        messages = node_output.get("messages", [])
                        for msg in messages:
                            if msg not in seen_messages:
                                seen_messages.add(msg)
                                workflow_steps.append(msg)
                                with step_container:
                                    st.markdown(msg)
                        
                        time.sleep(0.3)  # Brief pause for visual effect
                    
                    # Get final complete state using invoke (more reliable than stream)
                    final_state = graph.invoke(initial_state)
                    
                    # Update status
                    if final_state.get("status") == "completed":
                        status.update(label="✅ Debugging Complete!", state="complete")
                    elif final_state.get("status") == "failed":
                        status.update(label="❌ Debugging Failed", state="error")
                    else:
                        status.update(label="⚠️ Debugging Incomplete", state="complete")
                    
                    # Store results in session state
                    st.session_state["debug_result"] = final_state
                    st.session_state["workflow_steps"] = workflow_steps
                    
                except Exception as e:
                    status.update(label=f"❌ Error: {str(e)}", state="error")
                    st.error(f"An error occurred: {str(e)}")
                    import traceback
                    st.code(traceback.format_exc())
        
        elif debug_button:
            st.warning("Please enter some code to debug!")
    
    # Results Section
    if "debug_result" in st.session_state:
        st.markdown("---")
        st.markdown("## 📊 Results")
        
        result = st.session_state["debug_result"]
        
        # Metrics row
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            bugs_found = len(result.get("analysis", {}).bugs) if result.get("analysis") else 0
            st.metric("🐛 Bugs Found", bugs_found)
        
        with col2:
            fixes = len(result.get("fix_result", {}).changes_made) if result.get("fix_result") else 0
            st.metric("🔧 Fixes Applied", fixes)
        
        with col3:
            iterations = result.get("iteration", 0)
            st.metric("🔄 Iterations", iterations)
        
        with col4:
            success = result.get("execution_result", {})
            status_text = "✅ Pass" if (success and success.success) else "❌ Fail"
            st.metric("📋 Status", status_text)
        
        # Detailed results in tabs
        tab1, tab2, tab3, tab4 = st.tabs(["🔍 Analysis", "🔧 Fixed Code", "▶️ Execution", "📜 Workflow Log"])
        
        with tab1:
            analysis = result.get("analysis")
            if analysis:
                st.markdown(f"**Summary:** {analysis.summary}")
                st.markdown(f"**Valid Python:** {'✅ Yes' if analysis.is_valid_python else '❌ No'}")
                
                if analysis.bugs:
                    st.markdown("#### Bugs Detected:")
                    for i, bug in enumerate(analysis.bugs, 1):
                        severity_colors = {
                            "low": "🟢",
                            "medium": "🟡", 
                            "high": "🟠",
                            "critical": "🔴"
                        }
                        color = severity_colors.get(bug.severity, "⚪")
                        
                        with st.expander(f"{color} Bug #{i}: {bug.bug_type} (Line {bug.line_number})"):
                            st.markdown(f"**Description:** {bug.description}")
                            st.markdown(f"**Severity:** {bug.severity.upper()}")
                            st.markdown(f"**Suggested Fix:** {bug.suggested_fix}")
                else:
                    st.success("No bugs detected! 🎉")
            else:
                st.info("No analysis available.")
        
        with tab2:
            col_orig, col_fixed = st.columns(2)
            
            with col_orig:
                st.markdown("#### Original Code")
                original_code = result.get("original_code", "")
                st.code(original_code, language="python")
            
            with col_fixed:
                st.markdown("#### Fixed Code")
                # Get fixed code - could be in current_code or fix_result.fixed_code
                fixed_code = result.get("current_code", "")
                
                # If current_code is empty, try to get from fix_result
                if not fixed_code:
                    fix_result = result.get("fix_result")
                    if fix_result:
                        # Handle both dict and Pydantic model
                        if hasattr(fix_result, 'fixed_code'):
                            fixed_code = fix_result.fixed_code
                        elif isinstance(fix_result, dict):
                            fixed_code = fix_result.get("fixed_code", "")
                
                # Fallback to original if still empty
                if not fixed_code:
                    fixed_code = original_code
                    st.warning("⚠️ Fixed code not available, showing original code")
                
                st.code(fixed_code, language="python")
            
            fix_result = result.get("fix_result")
            if fix_result:
                # Handle both dict and Pydantic model
                if hasattr(fix_result, 'changes_made'):
                    changes_made = fix_result.changes_made
                elif isinstance(fix_result, dict):
                    changes_made = fix_result.get("changes_made", [])
                else:
                    changes_made = []
                
                if changes_made:
                    st.markdown("#### Changes Made:")
                    for change in changes_made:
                        st.markdown(f"- {change}")
        
        with tab3:
            exec_result = result.get("execution_result")
            if exec_result:
                if exec_result.success:
                    st.success(f"Execution successful! (took {exec_result.execution_time_ms:.2f}ms)")
                    st.markdown("#### Output:")
                    st.code(exec_result.output or "(No output)")
                else:
                    st.error("Execution failed!")
                    st.markdown("#### Error:")
                    st.code(exec_result.error)
            else:
                st.info("No execution results available.")
        
        with tab4:
            st.markdown("#### Workflow Steps:")
            steps = st.session_state.get("workflow_steps", [])
            for step in steps:
                st.markdown(step)


if __name__ == "__main__":
    main()

