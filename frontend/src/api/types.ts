/**
 * TypeScript types for backend API responses and requests.
 * Mirrors the backend data model to ensure type safety.
 */

// ============== Project Types ==============

export interface Project {
  id: number;
  name: string;
  description: string;
  repo_path: string;
  status: 'created' | 'indexing' | 'indexed' | 'failed';
  total_files: number;
  total_chunks: number;
  user_selected_language?: string | null;
  user_selected_framework?: string | null;
  user_selected_architecture?: string | null;
  detected_primary_language?: string | null;
  detected_framework?: string | null;
  detected_architecture?: string | null;
  detection_confidence?: number | null;
  detected_stack_details?: Record<string, any>;
  created_at: string;
  updated_at: string;
}

export interface ProjectListResponse {
  projects: Project[];
}

export interface CreateProjectRequest {
  name: string;
  description?: string;
  repo_path?: string;
  user_selected_language?: string;
  user_selected_framework?: string;
  user_selected_architecture?: string;
}

// Response is the same as Project
export type CreateProjectResponse = Project;

export interface IndexProjectResponse {
  project_id: number;
  status: string;
  files_indexed: number;
  chunks_indexed: number;
  symbols_extracted: number;
}

export interface SourceFileRecord {
  id: number;
  project_id: number;
  path: string;
  language: string;
  size_bytes: number;
  parse_status: string;
  parse_error?: string | null;
}

export interface ProjectFilesResponse {
  project_id: number;
  files: SourceFileRecord[];
}

export interface FileExplanationResponse {
  project_id: number;
  file_id: number;
  path: string;
  language: string;
  title: string;
  explanation: string;
  available: boolean;
  cached: boolean;
}

export interface UploadZipResponse {
  project_id: number;
  accepted: number;
  skipped: number;
  repo_path: string;
}

// ============== Chat Types ==============

export interface ChatRequest {
  question: string;
  language?: string;
  file_path?: string;
  symbol_name?: string;
  top_k?: number;
}

export interface Citation {
  chunk_id: number;
  file_path: string;
  start_line: number;
  end_line: number;
  symbol_name?: string | null;
  score: number;
}

export interface ChatResponse {
  project_id: number;
  answer: string;
  citations: Citation[];
}

// ============== Docs/Summary Types ==============

export interface SummaryRecord {
  id: number;
  project_id: number;
  file_id?: number | null;
  chunk_id?: number | null;
  type: string;
  title: string;
  summary: string;
  metadata?: Record<string, any>;
}

export interface DocsResponse {
  project_id: number;
  summaries: SummaryRecord[];
}

// ============== Stats/Health Types ==============

export interface HealthResponse {
  status: string;
  env?: string;
}

// ============== Generic Error Response ==============

export interface ServiceResult {
  ok: boolean;
  message: string;
  details?: Record<string, any>;
  ts?: string;
}
