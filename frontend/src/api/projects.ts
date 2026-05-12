/**
 * Project-related API functions.
 * Encapsulates all project operations to keep API surface clean.
 */

import { apiClient } from './client';
import {
  CreateProjectRequest,
  CreateProjectResponse,
  FileExplanationResponse,
  DocsResponse,
  IndexProjectResponse,
  Project,
  ProjectFilesResponse,
  ProjectListResponse,
  UploadZipResponse,
  HealthResponse,
} from './types';

// ============== Health ==============

/**
 * Check if backend is alive.
 */
export async function getHealth(): Promise<HealthResponse> {
  return apiClient.get<HealthResponse>('/health');
}

// ============== Project CRUD ==============

/**
 * Get list of all projects.
 */
export async function listProjects(): Promise<ProjectListResponse> {
  return apiClient.get<ProjectListResponse>('/projects');
}

/**
 * Create a new project.
 */
export async function createProject(
  payload: CreateProjectRequest
): Promise<CreateProjectResponse> {
  return apiClient.post<CreateProjectResponse>('/projects', payload);
}

/**
 * Get a single project by ID.
 */
export async function getProject(projectId: number): Promise<Project> {
  return apiClient.get<Project>(`/projects/${projectId}`);
}

/**
 * Get the indexed file list for a project.
 */
export async function getProjectFiles(projectId: number): Promise<ProjectFilesResponse> {
  return apiClient.get<ProjectFilesResponse>(`/projects/${projectId}/files`);
}

/**
 * Get the explanation for a single file.
 */
export async function getFileExplanation(
  projectId: number,
  fileId: number
): Promise<FileExplanationResponse> {
  return apiClient.get<FileExplanationResponse>(`/projects/${projectId}/files/${fileId}/explanation`, {
    timeout: 120000,
  });
}

// ============== Upload & Indexing ==============

/**
 * Upload a ZIP file to a project.
 * Extracts safely, filters junk/binaries, returns counts.
 * Uses extended timeout (2 minutes) as file upload/extraction can take time.
 */
export async function uploadProjectZip(
  projectId: number,
  zipFile: File
): Promise<UploadZipResponse> {
  const formData = new FormData();
  formData.append('file', zipFile);
  return apiClient.postFormData<UploadZipResponse>(
    `/projects/${projectId}/upload-zip`,
    formData,
    { timeout: 120000 } // 2 minutes
  );
}

/**
 * Trigger indexing/analysis of a project.
 * Parses files, chunks, embeds, builds FAISS index.
 * Uses extended timeout (5 minutes) as indexing is computationally intensive.
 */
export async function indexProject(
  projectId: number
): Promise<IndexProjectResponse> {
  return apiClient.post<IndexProjectResponse>(
    `/projects/${projectId}/index`,
    undefined,
    { timeout: 300000 } // 5 minutes
  );
}

// ============== Docs/Summaries ==============

/**
 * Get project documentation and summaries.
 * Returns project, architecture, dependency, file, and function summaries.
 * Uses extended timeout (2 minutes) as summary generation can take time.
 */
export async function getProjectDocs(projectId: number): Promise<DocsResponse> {
  return apiClient.get<DocsResponse>(`/projects/${projectId}/docs`, {
    timeout: 120000, // 2 minutes
  });
}
