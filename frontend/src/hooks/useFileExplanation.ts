/**
 * Hook for lazily loading and caching file explanations per project.
 */

import { useState, useCallback, useEffect } from 'react';
import { getFileExplanation } from '../api/projects';
import { FileExplanationResponse } from '../api/types';
import { parseApiError, NormalizedError } from '../utils/apiError';
import { logDevError } from '../utils/debug';

export interface UseFileExplanationState {
  explanations: Record<number, FileExplanationResponse>;
  loadingFileId: number | null;
  errorByFileId: Record<number, NormalizedError>;
  loadExplanation: (fileId: number) => Promise<FileExplanationResponse | null>;
  clearError: (fileId: number) => void;
}

export function useFileExplanation(projectId: number | null): UseFileExplanationState {
  const [explanations, setExplanations] = useState<Record<number, FileExplanationResponse>>({});
  const [loadingFileId, setLoadingFileId] = useState<number | null>(null);
  const [errorByFileId, setErrorByFileId] = useState<Record<number, NormalizedError>>({});

  useEffect(() => {
    setExplanations({});
    setLoadingFileId(null);
    setErrorByFileId({});
  }, [projectId]);

  const clearError = useCallback((fileId: number) => {
    setErrorByFileId((current) => {
      if (!(fileId in current)) {
        return current;
      }
      const next = { ...current };
      delete next[fileId];
      return next;
    });
  }, []);

  const loadExplanation = useCallback(
    async (fileId: number): Promise<FileExplanationResponse | null> => {
      if (!projectId) return null;
      const cached = explanations[fileId];
      if (cached) return cached;

      setLoadingFileId(fileId);
      clearError(fileId);
      try {
        const response = await getFileExplanation(projectId, fileId);
        setExplanations((current) => ({ ...current, [fileId]: response }));
        return response;
      } catch (err: any) {
        const normalized = parseApiError(err);
        setErrorByFileId((current) => ({ ...current, [fileId]: normalized }));
        logDevError(`Failed to fetch explanation for file ${fileId} in project ${projectId}:`, err);
        return null;
      } finally {
        setLoadingFileId((current) => (current === fileId ? null : current));
      }
    },
    [projectId, explanations, clearError]
  );

  return {
    explanations,
    loadingFileId,
    errorByFileId,
    loadExplanation,
    clearError,
  };
}