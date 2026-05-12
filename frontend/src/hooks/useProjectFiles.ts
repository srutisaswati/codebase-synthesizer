/**
 * Hook for loading the indexed file list for a project.
 */

import { useState, useCallback, useEffect } from 'react';
import { getProjectFiles } from '../api/projects';
import { SourceFileRecord } from '../api/types';
import { parseApiError, NormalizedError } from '../utils/apiError';
import { logDevError } from '../utils/debug';

export interface UseProjectFilesState {
  files: SourceFileRecord[];
  loading: boolean;
  error: NormalizedError | null;
  refetch: () => Promise<void>;
}

export function useProjectFiles(projectId: number | null): UseProjectFilesState {
  const [files, setFiles] = useState<SourceFileRecord[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<NormalizedError | null>(null);

  useEffect(() => {
    setFiles([]);
    setError(null);
    setLoading(false);
  }, [projectId]);

  const fetchFiles = useCallback(async () => {
    if (!projectId) return;
    setLoading(true);
    setError(null);
    try {
      const response = await getProjectFiles(projectId);
      setFiles(response.files || []);
    } catch (err: any) {
      const normalized = parseApiError(err);
      setError(normalized);
      logDevError(`Failed to fetch files for project ${projectId}:`, err);
    } finally {
      setLoading(false);
    }
  }, [projectId]);

  useEffect(() => {
    fetchFiles();
  }, [fetchFiles]);

  return {
    files,
    loading,
    error,
    refetch: fetchFiles,
  };
}