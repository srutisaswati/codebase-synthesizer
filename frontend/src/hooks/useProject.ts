/**
 * Hook for managing single project state and operations.
 * Handles project detail, upload, and indexing.
 */

import { useState, useCallback, useEffect } from 'react';
import {
  getProject,
  uploadProjectZip,
  indexProject,
} from '../api/projects';
import { Project, UploadZipResponse, IndexProjectResponse } from '../api/types';
import { parseApiError, NormalizedError } from '../utils/apiError';
import { logDevError } from '../utils/debug';

export interface UseProjectState {
  project: Project | null;
  loading: boolean;
  error: NormalizedError | null;
  uploading: boolean;
  indexing: boolean;
  refetch: () => Promise<void>;
  upload: (file: File) => Promise<UploadZipResponse>;
  reindex: () => Promise<IndexProjectResponse>;
}

export function useProject(projectId: number | null): UseProjectState {
  const [project, setProject] = useState<Project | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<NormalizedError | null>(null);
  const [uploading, setUploading] = useState(false);
  const [indexing, setIndexing] = useState(false);

  const fetchProject = useCallback(async () => {
    if (!projectId) return;
    setLoading(true);
    setError(null);
    try {
      const data = await getProject(projectId);
      setProject(data);
    } catch (err: any) {
      const normalized = parseApiError(err);
      setError(normalized);
      logDevError(`Failed to fetch project ${projectId}:`, err);
    } finally {
      setLoading(false);
    }
  }, [projectId]);

  const handleUpload = useCallback(
    async (file: File): Promise<UploadZipResponse> => {
      if (!projectId) throw new Error('No project ID');
      setUploading(true);
      setError(null);
      try {
        const result = await uploadProjectZip(projectId, file);
        // Refresh project data after upload
        await fetchProject();
        return result;
      } catch (err: any) {
        const normalized = parseApiError(err);
        setError(normalized);
        logDevError('Failed to upload ZIP:', err);
        throw normalized;
      } finally {
        setUploading(false);
      }
    },
    [projectId, fetchProject]
  );

  const handleReindex = useCallback(async (): Promise<IndexProjectResponse> => {
    if (!projectId) throw new Error('No project ID');
    setIndexing(true);
    setError(null);
    try {
      const result = await indexProject(projectId);
      // Refresh project data after indexing
      await fetchProject();
      return result;
    } catch (err: any) {
      const normalized = parseApiError(err);
      setError(normalized);
      logDevError('Failed to index project:', err);
      throw normalized;
    } finally {
      setIndexing(false);
    }
  }, [projectId, fetchProject]);

  useEffect(() => {
    fetchProject();
  }, [fetchProject]);

  return {
    project,
    loading,
    error,
    uploading,
    indexing,
    refetch: fetchProject,
    upload: handleUpload,
    reindex: handleReindex,
  };
}
