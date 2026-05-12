/**
 * Hook for managing project docs and summaries.
 * Fetches project overview, architecture, and dependency info.
 */

import { useState, useCallback, useEffect } from 'react';
import { getProjectDocs } from '../api/projects';
import { SummaryRecord } from '../api/types';
import { parseApiError, NormalizedError } from '../utils/apiError';
import { logDevError } from '../utils/debug';

export interface UseProjectDocsState {
  summaries: SummaryRecord[];
  loading: boolean;
  error: NormalizedError | null;
  refetch: () => Promise<void>;
}

export function useProjectDocs(projectId: number | null): UseProjectDocsState {
  const [summaries, setSummaries] = useState<SummaryRecord[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<NormalizedError | null>(null);

  const fetchDocs = useCallback(async () => {
    if (!projectId) return;
    setLoading(true);
    setError(null);
    try {
      const response = await getProjectDocs(projectId);
      setSummaries(response.summaries || []);
    } catch (err: any) {
      const normalized = parseApiError(err);
      setError(normalized);
      logDevError(`Failed to fetch docs for project ${projectId}:`, err);
    } finally {
      setLoading(false);
    }
  }, [projectId]);

  useEffect(() => {
    fetchDocs();
  }, [fetchDocs]);

  return {
    summaries,
    loading,
    error,
    refetch: fetchDocs,
  };
}
