import { useEffect, useState } from 'react';
import {
  admitlyApi,
  ChatMessage,
  HealthResponse,
  SessionSummary,
  StudentProfile,
  ToolApproval,
  ToolItem,
  UsageSummary,
} from '../services/admitlyApi';
import {
  BookOpen,
  CheckCircle2,
  ClipboardList,
  Compass,
  FlaskConical,
  GraduationCap,
  MessageSquare,
  Mic,
  Send,
  ShieldAlert,
  Sparkles,
  UserCircle2,
  Wrench,
} from 'lucide-react';

type TabKey =
  | 'chat'
  | 'strategy'
  | 'essay'
  | 'research'
  | 'testprep'
  | 'interview'
  | 'profile'
  | 'tools';

const DEFAULT_STUDENT_ID = 'demo-student-aarav';

export function AdmitlyDemo() {
  const [activeTab, setActiveTab] = useState<TabKey>('chat');
  const [studentId, setStudentId] = useState(DEFAULT_STUDENT_ID);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [profile, setProfile] = useState<StudentProfile | null>(null);
  const [sessions, setSessions] = useState<SessionSummary[]>([]);
  const [activeSessionId, setActiveSessionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [usage, setUsage] = useState<UsageSummary | null>(null);
  const [tools, setTools] = useState<ToolItem[]>([]);
  const [approvals, setApprovals] = useState<ToolApproval[]>([]);
  const [plans, setPlans] = useState<Array<{ plan_id: string; plan_type: string; title: string; content_markdown: string; created_at: string }>>([]);
  const [essays, setEssays] = useState<Array<{ revision_id: string; prompt: string; ai_feedback: string; created_at: string }>>([]);

  const [chatInput, setChatInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [workflowOutput, setWorkflowOutput] = useState<string>('');

  // Workflow form states
  const [strategyForm, setStrategyForm] = useState({
    academic_profile: '11th grade IB Diploma (HL Math AA, Physics, Economics), 3.85/4.0 UW, PSAT 1380',
    interests: 'Computational Biology, Applied Mathematics, Health Equity',
    preferred_countries: 'United States, United Kingdom, Canada',
    budget: '$35,000 - $50,000/year (seeking merit/need aid)',
    target_universities: 'Johns Hopkins, UMichigan, UToronto, Imperial College London, UC San Diego',
  });
  const [essayForm, setEssayForm] = useState({
    essay_prompt: 'Discuss an accomplishment, event, or realization that sparked a period of personal growth.',
    objective: 'Show authentic motivation connecting community health volunteering to computational biology.',
    essay_draft:
      'Every Saturday morning I walked into our neighborhood clinic expecting to just sort spreadsheets. Instead, I noticed the same zip codes kept showing up for missed follow-ups. I started mapping the pattern after school and realized data was not just numbers—it was who got seen in time.',
  });
  const [researchForm, setResearchForm] = useState({
    topic: 'Public Health Data Science',
    research_question: 'How accurately can open climate and transit variables predict seasonal clinic demand?',
    skill_level: 'Intermediate Python',
  });
  const [testPrepForm, setTestPrepForm] = useState({
    exam_type: 'SAT',
    current_level: '1380 (700 Math / 680 EBRW)',
    target_score: '1520+',
    available_study_time: '8 hours/week for 12 weeks',
  });
  const [interviewForm, setInterviewForm] = useState({
    mode: 'feedback',
    target_school: 'Johns Hopkins University',
    interests: 'Computational Biology & Health Equity',
    background: 'Clinic data volunteer, robotics outreach lead, IB HL Math',
    question: 'Tell me about a time you noticed a problem in your community and took initiative.',
    student_answer:
      'At the local clinic I volunteered with, I saw staff manually counting missed appointments each month. I built a simple spreadsheet tracker so we could call families earlier, and it made me want to study how computational tools can improve health access.',
  });

  const refreshWorkspace = async (sid: string) => {
    try {
      const [h, p, s, u, t, pl, es] = await Promise.all([
        admitlyApi.health(),
        admitlyApi.getProfile(sid),
        admitlyApi.listSessions(sid),
        admitlyApi.getUsage(sid),
        admitlyApi.listTools(sid),
        admitlyApi.listPlans(sid),
        admitlyApi.listEssays(sid),
      ]);
      setHealth(h);
      setProfile(p);
      setSessions(s.sessions);
      setUsage(u.usage);
      setTools(t.tools);
      setApprovals(t.approvals);
      setPlans(pl.plans);
      setEssays(es.revisions);
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Unable to reach backend API');
    }
  };

  useEffect(() => {
    void refreshWorkspace(studentId);
  }, [studentId]);

  const loadSession = async (sessionId: string) => {
    try {
      const data = await admitlyApi.getSession(studentId, sessionId);
      setActiveSessionId(sessionId);
      setMessages(data.messages);
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load session');
    }
  };

  const handleSendChat = async () => {
    if (!chatInput.trim() || loading) return;
    setLoading(true);
    setError(null);
    setNotice(null);
    const text = chatInput.trim();
    setChatInput('');
    try {
      const res = await admitlyApi.chat(studentId, text, activeSessionId);
      setActiveSessionId(res.session_id);
      await loadSession(res.session_id);
      await refreshWorkspace(studentId);
      setNotice(`Responded via ${res.provider} (${res.model}) in ${res.latency_ms}ms`);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Chat request failed');
      await refreshWorkspace(studentId);
    } finally {
      setLoading(false);
    }
  };

  const handleSummarize = async () => {
    if (!activeSessionId || loading) return;
    setLoading(true);
    setError(null);
    try {
      const res = await admitlyApi.summarizeSession(studentId, activeSessionId);
      setNotice(`Session summarized: ${res.decisions.length} decision(s), ${res.next_actions.length} next action(s) saved to profile.`);
      await refreshWorkspace(studentId);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Summarization failed');
    } finally {
      setLoading(false);
    }
  };

  const runWorkflow = async (fn: () => Promise<{ output: string; provider: string; model: string }>, label: string) => {
    setLoading(true);
    setError(null);
    setNotice(null);
    try {
      const res = await fn();
      setWorkflowOutput(res.output);
      setNotice(`${label} completed via ${res.provider} (${res.model})`);
      await refreshWorkspace(studentId);
    } catch (e) {
      setError(e instanceof Error ? e.message : `${label} failed`);
    } finally {
      setLoading(false);
    }
  };

  const handleRequestApproval = async (toolName: string) => {
    try {
      await admitlyApi.requestToolApproval(studentId, toolName, `Student requested review for ${toolName}`);
      setNotice(`Approval request created for "${toolName}". Explicit student confirmation is required.`);
      await refreshWorkspace(studentId);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to request approval');
    }
  };

  const handleDecision = async (approvalId: string, approved: boolean) => {
    try {
      await admitlyApi.decideToolApproval(studentId, approvalId, approved);
      setNotice(`Approval ${approved ? 'granted' : 'rejected'}. External execution remains gated until agent integration.`);
      await refreshWorkspace(studentId);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to record decision');
    }
  };

  const navItems: Array<{ key: TabKey; label: string; icon: typeof MessageSquare }> = [
    { key: 'chat', label: 'Consultant Chat', icon: MessageSquare },
    { key: 'strategy', label: 'Admissions Strategy', icon: Compass },
    { key: 'essay', label: 'Essay Coaching', icon: BookOpen },
    { key: 'research', label: 'Research Guidance', icon: FlaskConical },
    { key: 'testprep', label: 'SAT/ACT Prep', icon: ClipboardList },
    { key: 'interview', label: 'Mock Interview', icon: Mic },
    { key: 'profile', label: 'Profile & Memory', icon: UserCircle2 },
    { key: 'tools', label: 'Agent Tools', icon: Wrench },
  ];

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col">
      {/* Header */}
      <header className="border-b border-slate-800 bg-slate-900/90 backdrop-blur px-6 py-4 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="h-10 w-10 rounded-xl bg-emerald-500/15 border border-emerald-400/30 flex items-center justify-center">
            <GraduationCap className="h-6 w-6 text-emerald-400" />
          </div>
          <div>
            <h1 className="text-lg font-semibold tracking-tight text-white">Admitly AI</h1>
            <p className="text-xs text-slate-400">AI College Consultant Demo • Groq Primary LLM</p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs">
          <span
            className={`px-2.5 py-1 rounded-full border ${
              health?.llm.groq_configured
                ? 'bg-emerald-500/10 border-emerald-400/30 text-emerald-300'
                : 'bg-amber-500/10 border-amber-400/30 text-amber-300'
            }`}
          >
            LLM: {health?.llm.llm_provider || 'groq'}{' '}
            {health?.llm.groq_configured ? `(${health.llm.groq_model || 'model unset'})` : '(key not set)'}
          </span>
          <span className="px-2.5 py-1 rounded-full border bg-slate-800 border-slate-700 text-slate-300">
            Avatar: {health?.avatar.mode || 'text_only'}
          </span>
          <span className="px-2.5 py-1 rounded-full border bg-slate-800 border-slate-700 text-slate-300">
            Voice: {health?.voice.mode || 'text_only'}
          </span>
          <span className="px-2.5 py-1 rounded-full border bg-slate-800 border-slate-700 text-slate-300">
            Tokens: {usage?.total_tokens ?? 0}
          </span>
        </div>
      </header>

      <div className="flex-1 flex flex-col lg:flex-row">
        {/* Sidebar */}
        <aside className="lg:w-64 border-b lg:border-b-0 lg:border-r border-slate-800 bg-slate-900/50 p-4 space-y-4">
          <div>
            <label className="block text-[11px] uppercase tracking-wider text-slate-400 mb-1.5">
              Active Student Account
            </label>
            <select
              value={studentId}
              onChange={(e) => {
                setStudentId(e.target.value);
                setActiveSessionId(null);
                setMessages([]);
                setWorkflowOutput('');
              }}
              className="w-full rounded-lg bg-slate-950 border border-slate-700 px-2.5 py-2 text-xs text-slate-200 focus:outline-none focus:border-emerald-400"
            >
              <option value={DEFAULT_STUDENT_ID}>Aarav Mehta (Demo)</option>
              <option value="demo-student-maya">Maya Lin (Isolated Demo)</option>
            </select>
          </div>

          <nav className="grid grid-cols-2 lg:grid-cols-1 gap-1.5">
            {navItems.map(({ key, label, icon: Icon }) => (
              <button
                key={key}
                onClick={() => {
                  setActiveTab(key);
                  setError(null);
                }}
                className={`flex items-center gap-2.5 px-3 py-2 rounded-lg text-sm font-medium transition ${
                  activeTab === key
                    ? 'bg-emerald-500/15 text-emerald-300 border border-emerald-500/30'
                    : 'text-slate-300 hover:bg-slate-800 border border-transparent'
                }`}
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span className="truncate">{label}</span>
              </button>
            ))}
          </nav>

          {health && !health.llm.groq_configured && (
            <div className="rounded-lg bg-amber-500/10 border border-amber-500/30 p-3 text-xs text-amber-200 space-y-1">
              <div className="flex items-center gap-1.5 font-semibold">
                <ShieldAlert className="h-3.5 w-3.5" />
                Groq Key Required for Live Replies
              </div>
              <p className="text-amber-200/80">
                Set <code className="text-amber-100">GROQ_API_KEY</code> and{' '}
                <code className="text-amber-100">GROQ_MODEL</code> in{' '}
                <code className="text-amber-100">backend/.env</code> to enable live Groq responses.
              </p>
            </div>
          )}
        </aside>

        {/* Main Panel */}
        <main className="flex-1 p-6 max-w-5xl w-full mx-auto space-y-4">
          {error && (
            <div className="rounded-lg bg-rose-500/10 border border-rose-500/30 px-4 py-3 text-sm text-rose-200">
              {error}
            </div>
          )}
          {notice && (
            <div className="rounded-lg bg-emerald-500/10 border border-emerald-500/30 px-4 py-3 text-sm text-emerald-200 flex items-center gap-2">
              <CheckCircle2 className="h-4 w-4 shrink-0" />
              <span>{notice}</span>
            </div>
          )}

          {/* CHAT TAB */}
          {activeTab === 'chat' && (
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
              <div className="lg:col-span-2 flex flex-col bg-slate-900 border border-slate-800 rounded-xl overflow-hidden min-h-[520px]">
                <div className="px-4 py-3 border-b border-slate-800 flex items-center justify-between">
                  <div>
                    <h2 className="text-sm font-semibold text-white">AI Admissions Consultation</h2>
                    <p className="text-xs text-slate-400">
                      Text-only demo mode active when avatar/voice credentials are omitted.
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      onClick={() => {
                        setActiveSessionId(null);
                        setMessages([]);
                      }}
                      className="text-xs px-2.5 py-1.5 rounded-md bg-slate-800 hover:bg-slate-700 text-slate-200"
                    >
                      New Session
                    </button>
                    <button
                      onClick={handleSummarize}
                      disabled={!activeSessionId || loading}
                      className="text-xs px-2.5 py-1.5 rounded-md bg-emerald-600 hover:bg-emerald-500 disabled:opacity-40 text-white"
                    >
                      Summarize → Profile
                    </button>
                  </div>
                </div>

                <div className="flex-1 p-4 space-y-3 overflow-y-auto">
                  {messages.length === 0 ? (
                    <div className="h-full flex flex-col items-center justify-center text-center text-slate-400 py-12">
                      <Sparkles className="h-8 w-8 text-emerald-400 mb-3" />
                      <p className="text-sm font-medium text-slate-200">
                        Start a strategy, essay, research, or interview conversation
                      </p>
                      <p className="text-xs mt-1 max-w-md">
                        Admitly AI retrieves {profile?.full_name || 'the student'}&apos;s compact profile context
                        and recent session summaries before calling Groq.
                      </p>
                    </div>
                  ) : (
                    messages.map((m) => (
                      <div
                        key={m.message_id}
                        className={`rounded-lg px-4 py-3 text-sm whitespace-pre-wrap ${
                          m.role === 'user'
                            ? 'bg-emerald-500/15 border border-emerald-500/20 ml-8 text-emerald-50'
                            : 'bg-slate-800 border border-slate-700 mr-8 text-slate-100'
                        }`}
                      >
                        <div className="text-[10px] uppercase tracking-wider opacity-60 mb-1">
                          {m.role === 'user' ? 'Student' : 'Admitly AI'}
                        </div>
                        {m.content}
                      </div>
                    ))
                  )}
                </div>

                <div className="p-3 border-t border-slate-800 flex gap-2">
                  <input
                    value={chatInput}
                    onChange={(e) => setChatInput(e.target.value)}
                    onKeyDown={(e) => e.key === 'Enter' && void handleSendChat()}
                    placeholder="Ask about college shortlists, essay angles, research ideas, or SAT prep..."
                    className="flex-1 rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-emerald-400"
                  />
                  <button
                    onClick={() => void handleSendChat()}
                    disabled={loading || !chatInput.trim()}
                    className="px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 disabled:opacity-40 text-sm font-medium text-white flex items-center gap-1.5"
                  >
                    <Send className="h-4 w-4" />
                    {loading ? 'Sending...' : 'Send'}
                  </button>
                </div>
              </div>

              <div className="bg-slate-900 border border-slate-800 rounded-xl p-4 space-y-3">
                <h3 className="text-sm font-semibold text-white">Saved Sessions</h3>
                {sessions.length === 0 ? (
                  <p className="text-xs text-slate-400">No sessions yet for this student.</p>
                ) : (
                  <div className="space-y-2 max-h-[440px] overflow-y-auto">
                    {sessions.map((s) => (
                      <button
                        key={s.session_id}
                        onClick={() => void loadSession(s.session_id)}
                        className={`w-full text-left p-3 rounded-lg border text-xs transition ${
                          activeSessionId === s.session_id
                            ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-100'
                            : 'bg-slate-950 border-slate-800 text-slate-300 hover:border-slate-700'
                        }`}
                      >
                        <div className="font-medium truncate">{s.title}</div>
                        {s.summary && <p className="text-slate-400 mt-1 line-clamp-2">{s.summary}</p>}
                      </button>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}

          {/* STRATEGY TAB */}
          {activeTab === 'strategy' && (
            <WorkflowCard
              title="Admissions Strategy & Action Plan"
              subtitle="Generates a positioning strategy, reach/target/likely categories, and timeline saved to the student profile."
              loading={loading}
              output={workflowOutput}
              onRun={() =>
                void runWorkflow(
                  () => admitlyApi.runStrategy(studentId, strategyForm),
                  'Admissions Strategy'
                )
              }
            >
              <TextField label="Academic Profile" value={strategyForm.academic_profile} onChange={(v) => setStrategyForm({ ...strategyForm, academic_profile: v })} />
              <TextField label="Interests" value={strategyForm.interests} onChange={(v) => setStrategyForm({ ...strategyForm, interests: v })} />
              <TextField label="Preferred Countries" value={strategyForm.preferred_countries} onChange={(v) => setStrategyForm({ ...strategyForm, preferred_countries: v })} />
              <TextField label="Budget" value={strategyForm.budget} onChange={(v) => setStrategyForm({ ...strategyForm, budget: v })} />
              <TextField label="Target Universities" value={strategyForm.target_universities} onChange={(v) => setStrategyForm({ ...strategyForm, target_universities: v })} />
            </WorkflowCard>
          )}

          {/* ESSAY TAB */}
          {activeTab === 'essay' && (
            <WorkflowCard
              title="Essay Brainstorming & Feedback"
              subtitle="Integrity Policy: Admitly AI never writes a complete submit-ready essay. It provides coaching, structure advice, and reflective questions."
              loading={loading}
              output={workflowOutput}
              onRun={() =>
                void runWorkflow(
                  () => admitlyApi.runEssay(studentId, essayForm),
                  'Essay Coaching'
                )
              }
            >
              <TextField label="Essay Prompt" value={essayForm.essay_prompt} onChange={(v) => setEssayForm({ ...essayForm, essay_prompt: v })} />
              <TextField label="Student Objective" value={essayForm.objective} onChange={(v) => setEssayForm({ ...essayForm, objective: v })} />
              <TextAreaField label="Student Draft" value={essayForm.essay_draft} onChange={(v) => setEssayForm({ ...essayForm, essay_draft: v })} />
            </WorkflowCard>
          )}

          {/* RESEARCH TAB */}
          {activeTab === 'research' && (
            <WorkflowCard
              title="Research Project Guidance"
              subtitle="Methodology, public dataset suggestions, coding approach, and figure ideas."
              loading={loading}
              output={workflowOutput}
              onRun={() =>
                void runWorkflow(
                  () => admitlyApi.runResearch(studentId, researchForm),
                  'Research Guidance'
                )
              }
            >
              <TextField label="Research Topic" value={researchForm.topic} onChange={(v) => setResearchForm({ ...researchForm, topic: v })} />
              <TextField label="Research Question" value={researchForm.research_question} onChange={(v) => setResearchForm({ ...researchForm, research_question: v })} />
              <TextField label="Student Skill Level" value={researchForm.skill_level} onChange={(v) => setResearchForm({ ...researchForm, skill_level: v })} />
            </WorkflowCard>
          )}

          {/* TEST PREP TAB */}
          {activeTab === 'testprep' && (
            <WorkflowCard
              title="SAT / ACT Preparation Planner"
              subtitle="Weekly study plan, high-ROI topic priorities, and practice recommendations."
              loading={loading}
              output={workflowOutput}
              onRun={() =>
                void runWorkflow(
                  () => admitlyApi.runTestPrep(studentId, testPrepForm),
                  'Test Prep Plan'
                )
              }
            >
              <TextField label="Exam Type" value={testPrepForm.exam_type} onChange={(v) => setTestPrepForm({ ...testPrepForm, exam_type: v })} />
              <TextField label="Current Score / Level" value={testPrepForm.current_level} onChange={(v) => setTestPrepForm({ ...testPrepForm, current_level: v })} />
              <TextField label="Target Score" value={testPrepForm.target_score} onChange={(v) => setTestPrepForm({ ...testPrepForm, target_score: v })} />
              <TextField label="Available Study Time" value={testPrepForm.available_study_time} onChange={(v) => setTestPrepForm({ ...testPrepForm, available_study_time: v })} />
            </WorkflowCard>
          )}

          {/* INTERVIEW TAB */}
          {activeTab === 'interview' && (
            <WorkflowCard
              title="Mock Admissions Interview"
              subtitle="Generate tailored interview questions or receive feedback and follow-ups on your answer."
              loading={loading}
              output={workflowOutput}
              onRun={() =>
                void runWorkflow(
                  () => admitlyApi.runMockInterview(studentId, interviewForm),
                  'Mock Interview'
                )
              }
            >
              <div>
                <label className="block text-xs text-slate-300 mb-1">Mode</label>
                <select
                  value={interviewForm.mode}
                  onChange={(e) => setInterviewForm({ ...interviewForm, mode: e.target.value })}
                  className="w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-sm text-white"
                >
                  <option value="feedback">Evaluate My Answer &amp; Ask Follow-Up</option>
                  <option value="generate_questions">Generate Tailored Questions</option>
                </select>
              </div>
              <TextField label="Target School" value={interviewForm.target_school} onChange={(v) => setInterviewForm({ ...interviewForm, target_school: v })} />
              <TextField label="Question" value={interviewForm.question} onChange={(v) => setInterviewForm({ ...interviewForm, question: v })} />
              <TextAreaField label="Student Answer" value={interviewForm.student_answer} onChange={(v) => setInterviewForm({ ...interviewForm, student_answer: v })} />
            </WorkflowCard>
          )}

          {/* PROFILE & MEMORY TAB */}
          {activeTab === 'profile' && profile && (
            <div className="space-y-4">
              <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-3">
                <h2 className="text-base font-semibold text-white">{profile.full_name}</h2>
                <div className="grid sm:grid-cols-2 gap-3 text-sm text-slate-300">
                  <div><span className="text-slate-400">Grade:</span> {profile.grade_level}</div>
                  <div><span className="text-slate-400">GPA:</span> {profile.gpa}</div>
                  <div><span className="text-slate-400">Curriculum:</span> {profile.curriculum}</div>
                  <div><span className="text-slate-400">Test Scores:</span> {profile.test_scores}</div>
                  <div className="sm:col-span-2"><span className="text-slate-400">Budget:</span> {profile.budget_range}</div>
                  <div className="sm:col-span-2"><span className="text-slate-400">Targets:</span> {profile.target_universities.join(', ')}</div>
                </div>
                <div className="grid sm:grid-cols-2 gap-4 pt-2">
                  <div>
                    <h3 className="text-xs font-semibold uppercase tracking-wider text-emerald-400 mb-2">Important Decisions</h3>
                    <ul className="list-disc list-inside text-xs text-slate-300 space-y-1">
                      {profile.important_decisions.map((d, i) => <li key={i}>{d}</li>)}
                    </ul>
                  </div>
                  <div>
                    <h3 className="text-xs font-semibold uppercase tracking-wider text-amber-400 mb-2">Next Actions</h3>
                    <ul className="list-disc list-inside text-xs text-slate-300 space-y-1">
                      {profile.next_actions.map((a, i) => <li key={i}>{a}</li>)}
                    </ul>
                  </div>
                </div>
              </div>

              <div className="grid md:grid-cols-2 gap-4">
                <div className="bg-slate-900 border border-slate-800 rounded-xl p-4 space-y-2">
                  <h3 className="text-sm font-semibold text-white">Saved Action Plans ({plans.length})</h3>
                  {plans.length === 0 ? (
                    <p className="text-xs text-slate-400">Run Strategy, Research, or Test Prep workflows to save plans.</p>
                  ) : (
                    plans.map((p) => (
                      <div key={p.plan_id} className="rounded-lg bg-slate-950 border border-slate-800 p-3 text-xs">
                        <div className="font-medium text-emerald-300">{p.title}</div>
                        <div className="text-slate-400 mt-1 line-clamp-2">{p.content_markdown}</div>
                      </div>
                    ))
                  )}
                </div>
                <div className="bg-slate-900 border border-slate-800 rounded-xl p-4 space-y-2">
                  <h3 className="text-sm font-semibold text-white">Saved Essay Feedback ({essays.length})</h3>
                  {essays.length === 0 ? (
                    <p className="text-xs text-slate-400">Run Essay Coaching to save revision history.</p>
                  ) : (
                    essays.map((e) => (
                      <div key={e.revision_id} className="rounded-lg bg-slate-950 border border-slate-800 p-3 text-xs">
                        <div className="font-medium text-emerald-300 line-clamp-1">{e.prompt}</div>
                        <div className="text-slate-400 mt-1 line-clamp-2">{e.ai_feedback}</div>
                      </div>
                    ))
                  )}
                </div>
              </div>
            </div>
          )}

          {/* TOOLS & APPROVALS TAB */}
          {activeTab === 'tools' && (
            <div className="space-y-4">
              <div className="bg-slate-900 border border-slate-800 rounded-xl p-5">
                <h2 className="text-base font-semibold text-white mb-1">Agent Tool Registry (Future Claude Separation)</h2>
                <p className="text-xs text-slate-400 mb-4">
                  Groq powers conversation and coaching workflows. Complex browser/computer-use agents are kept in a separate interface clearly labeled below. Consequential external actions always require student approval.
                </p>
                <div className="grid md:grid-cols-2 gap-3">
                  {tools.map((t) => (
                    <div key={t.name} className="rounded-lg bg-slate-950 border border-slate-800 p-3.5 space-y-2">
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-sm font-medium text-white font-mono">{t.name}</span>
                        <span
                          className={`text-[10px] uppercase px-2 py-0.5 rounded-full border ${
                            t.implementation_status === 'real'
                              ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-300'
                              : t.implementation_status === 'mocked'
                              ? 'bg-amber-500/10 border-amber-500/30 text-amber-300'
                              : 'bg-slate-800 border-slate-700 text-slate-300'
                          }`}
                        >
                          {t.implementation_status}
                        </span>
                      </div>
                      <p className="text-xs text-slate-400">{t.description}</p>
                      <div className="flex items-center justify-between pt-1">
                        <span className="text-[11px] text-slate-500">Target: {t.execution_target}</span>
                        {t.requires_approval && (
                          <button
                            onClick={() => void handleRequestApproval(t.name)}
                            className="text-[11px] px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-emerald-300"
                          >
                            Test Approval Gate
                          </button>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              {approvals.length > 0 && (
                <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-2">
                  <h3 className="text-sm font-semibold text-white">Student Approval Queue</h3>
                  {approvals.map((a) => (
                    <div key={a.approval_id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-slate-950 border border-slate-800 px-3 py-2 text-xs">
                      <div>
                        <span className="font-mono text-white">{a.tool_name}</span>
                        <span className="ml-2 text-slate-400">({a.status})</span>
                      </div>
                      {a.status === 'pending' && (
                        <div className="flex gap-2">
                          <button
                            onClick={() => void handleDecision(a.approval_id, true)}
                            className="px-2.5 py-1 rounded bg-emerald-600 hover:bg-emerald-500 text-white"
                          >
                            Approve
                          </button>
                          <button
                            onClick={() => void handleDecision(a.approval_id, false)}
                            className="px-2.5 py-1 rounded bg-rose-600/80 hover:bg-rose-500 text-white"
                          >
                            Reject
                          </button>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </main>
      </div>
    </div>
  );
}

function WorkflowCard({
  title,
  subtitle,
  loading,
  output,
  onRun,
  children,
}: {
  title: string;
  subtitle: string;
  loading: boolean;
  output: string;
  onRun: () => void;
  children: React.ReactNode;
}) {
  return (
    <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
      <div>
        <h2 className="text-base font-semibold text-white">{title}</h2>
        <p className="text-xs text-slate-400 mt-1">{subtitle}</p>
      </div>
      <div className="space-y-3">{children}</div>
      <button
        onClick={onRun}
        disabled={loading}
        className="px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 disabled:opacity-40 text-sm font-medium text-white"
      >
        {loading ? 'Running via Groq...' : 'Run Workflow'}
      </button>
      {output && (
        <div className="rounded-lg bg-slate-950 border border-slate-800 p-4 text-sm text-slate-100 whitespace-pre-wrap">
          {output}
        </div>
      )}
    </div>
  );
}

function TextField({
  label,
  value,
  onChange,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
}) {
  return (
    <div>
      <label className="block text-xs text-slate-300 mb-1">{label}</label>
      <input
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-sm text-white focus:outline-none focus:border-emerald-400"
      />
    </div>
  );
}

function TextAreaField({
  label,
  value,
  onChange,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
}) {
  return (
    <div>
      <label className="block text-xs text-slate-300 mb-1">{label}</label>
      <textarea
        rows={5}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-sm text-white focus:outline-none focus:border-emerald-400"
      />
    </div>
  );
}
