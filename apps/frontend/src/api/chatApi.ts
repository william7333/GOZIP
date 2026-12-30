import { currentSession } from '@/lib/axios';

export interface FilterInfo {
  summary: string;
  details: {
    location?: string;
    facilities?: string[];
    deal_type?: string;
    building_type?: string;
    max_deposit?: string;
    max_rent?: string;
    min_deposit?: number;
    min_rent?: number;
    max_size?: number;
    limits?: Record<string, { dist?: number; time?: number }>;
    style?: string[];
    excluded_floors?: string[];
    direction?: string;
    options?: string[];
  };
  search_strategy?: string;
}

export interface Recommendation {
  filter: FilterInfo | null;
  numbers: string[];
}

interface ChatResponse {
  answer: string;
  filter_info?: FilterInfo;
  properties?: { id: string | number }[];
  session_id: string;
}

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

export async function sendChatQuestion(question: string, sessionId: string, owner: string, signal: AbortSignal): Promise<ChatResponse> {
  const session = await currentSession();
  if ((session?.user.id ?? 'guest') !== owner) throw new Error('로그인 계정이 변경되었습니다.');
  const token = session?.user.accessToken;
  const response = await fetch(`${API_BASE_URL}/api/chatbot/query/`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: JSON.stringify({ question, session_id: sessionId }),
    signal,
  });
  if (!response.ok) throw new Error(`Server error: ${response.status}`);
  return response.json();
}
