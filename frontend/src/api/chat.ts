/**
 * Chat-related API functions.
 * All chat/question answering goes through the backend.
 */

import { apiClient } from './client';
import { ChatRequest, ChatResponse } from './types';

/**
 * Ask a question about a project.
 * Backend retrieves relevant chunks and uses Qwen for grounded response.
 * Returns answer + citations.
 * Uses extended timeout (2 minutes) as LLM operations can take time.
 */
export async function askProjectQuestion(
  projectId: number,
  request: ChatRequest
): Promise<ChatResponse> {
  return apiClient.post<ChatResponse>(
    `/projects/${projectId}/chat`,
    request,
    { timeout: 120000 } // 2 minutes
  );
}
