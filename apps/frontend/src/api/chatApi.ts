// 챗봇 응답 인터페이스
export interface ChatResponse {
  answer: string;
  filter_info?: {
    summary: string;
    details: {
      location?: string;
      facilities?: string[];
      deal_type?: string;
      building_type?: string;
      max_deposit?: string;
      max_rent?: string;
      style?: string[];
    };
    search_strategy?: string;
  };
  properties?: any[];
  session_id: string;
}

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

export const sendChatQuestion = async (question: string, sessionId?: string): Promise<ChatResponse> => {
  try {
    const response = await fetch(`${API_BASE_URL}/api/chatbot/query/`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        question,
        session_id: sessionId || undefined
      }),
    });

    if (!response.ok) {
      throw new Error(`Server error: ${response.status}`);
    }

    const data = await response.json();
    return data;
  } catch (error) {
    console.error('Error sending chat question:', error);
    throw error;
  }
};
