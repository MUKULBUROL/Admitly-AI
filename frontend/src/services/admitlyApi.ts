const API_BASE = (import.meta.env.VITE_BACKEND_URL || 'http://localhost:8000').replace(/\/$/, '');

export interface HealthResponse {
  status: string;
  app: string;
  llm: {
    llm_provider: string;
    groq_configured: boolean;
    groq_model: string | null;
    llm_temperature: number;
    llm_max_tokens: number;
    avatar_provider: string;
    did_configured: boolean;
    lemonslice_configured: boolean;
    voice_provider: string;
    elevenlabs_configured: boolean;
    supabase_configured: boolean;
    demo_mode: boolean;
  };
  avatar: {
    provider: string;
    configured: boolean;
    mode: string;
    implementation_status?: string;
    message?: string;
  };
  voice: {
    provider: string;
    configured: boolean;
    mode: string;
    implementation_status?: string;
    message?: string;
  };
  database: string;
}

export interface StudentProfile {
  student_id: string;
  full_name: string;
  email: string;
  grade_level: string;
  gpa: string;
  curriculum: string;
  test_scores: string;
  academic_interests: string[];
  extracurriculars: string[];
  preferred_countries: string[];
  budget_range: string;
  target_universities: string[];
  important_decisions: string[];
  next_actions: string[];
  updated_at?: string;
}

export interface SessionSummary {
  session_id: string;
  student_id: string;
  title: string;
  workflow_type: string;
  summary: string;
  decisions: string[];
  next_actions: string[];
  created_at: string;
  updated_at: string;
}

export interface ChatMessage {
  message_id: string;
  session_id: string;
  student_id: string;
  role: 'user' | 'assistant' | 'system';
  content: string;
  metadata?: Record<string, unknown>;
  created_at: string;
}

export interface ToolItem {
  name: string;
  description: string;
  execution_target: string;
  implementation_status: 'real' | 'mocked' | 'planned';
  requires_approval: boolean;
}

export interface ToolApproval {
  approval_id: string;
  tool_name: string;
  parameters: Record<string, unknown>;
  status: 'pending' | 'approved' | 'rejected';
  reason: string;
  created_at: string;
  decided_at: string | null;
}

export interface UsageSummary {
  requests: number;
  cached_requests: number;
  error_requests: number;
  prompt_tokens: number;
  completion_tokens: number;
  total_tokens: number;
}

async function request<T>(
  path: string,
  options: RequestInit = {},
  studentId?: string
): Promise<T> {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options.headers as Record<string, string> | undefined),
  };
  if (studentId) {
    headers['X-Student-Id'] = studentId;
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (typeof body?.detail === 'string') {
        message = body.detail;
      } else if (body?.detail?.message) {
        message = body.detail.message;
      }
    } catch {
      // keep default message
    }
    throw new Error(message);
  }
  return res.json() as Promise<T>;
}

export const admitlyApi = {
  health: () => request<HealthResponse>('/api/admitly/health'),
  getProfile: (studentId: string) => request<StudentProfile>('/api/admitly/profile', {}, studentId),
  updateProfile: (studentId: string, data: Partial<StudentProfile>) =>
    request<StudentProfile>(
      '/api/admitly/profile',
      { method: 'PUT', body: JSON.stringify(data) },
      studentId
    ),
  listSessions: (studentId: string) =>
    request<{ sessions: SessionSummary[] }>('/api/admitly/sessions', {}, studentId),
  createSession: (studentId: string, title: string, workflowType = 'consultation') =>
    request<SessionSummary>(
      '/api/admitly/sessions',
      { method: 'POST', body: JSON.stringify({ title, workflow_type: workflowType }) },
      studentId
    ),
  getSession: (studentId: string, sessionId: string) =>
    request<{ session: SessionSummary; messages: ChatMessage[] }>(
      `/api/admitly/sessions/${sessionId}`,
      {},
      studentId
    ),
  summarizeSession: (studentId: string, sessionId: string) =>
    request<{
      session_id: string;
      summary: string;
      decisions: string[];
      next_actions: string[];
      provider: string;
      model: string;
    }>(`/api/admitly/sessions/${sessionId}/summarize`, { method: 'POST' }, studentId),
  chat: (studentId: string, message: string, sessionId?: string | null) =>
    request<{
      session_id: string;
      reply: string;
      provider: string;
      model: string;
      usage: { total_tokens: number; available: boolean };
      latency_ms: number;
    }>(
      '/api/admitly/chat',
      { method: 'POST', body: JSON.stringify({ message, session_id: sessionId || undefined }) },
      studentId
    ),
  runStrategy: (studentId: string, payload: Record<string, string>) =>
    request<{ output: string; provider: string; model: string; cached: boolean; data_note?: string }>(
      '/api/admitly/workflows/strategy',
      { method: 'POST', body: JSON.stringify(payload) },
      studentId
    ),
  runEssay: (studentId: string, payload: Record<string, string>) =>
    request<{ output: string; provider: string; model: string; integrity_policy?: string }>(
      '/api/admitly/workflows/essay',
      { method: 'POST', body: JSON.stringify(payload) },
      studentId
    ),
  runResearch: (studentId: string, payload: Record<string, string>) =>
    request<{ output: string; provider: string; model: string }>(
      '/api/admitly/workflows/research',
      { method: 'POST', body: JSON.stringify(payload) },
      studentId
    ),
  runTestPrep: (studentId: string, payload: Record<string, string>) =>
    request<{ output: string; provider: string; model: string }>(
      '/api/admitly/workflows/test-prep',
      { method: 'POST', body: JSON.stringify(payload) },
      studentId
    ),
  runMockInterview: (studentId: string, payload: Record<string, string>) =>
    request<{ output: string; provider: string; model: string }>(
      '/api/admitly/workflows/mock-interview',
      { method: 'POST', body: JSON.stringify(payload) },
      studentId
    ),
  listPlans: (studentId: string) =>
    request<{
      plans: Array<{ plan_id: string; plan_type: string; title: string; content_markdown: string; created_at: string }>;
    }>('/api/admitly/plans', {}, studentId),
  listEssays: (studentId: string) =>
    request<{
      revisions: Array<{ revision_id: string; prompt: string; ai_feedback: string; created_at: string }>;
    }>('/api/admitly/essays', {}, studentId),
  listTools: (studentId: string) =>
    request<{ tools: ToolItem[]; approvals: ToolApproval[] }>('/api/admitly/tools', {}, studentId),
  requestToolApproval: (studentId: string, toolName: string, reason: string) =>
    request<{ approval: ToolApproval }>(
      '/api/admitly/tools/request-approval',
      { method: 'POST', body: JSON.stringify({ tool_name: toolName, reason }) },
      studentId
    ),
  decideToolApproval: (studentId: string, approvalId: string, approved: boolean) =>
    request<{ approval: ToolApproval }>(
      `/api/admitly/tools/approvals/${approvalId}/decide`,
      { method: 'POST', body: JSON.stringify({ approved }) },
      studentId
    ),
  getUsage: (studentId: string) =>
    request<{ student_id: string; usage: UsageSummary }>('/api/admitly/usage', {}, studentId),
};
