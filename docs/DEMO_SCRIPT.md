# Demo script (about 2.5 minutes)

Before recording: keys in `.env`, `streamlit run app.py`, and rehearse once. Do not quote numbers
from memory; read what is on screen.

**0:00 Architecture.** "This is Talent Market Scout. Streamlit sits on a LangGraph StateGraph;
behind it are an Adzuna client, a swappable LLM and pure-Python analysis." Show the diagram in
`docs/ARCHITECTURE.md`.

**0:25 Workflow.** "Intake, validation, then planning, fetching and dedupe. A conditional edge
checks for enough postings and broadens at most twice. Then three analysis nodes, the brief,
validation and export."

**0:45 Interrupt and resume.** Enter role `Engineer`, location `Texas`. "The title is ambiguous,
so the graph calls `interrupt()`. Note the thread id in the sidebar." Answer `software`, `Austin`.
"`Command(resume=...)` continues the same thread; intake does not run again."

**1:20 Adzuna tool.** Open `agent/tools.py`. "The API is a LangChain tool with a Pydantic schema,
bound to the model. It chooses keywords; code locks country and location." Show the search log in
Run notes.

**1:45 Analysis.** Dashboard: "Predicted salaries are excluded, pay periods are never mixed, and a
skill counts once per posting."

**2:10 Report.** Detailed report: "Every finding has confidence and evidence count, from fixed
thresholds. Pydantic validates it before JSON and Markdown export." Download one.

**2:30 Close.** "Main limits: one data source, truncated descriptions, and an outlook based on
demand only."
