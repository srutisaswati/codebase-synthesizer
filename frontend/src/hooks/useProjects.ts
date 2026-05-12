/**
 * Hook for managing project list state and operations.
 * Handles loading, error, and data refresh.
 */

import { useState, useCallback, useEffect } from 'react';
import { listProjects, createProject } from '../api/projects';
import { CreateProjectRequest, Project } from '../api/types';
import { parseApiError, NormalizedError } from '../utils/apiError';
import { logDevError } from '../utils/debug';

export interface UseProjectsState {
  projects: Project[];
  loading: boolean;
  creating: boolean;
  error: NormalizedError | null;
  refetch: () => Promise<void>;
  createProject: (payload: CreateProjectRequest) => Promise<Project>;
}

export function useProjects(autoFetch = true): UseProjectsState {
  const [projects, setProjects] = useState<Project[]>([]);
  const [loading, setLoading] = useState(false);
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState<NormalizedError | null>(null);

  const fetchProjects = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await listProjects();
      setProjects(response.projects || []);
    } catch (err: any) {
      const normalized = parseApiError(err);
      setError(normalized);
      logDevError('Failed to fetch projects:', err);
    } finally {
      setLoading(false);
    }
  }, []);

  const handleCreateProject = useCallback(
    async (payload: CreateProjectRequest): Promise<Project> => {
      setCreating(true);
      setError(null);
      try {
        const newProject = await createProject(payload);
        // Add to list
        setProjects((prev) => [...prev, newProject]);
        return newProject;
      } catch (err: any) {
        const normalized = parseApiError(err);
        setError(normalized);
        logDevError('Failed to create project:', err);
        throw normalized;
      } finally {
        setCreating(false);
      }
    },
    []
  );

  useEffect(() => {
    if (autoFetch) {
      fetchProjects();
    }
  }, [autoFetch, fetchProjects]);

  return {
    projects,
    loading,
    creating,
    error,
    refetch: fetchProjects,
    createProject: handleCreateProject,
  };
}
