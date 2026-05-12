/**
 * Hook for managing chat state and message history.
 * Handles sending questions and receiving answers with citations.
 */

import { useState, useCallback } from 'react';
import { askProjectQuestion } from '../api/chat';
import { ChatRequest, Citation } from '../api/types';
import { parseApiError, NormalizedError } from '../utils/apiError';
import { logDevError } from '../utils/debug';

export interface ChatMessage {
  role: 'user' | 'ai';
  content: string;
  citations?: Citation[];
  error?: string;
}

export interface UseProjectChatState {
  messages: ChatMessage[];
  loading: boolean;
  error: NormalizedError | null;
  sendQuestion: (request: ChatRequest) => Promise<void>;
  clearHistory: () => void;
}

export function useProjectChat(projectId: number | null): UseProjectChatState {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<NormalizedError | null>(null);

  const sendQuestion = useCallback(
    async (request: ChatRequest) => {
      if (!projectId) return;

      // Add user message
      setMessages((prev) => [...prev, { role: 'user', content: request.question }]);
      setLoading(true);
      setError(null);

      try {
        const response = await askProjectQuestion(projectId, request);
        // Add AI response with citations
        setMessages((prev) => [
          ...prev,
          {
            role: 'ai',
            content: response.answer,
            citations: response.citations,
          },
        ]);
      } catch (err: any) {
        const normalized = parseApiError(err);
        setError(normalized);
        // Add error message
        setMessages((prev) => [
          ...prev,
          {
            role: 'ai',
            content: normalized.message,
            error: normalized.message,
          },
        ]);
        logDevError('Failed to get answer:', err);
      } finally {
        setLoading(false);
      }
    },
    [projectId]
  );

  const clearHistory = useCallback(() => {
    setMessages([]);
    setError(null);
  }, []);

  return {
    messages,
    loading,
    error,
    sendQuestion,
    clearHistory,
  };
}
